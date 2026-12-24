#!/usr/bin/env python3
"""Render native adapters from framework sources; refuse to overwrite local edits.

Python 3.9+, standard library only. Default invocation is a read-only drift check.
"""

import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import sys
import tempfile

import project_integration as integration

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


def load_layout(root, *, validate_locations=True):
    # hook_status uses the path helpers to inspect potentially incomplete installs.
    from framework.project_layout import load_layout as read_layout
    return read_layout(root, validate_locations=validate_locations)


class AdapterError(Exception):
    """Invalid source, unsafe path, or a local customization conflict."""


def digest(data):
    return hashlib.sha256(data).hexdigest()


def json_bytes(value):
    return (json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + "\n").encode("utf-8")


def safe_path(root, relative):
    """Reject ambiguous paths and every existing symlink component, even in-root ones."""
    if not isinstance(relative, str) or not relative or "\\" in relative:
        raise AdapterError("Invalid relative path: {!r}".format(relative))
    parts = relative.split("/")
    if any(part in ("", ".", "..") for part in parts) or PurePosixPath(relative).is_absolute():
        raise AdapterError("Unsafe relative path: " + relative)
    current = root
    for index, part in enumerate(parts):
        current = current / part
        if current.is_symlink():
            raise AdapterError("Symlink paths are not managed: " + relative)
        if index < len(parts) - 1 and current.exists() and not current.is_dir():
            raise AdapterError("Parent is not a directory: " + relative)
    try:
        current.resolve().relative_to(root.resolve())
    except ValueError:
        raise AdapterError("Path escapes project root: " + relative)
    return current


def output_path(root, relative):
    path = safe_path(root, relative)
    parts = PurePosixPath(relative).parts
    allowed = relative in ("CLAUDE.md", "AGENTS.md") or any(
        relative.startswith(prefix)
        for prefix in (".claude/skills/", ".claude/agents/", ".claude/rules/",
                       ".claude/references/", ".agents/skills/", ".codex/agents/")
    )
    forbidden = {".git", "hooks", "state", "settings.json", "settings.local.json", "hooks.json"}
    if not allowed or forbidden.intersection(parts):
        raise AdapterError("Destination is outside adapter ownership: " + relative)
    if path.exists() and not path.is_file():
        raise AdapterError("Destination is not a regular file: " + relative)
    return path


def read_json(path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        raise AdapterError("Cannot read {}: {}".format(path, error))


def read_source(root, relative):
    if not relative.startswith("framework/"):
        raise AdapterError("Sources must be inside framework/: " + relative)
    path = safe_path(root, relative)
    if not path.is_file():
        raise AdapterError("Missing source: " + relative)
    return path.read_bytes()


def integration_policy(root):
    path = safe_path(root, ".clo-author.json")
    try:
        return integration.policy(read_json(path)) if path.exists() else {}
    except (ValueError, AttributeError) as error:
        raise AdapterError(str(error)) from error


def generated_record(root, name, data, source):
    record = {"sha256": digest(data), "source": source}
    if name in integration.ENTRYPOINTS and name in integration_policy(root).get("entrypoints", []):
        try:
            record["block_sha256"] = integration.block_hash(data)
        except ValueError as error:
            raise AdapterError(name + ": " + str(error)) from error
    return record


def customized(root, name, data, record):
    if record is None:
        return True
    if "block_sha256" in record:
        if name not in integration_policy(root).get("entrypoints", []):
            raise AdapterError("Block ownership missing from project metadata: " + name)
        try:
            return integration.block_hash(data) != record["block_sha256"]
        except ValueError as error:
            raise AdapterError(name + ": " + str(error)) from error
    return digest(data) != record["sha256"]


def quoted(value):
    # JSON double-quoted scalars are also valid YAML and TOML basic strings.
    return json.dumps(value, ensure_ascii=False)


def frontmatter(metadata):
    lines = ["---"]
    for key, value in metadata.items():
        if isinstance(value, bool):
            value = "true" if value else "false"
        elif isinstance(value, str):
            value = quoted(value)
        else:
            raise AdapterError("Unsupported metadata value for " + key)
        lines.append("{}: {}".format(key, value))
    return "\n".join(lines) + "\n---\n\n"


def marked_markdown(body, source):
    marker = "<!-- Generated by scripts/sync_adapters.py from {}; edit the source. -->\n\n".format(source)
    # Preserve Claude rule path scopes by keeping frontmatter first.
    if body.startswith("---\n"):
        end = body.find("\n---\n", 4)
        if end == -1:
            raise AdapterError("Unclosed source frontmatter: " + source)
        return body[:end + 5] + "\n" + marker + body[end + 5:].lstrip("\n")
    return marker + body


def codex_text(body, skills):
    if skills:
        names = "|".join(re.escape(name) for name in sorted(skills, key=lambda item: (-len(item), item)))
        # Command contexts only: never rewrite URLs, filesystem paths, or /skill.ext.
        pattern = r"(?<![\w/.:$-])/(" + names + r")(?=$|[\s`'\"),\]:;])"
        body = re.sub(pattern, lambda match: "$" + match.group(1), body)
    return body.replace("$ARGUMENTS", "request arguments")


def runtime_prefix(host, skill=None):
    text = "Runtime: follow `framework/CONTRACT.md` and `framework/adapters/{}.md` if not already loaded.".format(host)
    if skill:
        text += " Relative resources for this workflow resolve under `framework/skills/{}/`.".format(skill)
    return text + "\n\n"


def codex_role(name, description, body, skills):
    source = "framework/agents/{}.md".format(name)
    header = "# Generated by scripts/sync_adapters.py from {}; edit the source.\n".format(source)
    return (header + "name = {}\ndescription = {}\ndeveloper_instructions = {}\n".format(
        quoted("clo-" + name), quoted(codex_text(description, skills)),
        quoted(runtime_prefix("codex") + codex_text(body, skills)))).encode("utf-8")


def project_metadata(root):
    text = safe_path(root, "PROJECT.md").read_text(encoding="utf-8")
    lines = []
    for key in ("Project", "Institution", "Field", "Branch"):
        matches = re.findall(r"^\*\*" + key + r":\*\*[^\n]*$", text, re.MULTILINE)
        if len(matches) != 1:
            raise AdapterError("PROJECT.md must contain exactly one **{}:** line".format(key))
        lines.append(matches[0])
    matches = re.findall(r"^Output organization:[^\n]*$", text, re.MULTILINE)
    if len(matches) != 1:
        raise AdapterError("PROJECT.md must contain exactly one Output organization: line")
    try:
        paths = load_layout(root).paths()
    except ValueError as error:
        raise AdapterError(str(error)) from error
    layout = ("Manuscript paths: `" + paths["main"] + "`; tables: `" + paths["tables"]
              + "`; figures: `" + paths["figures"] + "`; bibliography: `" + paths["bibliography"]
              + "`. Configure these in project-owned `project-layout.json`; see `framework/project-layout.md`.")
    return "\n".join(lines) + "\n\n" + matches[0] + "\n\n" + layout


def validate_entries(manifest, section):
    entries = manifest.get(section)
    if not isinstance(entries, list):
        raise AdapterError("Manifest {} must be a list".format(section))
    seen = set()
    for entry in entries:
        if not isinstance(entry, dict):
            raise AdapterError("Invalid {} entry".format(section))
        name = entry.get("name")
        if not isinstance(name, str) or not re.fullmatch(r"[a-z][a-z0-9-]*", name) or name in seen:
            raise AdapterError("Invalid or duplicate {} name: {!r}".format(section, name))
        if not isinstance(entry.get("description"), str) or not entry["description"].strip():
            raise AdapterError("Missing description: " + name)
        if "template_only" in entry and (section != "skills" or not isinstance(entry["template_only"], bool)):
            raise AdapterError("template_only must be a boolean skill selector: " + name)
        metadata = entry.get("claude_metadata", {})
        allowed = {"tools", "model"} if section == "agents" else {
            "argument-hint", "allowed-tools", "user-invocable", "disable-model-invocation"}
        if not isinstance(metadata, dict) or set(metadata) - allowed:
            raise AdapterError("Unsupported Claude metadata: " + name)
        for key, value in metadata.items():
            required_type = bool if key in ("user-invocable", "disable-model-invocation") else str
            if not isinstance(value, required_type):
                raise AdapterError("Invalid {} metadata for {}".format(key, name))
        seen.add(name)
    return sorted(entries, key=lambda entry: entry["name"])


def rule_scopes(body, layout):
    """Adapt only native rule scope declarations; canonical prose stays shared."""
    if not body.startswith("---\n") or "\n---\n" not in body[4:]:
        return body
    end = body.index("\n---\n", 4)
    replacements = (("manuscript/tables", layout.path(layout.tables)),
                    ("manuscript/figures", layout.path(layout.figures)),
                    ("manuscript/talks", layout.path(layout.talks)),
                    ("manuscript", layout.directory))

    def scope(match):
        value = match.group(1)
        if value == "Bibliography_base.bib":
            value = layout.bibliography
        else:
            for before, after in replacements:
                if value == before or value.startswith(before + "/"):
                    value = after + value[len(before):]
                    break
        return "  - " + quoted(value)

    return re.sub(r'^  - "([^"\n]+)"$', scope, body[:end], flags=re.M) + body[end:]


def build_outputs(root):
    manifest = read_json(safe_path(root, "framework/manifest.json"))
    if not isinstance(manifest, dict) or manifest.get("schema_version") != 1:
        raise AdapterError("Unsupported framework manifest schema")
    if not isinstance(manifest.get("template_version"), str):
        raise AdapterError("Missing template_version")
    skills = validate_entries(manifest, "skills")
    agents = validate_entries(manifest, "agents")
    skill_names = [entry["name"] for entry in skills]
    outputs = {}
    try:
        layout = load_layout(root)
    except ValueError as error:
        raise AdapterError(str(error)) from error

    def add(target, source, body):
        output_path(root, target)
        if target in outputs:
            raise AdapterError("Duplicate destination: " + target)
        outputs[target] = (body.encode("utf-8") if isinstance(body, str) else body, source)

    for entry in skills:
        name = entry["name"]
        if entry.get("template_only") and not safe_path(root, "scripts/new_research_project.sh").is_file():
            continue
        source = "framework/skills/{}/workflow.md".format(name)
        body = read_source(root, source).decode("utf-8")
        for host, directory in (("claude", ".claude"), ("codex", ".agents")):
            description = entry["description"]
            host_body = body
            if host == "codex":
                description = codex_text(description, skill_names)
                host_body = codex_text(body, skill_names)
            metadata = {"name": name, "description": description}
            if host == "claude":
                metadata.update(entry.get("claude_metadata", {}))
            rendered = frontmatter(metadata) + marked_markdown(runtime_prefix(host, name) + host_body, source)
            add("{}/skills/{}/SKILL.md".format(directory, name), source, rendered)
        resource_root = safe_path(root, "framework/skills/" + name)
        for resource in sorted(resource_root.rglob("*")):
            source_path = resource.relative_to(root).as_posix()
            safe_path(root, source_path)
            if not resource.is_file() or resource == resource_root / "workflow.md":
                continue
            suffix = resource.relative_to(resource_root).as_posix()
            for directory in (".claude", ".agents"):
                content = resource.read_bytes()
                if resource.suffix == ".md":
                    resource_text = content.decode("utf-8")
                    if directory == ".agents":
                        resource_text = codex_text(resource_text, skill_names)
                    content = marked_markdown(resource_text, source_path)
                add("{}/skills/{}/{}".format(directory, name, suffix), source_path, content)
        if entry.get("claude_metadata", {}).get("disable-model-invocation") is True:
            target = ".agents/skills/{}/agents/openai.yaml".format(name)
            policy = "# Generated by scripts/sync_adapters.py from framework/manifest.json\npolicy:\n  allow_implicit_invocation: false\n"
            add(target, "framework/manifest.json", policy)

    for entry in agents:
        name = entry["name"]
        source = "framework/agents/{}.md".format(name)
        body = read_source(root, source).decode("utf-8")
        metadata = {"name": name, "description": entry["description"]}
        metadata.update(entry.get("claude_metadata", {}))
        add(".claude/agents/{}.md".format(name), source,
            frontmatter(metadata) + marked_markdown(runtime_prefix("claude") + body, source))
        add(".codex/agents/clo-{}.toml".format(name), source,
            codex_role(name, entry["description"], body, skill_names))

    for section in ("rules", "references"):
        directory = safe_path(root, "framework/" + section)
        if not directory.is_dir():
            raise AdapterError("Missing source directory: framework/" + section)
        for path in sorted(directory.rglob("*")):
            source = path.relative_to(root).as_posix()
            safe_path(root, source)
            if path.is_file() and path.suffix == ".md":
                suffix = path.relative_to(directory).as_posix()
                body = path.read_text(encoding="utf-8")
                if section == "rules":
                    body = rule_scopes(body, layout)
                add(".claude/{}/{}".format(section, suffix), source,
                    marked_markdown(body, source))

    entrypoints = manifest.get("entrypoints")
    if not isinstance(entrypoints, dict) or set(entrypoints) != {"CLAUDE.md", "AGENTS.md"}:
        raise AdapterError("Manifest must declare exactly CLAUDE.md and AGENTS.md entrypoints")
    contract = read_source(root, "framework/CONTRACT.md").decode("utf-8").rstrip()
    metadata = project_metadata(root)
    for target, source in sorted(entrypoints.items()):
        body = read_source(root, source).decode("utf-8")
        body = body.replace("{{PROJECT_METADATA}}", metadata).replace("{{CONTRACT}}", contract)
        if re.search(r"\{\{[A-Z_]+\}\}", body):
            raise AdapterError("Unresolved entrypoint token: " + source)
        if target == "AGENTS.md":
            body = codex_text(body, skill_names)
        rendered = marked_markdown(body, source)
        if target in integration_policy(root).get("entrypoints", []):
            path = safe_path(root, target)
            try:
                rendered = integration.compose(path.read_bytes() if path.exists() else None,
                                               rendered.encode()).decode()
            except ValueError as error:
                raise AdapterError(target + ": " + str(error)) from error
        add(target, source, rendered)
    retired = manifest.get("retired", [])
    known_legacy = {".codex/agents/{}.toml".format(entry["name"]) for entry in agents}
    if not isinstance(retired, list) or any(path not in known_legacy for path in retired):
        raise AdapterError("Retired outputs must be known legacy Codex agent paths")
    if len(set(retired)) != len(retired) or set(retired).intersection(outputs):
        raise AdapterError("Duplicate or active retired destination")
    return manifest, outputs


def read_hash_registry(root, relative):
    data = read_json(safe_path(root, relative))
    if not isinstance(data, dict) or not isinstance(data.get("files"), dict):
        raise AdapterError("Invalid files registry: " + relative)
    for name, record in data["files"].items():
        safe_path(root, name)
        if not isinstance(record, dict) or not isinstance(record.get("sha256"), str) or not re.fullmatch(r"[0-9a-f]{64}", record["sha256"]):
            raise AdapterError("Invalid SHA-256 record: " + name)
        if "block_sha256" in record and (name not in integration.ENTRYPOINTS or
                not isinstance(record["block_sha256"], str) or
                not re.fullmatch(r"[0-9a-f]{64}", record["block_sha256"])):
            raise AdapterError("Invalid managed block record: " + name)
    return data


def output_mode(root, source):
    """Generated copies must not broaden access to their inputs or existing views."""
    mode = 0o644
    for relative in ("PROJECT.md", "framework/manifest.json", "framework/CONTRACT.md", source):
        path = safe_path(root, relative)
        if path.is_file():
            mode &= path.stat().st_mode & 0o666
    return mode


def atomic_write(path, content, mode=0o644):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(dir=str(path.parent), prefix=".sync-", delete=False) as stream:
            temporary = Path(stream.name)
            stream.write(content)
        if path.exists():
            mode &= path.stat().st_mode & 0o666
        temporary.chmod(mode)
        os.replace(str(temporary), str(path))
    finally:
        if temporary is not None and temporary.exists():
            temporary.unlink()


def synchronize(root, write=False, bootstrap=None):
    root = Path(root).resolve()
    manifest, outputs = build_outputs(root)
    registry_name = "framework/generated-manifest.json"
    registry_path = safe_path(root, registry_name)
    previous = read_hash_registry(root, registry_name) if registry_path.exists() else {"files": {}}
    if registry_path.exists() and previous.get("schema_version") not in (1, 2):
        raise AdapterError("Unsupported generated manifest schema")
    baseline = {"files": {}}
    if bootstrap:
        bootstrap_path = Path(bootstrap)
        if bootstrap_path.is_absolute():
            try:
                bootstrap = bootstrap_path.relative_to(root).as_posix()
            except ValueError:
                raise AdapterError("Bootstrap registry must be inside the project root")
        baseline = read_hash_registry(root, bootstrap)
    if bootstrap and previous["files"]:
        raise AdapterError("Bootstrap is only allowed before the first generated manifest")

    records = {name: generated_record(root, name, data, source)
               for name, (data, source) in sorted(outputs.items())}
    desired_registry = {"schema_version": 2 if integration_policy(root).get("entrypoints") else 1,
                        "template_version": manifest["template_version"], "files": records}
    stale = (set(previous["files"]) - set(outputs)) | set(manifest.get("retired", []))
    conflicts, drift, changes, removals = [], [], [], []
    for name, (data, source) in sorted(outputs.items()):
        path = output_path(root, name)
        current = path.read_bytes() if path.exists() else None
        mode = output_mode(root, source)
        actual_mode = path.stat().st_mode & 0o777 if path.exists() else None
        if actual_mode is not None:
            mode &= actual_mode
        if current != data or actual_mode != mode:
            label = "missing" if current is None else "mode" if current == data else "changed"
            drift.append(label + ": " + name)
            changes.append((path, data, mode))
        if current is not None:
            expected = previous["files"].get(name) or baseline["files"].get(name)
            if customized(root, name, current, expected):
                conflicts.append("Local or unmanaged file: " + name)

    for name in sorted(stale):
        path = output_path(root, name)
        if not path.exists():
            continue
        drift.append("stale: " + name)
        expected = previous["files"].get(name) or baseline["files"].get(name)
        if expected is None or digest(path.read_bytes()) != expected["sha256"]:
            conflicts.append("Unverified or customized stale file: " + name)
        else:
            removals.append(path)

    roles = safe_path(root, ".codex/agents")
    known_names = {entry["name"] for entry in manifest["agents"]}
    if roles.exists():
        for path in sorted(roles.glob("*.toml")):
            name = path.relative_to(root).as_posix()
            if name not in outputs and name not in stale and (path.stem.startswith("clo-") or path.stem in known_names):
                output_path(root, name)
                drift.append("unexpected role (preserved): " + name)
                conflicts.append("Unmanaged research role: " + name)

    registry_content = json_bytes(desired_registry)
    if not registry_path.exists() or registry_path.read_bytes() != registry_content:
        drift.append("changed: " + registry_name)
    if not write:
        return drift
    if conflicts:
        raise AdapterError("No files written; resolve customization conflicts:\n" + "\n".join(conflicts))
    # Every content conflict and every path is checked before the first mutation.
    for path, data, mode in changes:
        atomic_write(path, data, mode)
    for path in removals:
        path.unlink()
    if not registry_path.exists() or registry_path.read_bytes() != registry_content:
        atomic_write(registry_path, registry_content)
    return drift


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--check", action="store_true", help="Read-only drift check (default)")
    mode.add_argument("--write", action="store_true", help="Update unchanged managed adapters")
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--bootstrap", help="One-time baseline JSON, relative to project root")
    args = parser.parse_args(argv)
    try:
        drift = synchronize(args.root, write=args.write, bootstrap=args.bootstrap)
    except (AdapterError, OSError, UnicodeError) as error:
        print(str(error), file=sys.stderr)
        return 2
    for line in drift:
        print(line)
    if args.write:
        print("Adapters synchronized." if drift else "Adapters already synchronized.")
    elif not drift:
        print("Adapters match canonical sources.")
    return 0 if args.write or not drift else 1


if __name__ == "__main__":
    sys.exit(main())
