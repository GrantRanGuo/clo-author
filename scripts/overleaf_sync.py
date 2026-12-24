#!/usr/bin/env python3
"""Selected-file Overleaf sync; each upload needs a fresh, explicit PI instruction.

Python 3.9+, Git and POSIX locking. No third-party modules or stored credentials.
Approval text records the host-verified instruction; it cannot authenticate a PI.
"""
import argparse
from contextlib import contextmanager
from datetime import datetime, timezone
import fcntl
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import stat
import subprocess
import sys
import tempfile
import uuid

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from framework.project_layout import load_layout


STATE = ".clo-author/state/overleaf"
MAX_FILE = 50 * 1024 * 1024
MAX_TOTAL = 250 * 1024 * 1024
MAX_FILES = 2000
PLAN_HOURS = 24
SUFFIXES = {".tex", ".bib", ".sty", ".cls", ".bst", ".bbx", ".cbx", ".lbx",
            ".def", ".cfg", ".clo", ".png", ".jpg", ".jpeg", ".pdf", ".eps",
            ".svg", ".otf", ".ttf"}


class SyncError(Exception):
    """Refuse an unsafe, stale or unauthorized sync operation."""


def encoded(value):
    return (json.dumps(value, indent=2, sort_keys=True, ensure_ascii=False) + "\n").encode()


def digest(data):
    return hashlib.sha256(data).hexdigest()


def now():
    return datetime.now(timezone.utc).isoformat()


def read_json(path):
    def unique(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise SyncError("Duplicate JSON field")
            result[key] = value
        return result
    try:
        value = json.loads(read_regular(path), object_pairs_hook=unique)
    except (ValueError, UnicodeError) as exc:
        raise SyncError("Invalid JSON: " + path.name) from exc
    if not isinstance(value, dict):
        raise SyncError("Expected a JSON object: " + path.name)
    return value


def relative(value):
    if (not isinstance(value, str) or not value or "\\" in value
            or any(ord(c) < 32 or ord(c) == 127 for c in value)
            or any(p in ("", ".", "..") or p.lower() == ".git" for p in value.split("/"))
            or PurePosixPath(value).is_absolute()):
        raise SyncError("Expected a safe project-relative file path")
    return value


def safe(root, name):
    path = root / relative(name)
    for part in (path, *path.parents):
        if part == root.parent:
            break
        if part.is_symlink():
            raise SyncError("Symlinks are not supported: " + name)
    return path


def read_regular(path, limit=MAX_FILE):
    meta = path.lstat()
    if not stat.S_ISREG(meta.st_mode) or meta.st_nlink != 1:
        raise SyncError("Expected a regular, unlinked file: " + path.name)
    if meta.st_size > limit:
        raise SyncError("File exceeds the file/remaining total size limit: " + path.name)
    with path.open("rb") as stream:
        data = stream.read(limit + 1)
    if len(data) > limit:
        raise SyncError("File grew beyond its size limit: " + path.name)
    return data


def save(path, data, exclusive=False):
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    if exclusive:
        with path.open("xb") as stream:
            os.chmod(path, 0o600)
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        return
    if path.exists():
        read_regular(path)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as stream:
        temporary = Path(stream.name)
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())
    try:
        os.replace(temporary, path)
    finally:
        if temporary.exists():
            temporary.unlink()


def normalize_url(value):
    # Reject passwords, alternate hosts, query strings, options and URL rewrites.
    if not isinstance(value, str) or not re.fullmatch(
            r"https://(?:git@)?git\.overleaf\.com/[a-zA-Z0-9]+", value):
        raise SyncError("Use https://git@git.overleaf.com/PROJECT_ID without a token")
    return value.replace("https://git.overleaf.com/", "https://git@git.overleaf.com/")


def manuscript_file(value, source=False, layout=None):
    relative(value)
    parts = PurePosixPath(value).parts
    if any(p.startswith(".") for p in parts):
        raise SyncError("Hidden files are not manuscript sync inputs")
    if source and not (layout or load_layout(Path(__file__).resolve().parents[1])).source_allowed(value):
        raise SyncError("Select working-paper files within the configured manuscript layout; talks and replication files are excluded")
    if Path(value).suffix.lower() not in SUFFIXES and parts[-1] != "latexmkrc":
        raise SyncError("Unsupported manuscript file type: " + value)
    return value


def validate_names(names):
    """Reject file/directory collisions and case aliases on portable snapshots."""
    files, prefixes = set(), {}
    for name in names:
        key = name.casefold()
        if key in files:
            raise SyncError("Duplicate or case-colliding file paths")
        files.add(key)
        parts = name.split("/")
        for index in range(1, len(parts) + 1):
            prefix = "/".join(parts[:index])
            if prefixes.setdefault(prefix.casefold(), prefix) != prefix:
                raise SyncError("Case-colliding directory paths")
    for name in files:
        if any(str(parent) in files for parent in PurePosixPath(name).parents if str(parent) != "."):
            raise SyncError("File/directory conflict in paths")


def configuration(root):
    try:
        layout = load_layout(root)
    except ValueError as exc:
        raise SyncError(str(exc)) from exc
    config = read_json(safe(root, STATE + "/config.json"))
    if set(config) != {"url", "branch", "main", "files", "delete"}:
        raise SyncError("Config requires exactly url, branch, main, files and delete")
    config["url"] = normalize_url(config["url"])
    if config["branch"] not in (None, "main", "master"):
        raise SyncError("Branch must be null (discover), main or master")
    files = config["files"]
    if not isinstance(files, dict) or not files or len(files) > MAX_FILES:
        raise SyncError("files must map exact source paths to exact destination paths")
    for source, target in files.items():
        manuscript_file(source, source=True, layout=layout)
        manuscript_file(target)
        safe(root, source)
    destinations = list(files.values())
    if not isinstance(config["delete"], list) or len(config["delete"]) > MAX_FILES:
        raise SyncError("delete must list exact remote file paths")
    for target in config["delete"]:
        manuscript_file(target)
    combined = destinations + config["delete"]
    validate_names(combined)
    if config["main"] not in destinations or not config["main"].endswith(".tex"):
        raise SyncError("main must name a mapped destination .tex file")
    return config


def git_env(extra=None):
    environment = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    environment.update(GIT_TERMINAL_PROMPT="0", GIT_CONFIG_NOSYSTEM="1")
    if extra:
        environment.update(extra)
    return environment


def run_git(args, cwd, data=None, extra=None):
    try:
        result = subprocess.run(["git", "--literal-pathspecs", "-c", "http.followRedirects=false", *args],
                                cwd=cwd, input=data, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                env=git_env(extra), timeout=60, check=False)
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise SyncError("Git unavailable or timed out; inspect authentication/network privately") from exc
    if result.returncode:
        # Git and credential helpers can put credentials in stderr; never echo it.
        raise SyncError("Git operation failed; inspect authentication, network or conflicts privately")
    return result.stdout


class Sync:
    def __init__(self, root):
        self.root = Path(root).absolute()
        for path in (self.root, *self.root.parents):
            if path.is_symlink() and str(path) not in ("/tmp", "/var"):
                raise SyncError("Project root must not traverse a symlink")
        self.root = self.root.resolve()
        if not (self.root / "PROJECT.md").is_file():
            raise SyncError("Run in a clo-author project or specify --root")
        self.state = safe(self.root, STATE)
        self.repo = safe(self.root, STATE + "/bridge.git")

    @contextmanager
    def locked(self):
        self.state.mkdir(parents=True, exist_ok=True, mode=0o700)
        path = safe(self.root, STATE + "/sync.lock")
        if path.exists():
            read_regular(path)
        with path.open("a+b") as handle:
            os.chmod(path, 0o600)
            try:
                fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError as exc:
                raise SyncError("Another Overleaf operation is running") from exc
            try:
                yield
            finally:
                fcntl.flock(handle, fcntl.LOCK_UN)

    def git(self, *args, data=None, extra=None):
        return run_git(["--git-dir=" + str(self.repo), *args], self.root, data, extra)

    def network_git(self, config, *args):
        # Exact URL scope also overrides more-specific persistent http settings.
        return self.git("-c", "http." + config["url"] + ".followRedirects=false", *args)

    def connect(self, config, branch=None):
        if not self.repo.exists():
            run_git(["init", "--bare", "--template=", str(self.repo)], self.root)
        self.git("config", "--local", "--replace-all", "remote.overleaf.url", config["url"])
        self.git("config", "--local", "push.default", "nothing")
        # All URL rewrites (including pushInsteadOf) require a new reviewed configuration.
        for push in (False, True):
            args = ["remote", "get-url"]
            if push:
                args.append("--push")
            effective = self.git(*args, "--all", "overleaf").decode().splitlines()
            if effective != [config["url"]]:
                raise SyncError("Git URL rewrites or multiple destinations are not supported")
        branch = branch or config["branch"]
        if branch is None:
            refs = self.network_git(config, "ls-remote", "--symref", "overleaf", "HEAD").decode()
            match = re.search(r"^ref: refs/heads/(main|master)\s+HEAD$", refs, re.M)
            if not match:
                raise SyncError("Cannot discover branch; set main or master in config")
            branch = match.group(1)
        if branch not in ("main", "master"):
            raise SyncError("Unsupported remote branch")
        self.network_git(config, "fetch", "--no-tags", "overleaf", "refs/heads/" + branch)
        head = self.git("rev-parse", "FETCH_HEAD^{commit}").decode().strip()
        return branch, head

    def entries(self, revision):
        entries = {}
        for row in self.git("ls-tree", "-rz", revision).split(b"\0"):
            if not row:
                continue
            metadata, name = row.split(b"\t", 1)
            mode, kind, oid = metadata.decode().split()
            name = relative(name.decode("utf-8"))
            if kind != "blob" or mode not in ("100644", "100755"):
                raise SyncError("Remote symlinks and submodules are not supported")
            entries[name] = oid
        if len(entries) > MAX_FILES:
            raise SyncError("Remote exceeds the 2000-file limit")
        validate_names(entries)
        return entries

    def sources(self, config):
        files, remaining = {}, MAX_TOTAL
        for source in config["files"]:
            data = read_regular(safe(self.root, source), limit=min(MAX_FILE, remaining))
            files[source] = data
            remaining -= len(data)
        return files

    def tree(self, config, base, files):
        entries = self.entries(base)
        # A mapping cannot silently replace a remote directory or a case alias.
        final = set(entries) - set(config["delete"])
        final.update(config["files"].values())
        validate_names(final)
        for target in config["delete"]:
            if target not in entries:
                raise SyncError("Requested remote deletion does not exist: " + target)
        with tempfile.TemporaryDirectory(prefix="index-", dir=self.state) as folder:
            extra = {"GIT_INDEX_FILE": str(Path(folder) / "index")}
            self.git("read-tree", base, extra=extra)
            for target in config["delete"]:
                self.git("update-index", "-z", "--index-info", extra=extra,
                         data=("0 " + "0" * 40 + "\t" + target + "\0").encode())
            for source, target in config["files"].items():
                oid = self.git("hash-object", "-w", "--stdin", data=files[source]).decode().strip()
                self.git("update-index", "--add", "--cacheinfo", "100644", oid, target, extra=extra)
            return self.git("write-tree", extra=extra).decode().strip()

    def export(self, revision, destination):
        entries = self.entries(revision)
        total = 0
        for name, oid in entries.items():
            size = int(self.git("cat-file", "-s", oid))
            total += size
            if size > MAX_FILE or total > MAX_TOTAL:
                raise SyncError("Remote snapshot exceeds file/total size limits")
            save(safe(destination, name), self.git("cat-file", "blob", oid), exclusive=True)

    def validate_preview(self, tree, folder):
        expected = self.entries(tree)
        actual, remaining = {}, MAX_TOTAL
        for path in folder.rglob("*"):
            if path.is_symlink():
                raise SyncError("Preview changed: symlink found")
            if path.is_dir():
                continue
            name = path.relative_to(folder).as_posix()
            if name not in expected:
                raise SyncError("Preview files changed; an extra file was found")
            data = read_regular(safe(folder, name), limit=min(MAX_FILE, remaining))
            remaining -= len(data)
            actual[name] = self.git("hash-object", "--stdin", data=data).decode().strip()
        if actual != expected:
            raise SyncError("Preview files changed; prepare again and obtain fresh PI approval")

    def pull(self):
        config = configuration(self.root)
        branch, base = self.connect(config)
        name = "incoming/" + base[:12] + "-" + uuid.uuid4().hex[:12]
        folder = safe(self.root, STATE + "/" + name)
        folder.mkdir(parents=True, mode=0o700)
        self.export(base, folder / "files")
        save(folder / "snapshot.json", encoded({"url": config["url"], "branch": branch,
                                               "remote_base": base, "created_at": now()}))
        return {"status": "pulled_for_review", "remote_base": base, "snapshot": str(folder),
                "note": "Local manuscript unchanged. Review and integrate incoming changes before preparing a push."}

    def prepare(self):
        config = configuration(self.root)
        branch, base = self.connect(config)
        files = self.sources(config)
        tree = self.tree(config, base, files)
        patch = self.git("diff", "--no-ext-diff", "--no-textconv", "--binary", base, tree, "--")
        if not patch:
            return {"status": "up_to_date", "remote_base": base}
        changes = self.git("diff", "--no-ext-diff", "--no-textconv", "--stat", base, tree, "--").decode()
        review = ("# Overleaf push preview\n\nPlan ID: the parent folder name, also printed by prepare.\n\nDestination: " + config["url"]
                  + "\n\nBranch: `" + branch + "`; remote base: `" + base + "`\n\nMain file: `"
                  + config["main"] + "`\n\n```text\n" + changes + "```\n\n"
                  "Read diff.patch and files/ before requesting PI approval. Binary assets need visual review. "
                  "This is a selected-file replacement, not an automatic merge: reconcile coauthor edits first. "
                  "Unmapped remote files are preserved; only configured deletions are removed.\n\n"
                  "No upload has occurred. Approval must explicitly authorize one push of this plan to this "
                  "destination. A request to edit, compile, prepare or set up sync is not push approval. "
                  "Approval expires with this plan after 24 hours and is consumed by one push attempt. "
                  "Keep this preview unchanged; compile a separate copy of files/.\n")
        plan = {"schema": 1, "created_at": now(), "nonce": uuid.uuid4().hex,
                "layout_sha256": load_layout(self.root).fingerprint,
                "url": config["url"], "branch": branch, "remote_base": base, "tree": tree,
                "config_sha256": digest(encoded(config)), "diff_sha256": digest(patch),
                "review_sha256": digest(review.encode()),
                "sources": {name: digest(data) for name, data in files.items()}}
        plan_id = digest(encoded(plan))
        folder = safe(self.root, STATE + "/plans/" + plan_id)
        folder.mkdir(parents=True, mode=0o700)
        save(folder / "diff.patch", patch, exclusive=True)
        self.export(tree, folder / "files")
        save(folder / "review.md", review.encode(), exclusive=True)
        # A partial export must never leave an actionable plan.
        save(folder / "plan.json", encoded(plan), exclusive=True)
        return {"status": "awaiting_explicit_PI_approval", "plan": plan_id,
                "review": str(folder / "review.md"), "diff": str(folder / "diff.patch")}

    def push(self, plan_id, approval, approval_ref):
        if not approval or not approval.strip() or not approval_ref or not approval_ref.strip():
            raise SyncError("Explicit PI approval text and its conversation/reference are required")
        if len(approval) > 4000 or len(approval_ref) > 1000:
            raise SyncError("Approval evidence is too long")
        if not re.fullmatch(r"[0-9a-f]{64}", plan_id or ""):
            raise SyncError("Supply the exact prepared plan hash")
        folder = safe(self.root, STATE + "/plans/" + plan_id)
        plan = read_json(safe(folder, "plan.json"))
        if digest(encoded(plan)) != plan_id or plan.get("schema") != 1:
            raise SyncError("Plan has changed; prepare a fresh preview")
        attempt_path = safe(folder, "attempt.json")
        record = {"plan": plan_id, "attempted_at": now(), "pi_approval": approval,
                  "approval_ref": approval_ref, "status": "attempting"}
        try:
            save(attempt_path, encoded(record), exclusive=True)
        except FileExistsError as exc:
            raise SyncError("Plan approval already consumed; prepare again and obtain fresh PI approval") from exc
        try:
            age = (datetime.now(timezone.utc) - datetime.fromisoformat(plan["created_at"])).total_seconds()
            if not 0 <= age <= PLAN_HOURS * 3600:
                raise SyncError("Plan expired; prepare again and obtain fresh PI approval")
            config = configuration(self.root)
            if plan.get("layout_sha256") != load_layout(self.root).fingerprint:
                raise SyncError("Manuscript layout changed; prepare again and obtain fresh PI approval")
            if digest(encoded(config)) != plan["config_sha256"] or config["url"] != plan["url"]:
                raise SyncError("Configuration changed; prepare again and obtain fresh PI approval")
            files = self.sources(config)
            if {name: digest(data) for name, data in files.items()} != plan["sources"]:
                raise SyncError("Local sources changed; prepare again and obtain fresh PI approval")
            if digest(read_regular(safe(folder, "diff.patch"))) != plan["diff_sha256"]:
                raise SyncError("Preview changed; prepare again and obtain fresh PI approval")
            if digest(read_regular(safe(folder, "review.md"))) != plan["review_sha256"]:
                raise SyncError("Preview changed; prepare again and obtain fresh PI approval")
            self.validate_preview(plan["tree"], safe(folder, "files"))
            branch, base = self.connect(config, branch=plan["branch"])
            if base != plan["remote_base"]:
                raise SyncError("Overleaf changed; pull/reconcile, prepare again and obtain fresh PI approval")
            tree = self.tree(config, base, files)
            if tree != plan["tree"]:
                raise SyncError("Outgoing tree changed; prepare a fresh preview")
            patch = self.git("diff", "--no-ext-diff", "--no-textconv", "--binary", base, tree, "--")
            if digest(patch) != plan["diff_sha256"]:
                raise SyncError("Outgoing diff changed; prepare a fresh preview")
            commit = self.git("-c", "user.name=clo-author Overleaf sync", "-c",
                              "user.email=overleaf-sync@localhost", "commit-tree", tree, "-p", base,
                              data=("PI-approved Overleaf draft " + plan_id + "\n").encode()).decode().strip()
            record["commit"] = commit
            save(attempt_path, encoded(record))
            # Explicit single destination/ref, fast-forward only. No force, retry or tags.
            self.network_git(config, "-c", "push.followTags=false", "-c", "remote.overleaf.mirror=false",
                             "push", "--porcelain", "overleaf", commit + ":refs/heads/" + branch)
            record["status"] = "pushed"
        except Exception:
            record["status"] = "failed_or_unconfirmed"
            save(attempt_path, encoded(record))
            raise
        save(attempt_path, encoded(record))
        return {"status": "pushed", "plan": plan_id, "commit": commit, "receipt": str(attempt_path)}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", default=".")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("status", help="Validate configuration without contacting Overleaf")
    commands.add_parser("template", help="Print an offline starter mapping for the configured manuscript layout")
    commands.add_parser("pull", help="Download into a new review snapshot; never overwrite manuscript")
    commands.add_parser("prepare", help="Fetch, stage exact files and produce a push preview")
    push = commands.add_parser("push", help="Only after a fresh explicit PI instruction for this plan")
    push.add_argument("--plan", required=True)
    push.add_argument("--pi-approval", required=True, help="Actual PI instruction; never invent approval")
    push.add_argument("--approval-ref", required=True, help="Reference locating that PI instruction")
    args = parser.parse_args(argv)
    try:
        sync = Sync(args.root)
        if args.command == "template":
            layout = load_layout(sync.root)
            files = {layout.path(layout.main): layout.main, layout.path("latexmkrc"): "latexmkrc"}
            prefix = layout.directory + "/"
            files[layout.bibliography] = (layout.bibliography[len(prefix):]
                if layout.bibliography.startswith(prefix) else Path(layout.bibliography).name)
            result = {"url": "https://git@git.overleaf.com/REPLACE_WITH_PROJECT_ID", "branch": None,
                      "main": layout.main, "files": files, "delete": []}
        elif args.command == "status":
            config = configuration(sync.root)
            result = {"status": "configured", "config": config, "push_requires": "fresh explicit PI approval"}
        else:
            with sync.locked():
                result = (sync.push(args.plan, args.pi_approval, args.approval_ref)
                          if args.command == "push" else getattr(sync, args.command)())
        print(json.dumps(result, indent=2))
        return 0
    except (SyncError, OSError, ValueError, KeyError) as exc:
        print("Overleaf sync refused: " + str(exc), file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
