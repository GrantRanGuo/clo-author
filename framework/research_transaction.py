"""Create-only research operations for the installer's version 3 transaction."""

from contextlib import contextmanager, ExitStack
import errno
import os
from pathlib import Path
import sys
import tempfile

import framework_package as pkg
from . import research_scaffold as research
from .project_layout import Layout


def mirror_path(project):
    """Find a configured in-project mirror lexically. Never resolve its target."""
    name = ".claude/state/data-mirror.json"
    if not pkg.safe(project, name).exists():
        return None
    value = pkg.strict_json(pkg.read_file(project, name, single_link=True)["data"]).get("root")
    if not isinstance(value, str) or not Path(value).is_absolute() or "\0" in value:
        raise pkg.PackageError("Cannot determine the configured mirror exclusion")
    path = os.path.normpath(value)
    if sys.platform == "darwin" and (path in ("/tmp", "/var") or path.startswith(("/tmp/", "/var/"))):
        path = "/private" + path
    mirror = Path(research.key(path))
    root = Path(research.key(str(project)))
    if mirror == root or mirror in root.parents:
        raise pkg.PackageError("Project is inside the configured data mirror")
    if root not in mirror.parents:
        return None
    relative = mirror.relative_to(root)
    # These trees are inventoried or written independently by the framework.
    # Refuse overlap before even checking installation ancestry.
    if (relative.parts[0] in {"framework", "templates", ".clo-author", ".claude", ".codex", ".agents"}
            or str(relative) in {"scripts", "project-layout.json", "project.md", "agents.md", "claude.md",
                                 ".clo-author.json", ".gitignore", ".github", ".github/workflows"}
            or pkg.permitted(str(relative), generated=True, internal=True)):
        raise pkg.PackageError("Configured data mirror overlaps installation paths: " + str(relative))
    return relative.as_posix()


def record(project, plan):
    """Immutable scope. A missing shared scripts/ parent needs one receipt too."""
    report = plan["research_scaffold"]
    proposed = report["proposed"]
    changes = {c["path"]: c for c in plan["changes"]}
    layout = "project-layout.json"
    before = plan["observed"].get(layout)
    after = changes[layout]["after"] if layout in changes else before
    writers = {}
    if "data/SOURCES.md" in proposed["files"]:
        for name, digest in report["writer"]["sha256"].items():
            previous = changes[name]["before"] if name in changes else {"sha256": digest}
            writers[name] = [previous and previous["sha256"], digest]
    return dict(report["bindings"], root=research.identity(project.lstat()), groups=report["groups"],
                layout_versions=[before, after], writer_versions=writers,
                directories=report.get("provided_by_framework", []) + proposed["directories"],
                files={name: {"sha256": item["sha256"], "mode": item["mode"]}
                       for name, item in proposed["files"].items()})


def ordered(scope):
    return scope["directories"] + sorted(scope["files"])


def check_writers(project, scope, *, installed=False):
    """Check ledger writers before publication and again after the framework step."""
    for name, versions in scope["writer_versions"].items():
        actual = None
        if pkg.safe(project, name).exists():
            actual = pkg.digest(pkg.read_file(project, name)["data"])
        if actual != (versions[1] if installed else versions[0]):
            raise pkg.PackageError("Writer changed during installation: " + name)


def check_layout(project, scope):
    # A later remapping may turn a former placeholder location into a result tree.
    name = "project-layout.json"
    current = None
    if pkg.safe(project, name).exists():
        item = pkg.read_file(project, name, single_link=True)
        current = {"sha256": pkg.digest(item["data"]), "mode": item["mode"]}
    if current not in scope["layout_versions"]:
        raise pkg.PackageError("Layout changed. Review project-layout.json before recovery.")


@contextmanager
def location(project, state, name, *, creating=False):
    """Re-open each ancestor, verify its identity and operate relative to its descriptor."""
    scope = state["research"]
    with ExitStack() as stack:
        probe = research.Locations(project, stack, scope["mirror"])
        kind = "file" if name in scope["files"] else "directory"
        try:
            if mirror_path(project) != scope["mirror"]:
                raise pkg.PackageError("Data mirror changed. Review the exclusion before proceeding.")
            if "manuscript" in scope["groups"]:
                check_layout(project, scope)
            exists = probe.exists(name, kind)
            if exists == creating:
                raise pkg.PackageError(("Target appeared: " if creating else "Missing addition: ") + name)
            parent, _, leaf = name.rpartition("/")
            fd = probe.directory(parent)[0]
            for path, (descriptor, _) in probe.parents.items():
                expected = (state["created"].get(path, scope["existing"].get(path))
                            if path else scope["root"])
                if research.identity(os.fstat(descriptor)) != expected:
                    raise pkg.PackageError("Research parent changed: " + (path or str(project)))
        except (OSError, research.Held) as error:
            raise pkg.PackageError("Unsafe research path " + name + ": " + str(error)) from error
        yield fd, leaf, probe.identities.get(name)


def publish(backup, fd, leaf, content):
    """Publish complete bytes exclusively. Unsupported or cross-device links must fail."""
    with tempfile.NamedTemporaryFile(dir=backup, prefix=".starter-") as temp:
        temp.write(content)
        temp.flush()
        os.fchmod(temp.fileno(), 0o600)
        os.fsync(temp.fileno())
        info = os.fstat(temp.fileno())
        os.link(temp.name, leaf, dst_dir_fd=fd, follow_symlinks=False)
    return info


def create(project, backup, state, contents, save):
    scope = state["research"]
    for name in ordered(scope):
        with location(project, state, name, creating=True) as (fd, leaf, _):
            if name == "data/SOURCES.md":
                check_writers(project, scope)
            state["pending"] = name
            save(backup, state)
            try:
                if name in scope["files"]:
                    created = publish(backup, fd, leaf, contents[name])
                else:
                    os.mkdir(leaf, mode=0o700, dir_fd=fd)
                    created = None
            except FileExistsError as error:
                # The exclusive operation lost. Even an identical competing file is foreign.
                state["pending"] = None
                raise pkg.PackageError("Concurrent creation preserved: " + name) from error
            info = os.stat(leaf, dir_fd=fd, follow_symlinks=False)
            if created is not None and not os.path.samestat(created, info):
                raise pkg.PackageError("New file changed during publication: " + name)
            receipt = research.identity(info)
            if name in scope["files"]:
                receipt["sha256"] = pkg.digest(contents[name])
            state["created"][name] = receipt
            state["pending"] = None
            save(backup, state)
        check_entry(project, state, name)


def check_entry(project, state, name, *, remove=False):
    """Check identity before reading any bytes. Only starter files may be opened."""
    scope = state["research"]
    with location(project, state, name) as (fd, leaf, actual):
        receipt = state["created"][name]
        expected = scope["files"].get(name)
        observed = dict(actual, sha256=expected["sha256"]) if expected is not None else actual
        mode = expected["mode"] if expected else scope["directory_mode"]
        if receipt != observed or actual["mode"] != mode:
            raise pkg.PackageError("Research addition changed. Manual recovery needed: " + name)
        if expected is not None:
            flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK
            with os.fdopen(os.open(leaf, flags, dir_fd=fd), "rb") as stream:
                info = os.fstat(stream.fileno())
                if (info.st_nlink != 1 or research.identity(info) != actual
                        or pkg.digest(stream.read()) != expected["sha256"]):
                    raise pkg.PackageError("Research file changed: " + name)
        if remove:
            if research.identity(os.stat(leaf, dir_fd=fd, follow_symlinks=False)) != actual:
                raise pkg.PackageError("Research addition changed during rollback: " + name)
            if expected is not None:
                os.unlink(leaf, dir_fd=fd)
            else:
                try:
                    os.rmdir(leaf, dir_fd=fd)
                except OSError as error:
                    # Never enumerate or remove later children, even in a protected tree.
                    if error.errno not in (errno.ENOTEMPTY, errno.EEXIST):
                        raise
                    state.setdefault("retained_directories", []).append(name)


def preflight(project, state):
    """Verify the complete receipt prefix before reverting either part of the install."""
    scope = state["research"]
    names = ordered(scope)
    receipts = state.get("created")
    started = state.get("framework_started")
    if (not isinstance(receipts, dict) or not isinstance(started, bool) or "pending" not in state
            or state.get("status") not in ("prepared", "applied", "recovery-required", "rolling-back")
            or state.get("operation") not in ("adopt", "scaffold-only")
            or bool(state["changes"]) != (state["operation"] == "adopt")
            or (state["status"] == "applied" and started != bool(state["changes"]))
            or (started and (not state["changes"] or state["pending"] is not None))):
        raise pkg.PackageError("Inconsistent research recovery journal")
    if state["project"] != str(project) or research.identity(project.lstat()) != scope["root"]:
        raise pkg.PackageError("Research transaction belongs to a different destination")
    layout = Layout(project, scope["layout"], validate_locations=False)
    directories, files = set(), set()
    for group in scope["groups"]:
        dirs, placeholders, document = research.group_paths(group, layout)
        directories.update(dirs)
        files.update(p + "/.gitkeep" for p in placeholders if p in scope["directories"])
        if document:
            files.add(document)
    if (len(set(names)) != len(names) or not set(scope["directories"]) <= directories
            or not set(scope["files"]) <= files or set(receipts) != set(names[:len(receipts)])
            or ((state["status"] == "applied" or (started and state["status"] == "prepared"))
                and len(receipts) != len(names))):
        raise pkg.PackageError("Invalid research transaction scope or creation receipts")
    if state.get("pending") is not None:
        name = state["pending"]
        if names[len(receipts):len(receipts) + 1] != [name]:
            raise pkg.PackageError("Invalid pending research operation")
        try:
            with location(project, state, name, creating=True):
                pass
        except pkg.PackageError as error:
            raise pkg.PackageError("Uncertain ownership. Inspect before recovery: " + name) from error
    for name in names[:len(receipts)]:
        check_entry(project, state, name)


def remove_created(project, backup, state, save):
    state.update(status="rolling-back", pending=None)
    save(backup, state)
    for name in reversed(ordered(state["research"])[:len(state["created"])]):
        check_entry(project, state, name, remove=True)
        state.setdefault("reverted", {})[name] = state["created"].pop(name)
        save(backup, state)
