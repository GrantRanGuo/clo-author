#!/usr/bin/env python3
"""Portable package inputs, provenance, and new-project construction (Python 3.9+)."""

import argparse
from datetime import date
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
from urllib.parse import urlsplit, urlunsplit

import sync_adapters as adapters


class PackageError(Exception):
    """Unsafe path, incomplete distribution, or incompatible package metadata."""


OPTIONAL_CUSTOM = frozenset(("project-layout.json",))
STYLE_PROFILE = "framework/references/personal-style-guide.md"
CUSTOM = OPTIONAL_CUSTOM | frozenset(("PROJECT.md", ".gitignore", ".claude/settings.json", ".codex/hooks.json",
                    "framework/references/domain-profile.md",
                    "framework/references/journal-profiles.md",
                    STYLE_PROFILE))
LEGACY_SCRIPTS = frozenset(("framework_package.py", "upgrade_project.py", "sync_adapters.py",
                     "generate_dashboard.py", "generate_html_report.py", "promote.py",
                     "ingest_raw.py", "session_guards.py", "run_hook.py"))
SCRIPTS = LEGACY_SCRIPTS | {"project_integration.py", "apply_clo_author.py"}
# Optional additions must not make valid older schema-2 releases unreadable.
OPTIONAL_SCRIPTS = frozenset(("paper_coherence.py", "style_metrics.py", "explainer_status.py", "hook_status.py",
                              "spec_history.py", "stata_reproduce.py",
                              "claude_hook_overlaps.py", "codex_role_duplicates.py", "overleaf_sync.py", "project_layout.py"))
HOOKS = frozenset(("session-guard.py", "lint-scripts.sh", "post-compact-restore.py",
                   "pre-compact.py", "post-merge.sh", "protect-files.sh",
                   "post-edit-lint.sh", "session-end.py"))
RUNTIME = frozenset(("README.md", "__init__.py", "context.py", "guard.py", "lifecycle.py",
                     "lint-scripts.sh", "lint.py", "paths.py", "shell.py", "state.py"))
# RUNTIME is the historical release minimum. Current runner imports also include
# release-specific files declared in distribution.json. Recording is best effort.
HOOK_RUNNER_FILES = frozenset("framework/runtime/" + n for n in RUNTIME if n.endswith(".py")) | {
    "scripts/run_hook.py", "framework/runtime/overleaf.py", "framework/project_layout.py",
}
HOOK_RECEIPT_FILES = frozenset(("framework/runtime/__init__.py", "framework/runtime/context.py",
                                "framework/runtime/receipts.py"))
SCHEMA = 3
DISTRIBUTION_SCHEMA = 3


def digest(data):
    return hashlib.sha256(data).hexdigest()


def json_bytes(value):
    return (json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + "\n").encode()


def strict_json(data):
    def unique(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise PackageError("Duplicate JSON configuration key: " + key)
            result[key] = value
        return result
    value = json.loads(data, object_pairs_hook=unique)
    if not isinstance(value, dict):
        raise PackageError("Configuration must be a JSON object")
    return value


def validate_hook_shape(value):
    events = value.get("hooks", {})
    if not isinstance(events, dict):
        raise PackageError("hooks must be an object")
    for event, entries in events.items():
        if not isinstance(entries, list):
            raise PackageError("Hook event must contain a list: " + event)
        for entry in entries:
            if not isinstance(entry, dict) or not isinstance(entry.get("hooks"), list):
                raise PackageError("Unsupported hook entry: " + event)
            for command in entry["hooks"]:
                if not isinstance(command, dict):
                    raise PackageError("Hook commands must be objects: " + event)
                if not isinstance(command.get("type"), str) or not command["type"]:
                    raise PackageError("Hook command requires a type: " + event)
                if command.get("type") == "command" and (not isinstance(command.get("command"), str) or not command["command"]):
                    raise PackageError("Hook command must be a string: " + event)
    return events


def root_path(value):
    """Allow OS /tmp and /var aliases, but reject user-created symlink ancestors."""
    path = Path(os.path.abspath(os.path.expanduser(str(value))))
    for part in (path, *path.parents):
        if part.is_symlink() and str(part) not in ("/tmp", "/var"):
            raise PackageError("Symlink root/ancestor is not supported: " + str(part))
    return path.resolve()


def safe(root, relative):
    try:
        return adapters.safe_path(root, relative)
    except adapters.AdapterError as error:
        raise PackageError(str(error)) from error


def permitted(relative, generated=False, internal=False):
    """A manifest or staged plan cannot claim research files, state, or Git internals."""
    parts = relative.split("/")
    if any(p in ("", ".", "..", ".git", "state", "__pycache__") for p in parts):
        return False
    if "\\" in relative or relative.startswith("/"):
        return False
    if internal and (relative == ".clo-author.json" or
                     re.fullmatch(r"\.clo-author/baseline/[0-9a-f]{64}", relative)):
        return True
    if relative in CUSTOM or relative == ".github/workflows/compile-paper.yml":
        return True
    if relative.startswith(("framework/", "templates/")):
        return not relative.endswith((".pyc", ".DS_Store"))
    if len(parts) == 2 and parts[0] == "scripts" and parts[1] in SCRIPTS | OPTIONAL_SCRIPTS:
        return True
    if len(parts) == 3 and parts[0] in (".claude", ".codex") and parts[1] == "hooks":
        return parts[2] in HOOKS
    if generated:
        return relative in ("CLAUDE.md", "AGENTS.md") or any(relative.startswith(p) for p in (
            ".claude/skills/", ".claude/agents/", ".claude/rules/", ".claude/references/",
            ".agents/skills/", ".codex/agents/"))
    return False


def read_file(root, name, kind="managed", *, single_link=False):
    path = safe(root, name)
    if not path.is_file():
        raise PackageError("Missing regular package file: " + name)
    info = path.stat()
    if single_link and info.st_nlink != 1:
        raise PackageError("Release input has another hard link: " + name)
    return {"data": path.read_bytes(), "mode": info.st_mode & 0o777,
            "kind": kind}


def put(root, name, item):
    path = safe(root, name)
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists() and not path.is_file():
        raise PackageError("Not a regular file: " + name)
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(dir=path.parent, prefix=".clo-write-", delete=False) as f:
            temporary = Path(f.name)
            f.write(item["data"])
            f.flush()
            os.fsync(f.fileno())
        temporary.chmod(item["mode"])
        os.replace(temporary, path)
    finally:
        if temporary is not None and temporary.exists():
            temporary.unlink()


def walk_files(root, directory, preserve_symlinks=False):
    """Enumerate package files, or opaque local links for inventory only.

    Local skill links are never followed or read through this option. Package
    sources and every managed read/write retain the strict symlink checks.
    """
    base = safe(root, directory)
    if not base.exists():
        raise PackageError("Missing package entry: " + directory)
    candidates = [base] if base.is_file() else sorted(base.rglob("*"))
    for path in candidates:
        if "__pycache__" in path.parts or path.name == ".DS_Store" or path.suffix == ".pyc":
            continue
        name = path.relative_to(root).as_posix()
        if preserve_symlinks and path.is_symlink():
            safe(root, path.parent.relative_to(root).as_posix())
            yield name
            continue
        safe(root, name)
        if path.is_file():
            yield name
        elif not path.is_dir():
            raise PackageError("Non-regular package entry: " + name)


def fingerprint(files):
    return digest(json_bytes({p: {"sha256": digest(v["data"]), "mode": v["mode"],
                                   "kind": v["kind"]} for p, v in sorted(files.items())}))


def validate_layout(root, data, *, validate_locations=True):
    # Keep file diagnostics usable even when this runner dependency is missing.
    from framework.project_layout import Layout, decode
    Layout(root, decode(data), validate_locations=validate_locations)


def excluded_extras(source, release):
    """Preview local names under the package trees. Never read or descend into extras."""
    source = root_path(source)
    known = set(release) | {"framework/generated-manifest.json", "framework/skills/scaffold"}
    parents = {p.as_posix() for name in known for p in Path(name).parents}
    extras = []
    pending = ["framework", "templates"]
    while pending:
        folder = pending.pop()
        with os.scandir(safe(source, folder)) as entries:
            for entry in entries:
                name = folder + "/" + entry.name
                if (name in known or entry.name in ("__pycache__", ".DS_Store")
                        or entry.name.endswith(".pyc")):
                    continue
                if entry.is_dir(follow_symlinks=False):
                    if name in parents:
                        pending.append(name)
                    else:
                        extras.append(name + "/")
                else:
                    extras.append(name)
    return sorted(extras)


def load_release(source, baseline=False):
    source = root_path(source)
    manifest = strict_json(read_file(source, "framework/distribution.json", single_link=not baseline)["data"])
    version = manifest.get("schema_version")
    supported = (1, 2, DISTRIBUTION_SCHEMA) if baseline else (DISTRIBUTION_SCHEMA,)
    if type(version) is not int or version not in supported:
        raise PackageError("Unsupported distribution schema; use the matching release's upgrade tool")
    exact = version == DISTRIBUTION_SCHEMA
    if (not isinstance(manifest.get("managed"), list) or
            not isinstance(manifest.get("preserve"), dict) or
            (exact and "exclude" in manifest) or
            (not exact and not isinstance(manifest.get("exclude"), list))):
        raise PackageError("Malformed distribution manifest")
    files = {}
    excluded = manifest.get("exclude", [])
    for p in excluded:
        safe(source, p)
    for entry in manifest["managed"]:
        # Only historical baseline reconstruction can expand a directory.
        names = (entry,) if exact else walk_files(source, entry)
        for p in names:
            if any(p == x or p.startswith(x + "/") for x in excluded):
                continue
            if (not isinstance(p, str) or not permitted(p) or p in CUSTOM or p in files
                    or any(ord(c) < 32 or ord(c) == 127 for c in p)
                    or (exact and (p.casefold() == "framework/generated-manifest.json"
                                   or p.casefold().startswith("framework/skills/scaffold/")))):
                raise PackageError("Invalid or duplicate managed destination: " + str(p))
            files[p] = read_file(source, p, single_link=exact)
    expected = (CUSTOM,) if exact else (CUSTOM, CUSTOM - OPTIONAL_CUSTOM)
    if set(manifest["preserve"]) not in expected:
        raise PackageError("Distribution must declare exactly the protected customization inputs")
    for dest, origin in manifest["preserve"].items():
        if exact:
            if (not isinstance(origin, str) or not origin.startswith("framework/distribution/")
                    or origin not in files):
                raise PackageError("Missing curated default for " + dest)
            files[dest] = dict(files[origin], kind="preserve")
        else:
            safe(source, dest)
            files[dest] = read_file(source, origin, "preserve")
        if dest == "project-layout.json":
            # Defaults describe the new project, not the author's working manuscript.
            validate_layout(source, files[dest]["data"], validate_locations=False)
        if dest in (".claude/settings.json", ".codex/hooks.json"):
            value = strict_json(files[dest]["data"])
            if not isinstance(value, dict) or set(value) != {"hooks"} or not isinstance(value["hooks"], dict):
                raise PackageError("Native defaults must contain only hook declarations: " + origin)
            validate_hook_shape(value)
    folded = [p.casefold() for p in files]
    if len(folded) != len(set(folded)):
        raise PackageError("Case-colliding distribution paths")
    required = {"framework/manifest.json", "framework/CONTRACT.md", "framework/distribution.json"}
    required.update("scripts/" + name for name in (SCRIPTS if version >= 2 else LEGACY_SCRIPTS))
    if "framework/skills/coherence/workflow.md" in files:
        required.update(("scripts/paper_coherence.py", "scripts/style_metrics.py"))
    if "framework/skills/explain/workflow.md" in files:
        required.update(("scripts/explainer_status.py", "framework/agents/explainer.md",
                         "framework/skills/explain/templates/explainer-doc.md",
                         "framework/skills/explain/references/evidence.md"))
    if "scripts/style_metrics.py" in files:
        required.update(("scripts/paper_coherence.py", "framework/skills/write/templates/cleanup-patterns.md"))
    required.update("framework/runtime/" + name for name in RUNTIME)
    required.update(host + "/hooks/" + name for host in (".claude", ".codex") for name in HOOKS)
    # New release-specific dependencies do not invalidate supported historical baselines.
    additions = manifest.get("required_files", [])
    if not isinstance(additions, list) or any(not isinstance(p, str) or not permitted(p) for p in additions):
        raise PackageError("Invalid required distribution file")
    required.update(additions)
    missing = sorted(required - files.keys())
    if missing:
        raise PackageError("Required runtime dependency omitted: " + ", ".join(missing))
    return files


def provenance(source, files):
    def git(*args):
        try:
            r = subprocess.run(["git", "--no-optional-locks", "-C", str(source), *args],
                               capture_output=True, text=True)
        except FileNotFoundError:
            return None
        return r.stdout.strip() if r.returncode == 0 else None
    remote = git("remote", "get-url", "origin")
    # Authentication and workstation paths do not belong in distributable metadata.
    if remote and remote.startswith(("https://", "http://")):
        u = urlsplit(remote)
        remote = urlunsplit((u.scheme, u.hostname or "", u.path, "", ""))
    elif not (remote and re.fullmatch(r"git@[A-Za-z0-9.-]+:[A-Za-z0-9_./-]+", remote)):
        remote = None
    status = git("status", "--porcelain")
    return {"version": adapters.read_json(safe(source, "framework/manifest.json"))["template_version"],
            "commit": git("rev-parse", "HEAD"), "commit_date": git("log", "-1", "--format=%cs"),
            "remote": remote, "dirty": bool(status) if status is not None else None,
            "content_sha256": fingerprint(files)}


def render(root):
    """Use this tool's renderer; never execute Python from an incoming release."""
    manifest, outputs = adapters.build_outputs(root)
    result = {p: {"data": data, "mode": adapters.output_mode(root, origin), "kind": "generated"}
              for p, (data, origin) in outputs.items()}
    registry = {"schema_version": 2 if adapters.integration_policy(root).get("entrypoints") else 1,
                "template_version": manifest["template_version"],
                "files": {p: adapters.generated_record(root, p, data, origin)
                          for p, (data, origin) in sorted(outputs.items())}}
    result["framework/generated-manifest.json"] = {
        "data": json_bytes(registry), "mode": 0o644, "kind": "generated"}
    return result


def metadata(files, source_info, name):
    records = {p: {"baseline_sha256": digest(v["data"]), "installed_sha256": digest(v["data"]),
                   "mode": v["mode"], "installed_mode": v["mode"], "kind": v["kind"]}
               for p, v in sorted(files.items())}
    return {"schema_version": SCHEMA, "project_name": name, "scaffolded_on": date.today().isoformat(),
            "scaffolded_from": source_info["remote"], "clo_author_commit": source_info["commit"],
            "source": source_info, "files": records}


def baseline_files(files):
    return {".clo-author/baseline/" + digest(v["data"]):
            {"data": v["data"], "mode": 0o600, "kind": "baseline"} for v in files.values()}


def text_field(value, label):
    if not value.strip() or any(ord(c) < 32 or ord(c) == 127 for c in value):
        raise PackageError(label + " must be nonempty text without control characters")
    return value


SCAFFOLD_GENERATED = frozenset(("README.md", "MEMORY.md", "SESSION_REPORT.md", "data/SOURCES.md",
                              "manuscript/PROMOTIONS.md", ".clo-author.json", "AGENTS.md", "CLAUDE.md"))


def scaffold_sources(source, *, curated_only=False):
    """Map new-project destinations to curated inputs; accept historical path-only lists."""
    source = root_path(source)
    manifest = read_file(source, "scripts/scaffold_manifest.txt", single_link=True)["data"].decode("utf-8")
    inputs, folded, formats = {}, set(), set()
    for number, line in enumerate(manifest.splitlines(), 1):
        entry = line.split("#", 1)[0].strip()
        if not entry:
            continue
        parts = entry.split(" <- ")
        if curated_only and len(parts) != 2:
            raise PackageError("Research previews require curated scaffold mappings")
        if len(parts) not in (1, 2):
            raise PackageError("Invalid scaffold mapping on line " + str(number))
        destination, origin = parts[0], parts[-1]
        components = destination.split("/")
        if ("\\" in destination or any(p in ("", ".", "..") for p in components)
                or any(ord(c) < 32 or ord(c) == 127 for c in destination)):
            raise PackageError("Unsafe seed destination: " + destination)
        reserved = {".git", ".claude", ".codex", ".agents", ".clo-author", "framework", "templates", "scaffold"}
        lowered = destination.casefold()
        reserved_files = {p.casefold() for p in SCAFFOLD_GENERATED | CUSTOM}
        if (components[0].casefold() in reserved or ".git" in {p.casefold() for p in components}
                or any(lowered == p or lowered.startswith(p + "/") or p.startswith(lowered + "/")
                       for p in reserved_files)):
            raise PackageError("Invalid seed destination: " + destination)
        if len(parts) == 2 and origin != "scaffold/" + destination:
            raise PackageError("Mapped scaffold inputs must use scaffold/<destination>: " + origin)
        # Only actual source locations are inspected; mapped destinations are lexical.
        safe(source, origin)
        if any(lowered == p or lowered.startswith(p + "/") or p.startswith(lowered + "/") for p in folded):
            raise PackageError("Duplicate, overlapping or case-colliding scaffold destination: " + destination)
        inputs[destination] = origin
        folded.add(lowered)
        formats.add(len(parts))
    if len(formats) > 1:
        raise PackageError("Do not mix curated mappings and historical scaffold paths")
    if not inputs:
        raise PackageError("Scaffold manifest must contain at least one seed")
    return inputs


def source_ledger(columns=8):
    """Return an empty registration table matching a verified importer."""
    if columns not in (7, 8):
        raise PackageError("Unknown source ledger format")
    path = "path" if columns == 8 else "path / URL"
    url = " source URL |" if columns == 8 else ""
    return ("# Data sources\n\nRegister original sources with scripts/ingest_raw.py.\n\n"
            f"| source | origin | {path} | acquired | sha256 (raw files) | license / access | note |{url}\n"
            + "|" + "---|" * columns + "\n")


# Only these reviewed documents and empty placeholders can supply an additive
# preview. Changing a generic template requires reviewing its digest here.
RESEARCH_DOCUMENTS = {
    "explorations/README.md": "caf05a2b2138e6e28adbf366f5dfcaecef1de7dc8e82eb7313cdabaff01dfc3d",
    "reference/VERIFICATION.md": "a4c44db46093f5f9a84710676bfdb7a53e413f466653efb152fa0570cb11d535",
    "coauthor_meetings/README.md": "afe9b352bda72af08c4034e3bcb60a33ebcf36581113f5c87bb94690d6c557ac",
}


def research_templates(source, requested, columns, *, contents=None):
    """Derive the review descriptors and optional create-only bytes from the same inputs."""
    inputs = scaffold_sources(source, curated_only=True)
    descriptions = {}
    for name in sorted(requested):
        if name == "data/SOURCES.md":
            content = source_ledger(columns).encode()
            descriptions[name] = {"template": "generated", "columns": columns, "sha256": digest(content),
                                  "mode": 0o600}
            if contents is not None:
                contents[name] = content
            continue
        origin = inputs.get(name)
        if not origin:
            raise PackageError("Missing curated scaffold mapping for " + name)
        template = read_file(source, origin, single_link=True)
        data = template["data"]
        expected = digest(b"") if name.endswith("/.gitkeep") else RESEARCH_DOCUMENTS.get(name)
        if digest(data) != expected or template["mode"] & 0o133:
            raise PackageError("Unreviewed scaffold contents or unsafe mode: " + origin)
        if name == "explorations/README.md":
            data = data.replace(b"_(none yet)_", b"_Prior work has not been indexed here._")
        descriptions[name] = {"template": origin, "source_sha256": expected,
                              "source_mode": template["mode"], "sha256": digest(data), "mode": 0o600}
        if contents is not None:
            contents[name] = data
    return descriptions


def read_style_profile(path):
    """Import a single explicitly chosen Markdown document as a private project input."""
    path = root_path(path)
    if path.suffix.lower() != ".md" or not path.is_file() or path.stat().st_nlink != 1:
        raise PackageError("A style profile must be a regular, unlinked Markdown file")
    data = path.read_bytes()
    if not data.decode("utf-8-sig").strip() or b"\0" in data:
        raise PackageError("A style profile must contain Markdown text")
    return {"data": data, "mode": 0o600, "kind": "preserve"}


def scaffold_files(source, name, field=None, institution=None, style_profile=None):
    """Construct the same complete payload for the wrapper and reviewed installer."""
    source = root_path(source)
    text_field(name, "Project name")
    if name in (".", "..") or "/" in name or "\\" in name:
        raise PackageError("Project name must be one ordinary directory name")
    files = load_release(source)
    distribution = strict_json(files["framework/distribution.json"]["data"])
    source_info = provenance(source, files)
    extras = excluded_extras(source, files)
    reserved = {p.casefold() for p in files} | {p.casefold() for p in SCAFFOLD_GENERATED}
    for path, origin in scaffold_sources(source).items():
        lowered = path.casefold()
        if any(lowered == p or lowered.startswith(p + "/") or p.startswith(lowered + "/") for p in reserved):
            raise PackageError("Invalid seed destination: " + path)
        files[path] = read_file(source, origin, "seed", single_link=True)
    project = files["PROJECT.md"]["data"].decode()
    values = {"Project": name, "Field": field, "Institution": institution}
    for key, value in values.items():
        if value is not None:
            text_field(value, key)
            project, count = re.subn(r"^\*\*" + key + r":\*\* .*$",
                                    lambda _: "**{}:** {}".format(key, value), project, flags=re.M)
            if count != 1:
                raise PackageError("PROJECT.md must have exactly one " + key + " field")
    files["PROJECT.md"] = dict(files["PROJECT.md"], data=project.encode())
    # A selected voice belongs to this project. Only the neutral release template
    # belongs in the portable baseline, just as on adoption of an existing profile.
    baseline = {p: v for p, v in files.items() if v["kind"] != "seed"}
    record = metadata(baseline, source_info, name)
    if style_profile is not None:
        files[STYLE_PROFILE] = read_style_profile(style_profile)
        record["files"][STYLE_PROFILE].update(installed_sha256=digest(files[STYLE_PROFILE]["data"]),
                                              installed_mode=files[STYLE_PROFILE]["mode"])
    with tempfile.TemporaryDirectory(prefix="clo-scaffold-check-") as temporary:
        candidate = Path(temporary)
        for p in baseline:
            put(candidate, p, files[p])
        files.update(render(candidate))
    profile = {"source": "selected" if style_profile is not None else "neutral",
               "sha256": record["files"][STYLE_PROFILE]["installed_sha256"]}
    # Older releases may supply an uncalibrated template without a named prose default.
    if "prose_fallback" in distribution:
        fallback = distribution["prose_fallback"]
        if not isinstance(fallback, str):
            raise PackageError("Prose fallback must be text")
        profile["prose_fallback"] = text_field(fallback, "Prose fallback")
    report = {"source": source_info, "excluded_extras": extras, "style_profile": profile,
              "native_skills_per_host": sum(p.startswith(".claude/skills/") and p.endswith("/SKILL.md") for p in files),
              "notice": "Native project/hooks trust must be reviewed in each host."}
    extra = {
        "README.md": "# " + name + "\n\nOpen PROJECT.md to configure this research project.\n\n"
        "Use Claude Code (`/name`) or Codex (`$name`). Review native project/hooks trust.\n"
        "Edit canonical framework sources, then run `python3 scripts/sync_adapters.py --write`.\n\n"
        "For updates, use the selected release's `scripts/upgrade_project.py plan --help`.\n"
        "A plan is read-only; use an external staging directory to prepare an apply.\n"
        "Keep `.clo-author.json` and `.clo-author/baseline/` with the project for portable upgrades.\n",
        "MEMORY.md": "# Project notes — " + name + "\n\nExplicitly requested project notes may be recorded here.\n"
        "Host durable memory remains subject to its own authorization policy.\n",
        "SESSION_REPORT.md": "# Session report — " + name + "\n\n" + date.today().isoformat() +
        ": Scaffolded from the source and content hashes recorded in `.clo-author.json`.\n",
        "data/SOURCES.md": source_ledger(),
        "manuscript/PROMOTIONS.md": "# Promotion ledger\n\nUse scripts/promote.py only after specific PI authorization.\n\n"
        "| date | status | target | source | script | commit | sha256 | reason | script_sha256 |\n"
        "|---|---|---|---|---|---|---|---|---|\n",
    }
    files.update({p: {"data": text.encode(), "mode": 0o644, "kind": "seed"} for p, text in extra.items()})
    files.update(baseline_files(baseline))
    files[".clo-author.json"] = {"data": json_bytes(record),
                                "mode": 0o644, "kind": "metadata"}
    report["files"] = len(files)
    return files, report


def scaffold(source, name, parent, field=None, institution=None, dry_run=False, style_profile=None):
    source, parent = root_path(source), root_path(parent)
    text_field(name, "Project name")
    if name in (".", "..") or "/" in name or "\\" in name:
        raise PackageError("Project name must be one ordinary directory name")
    if not parent.is_dir():
        raise PackageError("Destination parent must exist")
    target = safe(parent, name)
    if target.exists():
        raise PackageError("Destination already exists; scaffolding never overlays a project")
    files, report = scaffold_files(source, name, field, institution, style_profile)
    report.update(project=str(target), dry_run=dry_run)
    if dry_run:
        return report
    candidate = Path(tempfile.mkdtemp(prefix=".clo-scaffold-", dir=parent))
    try:
        for p, item in files.items():
            put(candidate, p, item)
        # No published project exists until all construction/validation succeeds.
        adapters.build_outputs(candidate)
        if target.exists() or target.is_symlink():
            raise PackageError("Destination appeared during construction; no files replaced")
        os.rename(candidate, target)
    finally:
        if candidate.exists():
            shutil.rmtree(candidate)
    report["files"] = len(files)
    return report


def scaffold_cli():
    parser = argparse.ArgumentParser(description="Create a new project without overlaying existing files.")
    parser.add_argument("name")
    parser.add_argument("--dest", default=os.environ.get("CLO_PROJECTS_DIR", str(Path(__file__).resolve().parents[2])))
    parser.add_argument("--field")
    parser.add_argument("--institution")
    parser.add_argument("--style-profile", metavar="FILE",
                        help="Copy this reviewed Markdown style guide into the new project only")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--git", action="store_true", help="Explicitly initialize and commit the new project")
    group.add_argument("--no-git", action="store_true", help="Do not initialize Git (default)")
    parser.add_argument("--github", nargs="?", const="private", choices=("private", "public"),
                        help="Explicitly initialize Git and publish the new repository")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    if args.github and args.no_git:
        parser.error("--github requires Git; do not combine with --no-git")
    try:
        result = scaffold(Path(__file__).resolve().parents[1], args.name, args.dest,
                          args.field, args.institution, args.dry_run, args.style_profile)
        print(json.dumps(result, indent=2))
        if not args.dry_run and (args.git or args.github):
            target = result["project"]
            subprocess.run(["git", "init", "-b", "main", target], check=True)
            subprocess.run(["git", "-C", target, "add", "-A"], check=True)
            subprocess.run(["git", "-C", target, "commit", "-m", "Scaffold research project"], check=True)
            if args.github:
                slug = re.sub(r"[^a-z0-9]+", "-", args.name.lower()).strip("-")
                subprocess.run(["gh", "repo", "create", slug, "--" + args.github,
                                "--source", target, "--remote", "origin", "--push"], check=True)
        return 0
    except (PackageError, adapters.AdapterError, OSError, ValueError, subprocess.CalledProcessError) as error:
        print("clo-author: " + str(error), file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(scaffold_cli())
