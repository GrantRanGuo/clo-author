#!/usr/bin/env python3
"""Copy PI-authorized exploration results into the manuscript with a hash ledger.

add SOURCE --reason TEXT [--as tables/NAME|figures/NAME] [--script PATH] [--force]
correct TARGET --source SOURCE --script PATH --reason TEXT
revoke TARGET [--reason TEXT] | verify [--strict] | list

Authorization comes from the PI's instruction and the active host, not CLI flags.
Exit codes: 0 success; 1 refused, I/O error, or verification failure; 2 CLI error.
"""
from __future__ import annotations

import argparse
from contextlib import contextmanager
import datetime as dt
import fcntl
import hashlib
import os
from pathlib import Path
import re
import stat
import subprocess
import sys
import uuid

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from framework.project_layout import load_layout, LayoutError

LEGACY_COLUMNS = ["date", "status", "target", "source", "script", "commit", "sha256", "reason"]
COLUMNS = [*LEGACY_COLUMNS, "script_sha256"]
HEADER = """# Promotions Ledger

Promotion records the PI's decision to copy an exploration result into the manuscript.
An active row's SHA-256 must match its target. Later rows supersede earlier rows.
See `framework/rules/explorations.md`.

| date | status | target | source | script | commit | sha256 | reason | script_sha256 |
|---|---|---|---|---|---|---|---|---|
"""


class Refused(ValueError):
    """A protected operation failed validation before writing its final output."""


def relative_path(value: str) -> Path:
    if not value or esc(value) != value or "\x00" in value:
        raise Refused("path is empty or contains unsupported ledger characters")
    p = Path(value)
    if p.is_absolute() or any(part in ("", ".", "..") for part in value.split("/")):
        raise Refused("path must be relative without traversal or empty components")
    return p


def check_target(value: str, layout=None) -> str:
    # Explicit compatibility prefix; never use lstrip('./') to sanitize traversal.
    relative_path(value)
    return (layout or load_layout(ROOT)).result_target(value)


def default_target(src: Path, layout=None) -> str:
    layout = layout or load_layout(ROOT)
    if src.suffix.lower() == ".tex":
        return layout.tables + "/" + src.name
    if src.suffix.lower() in (".pdf", ".png", ".jpg", ".jpeg", ".svg"):
        return layout.figures + "/" + src.name
    raise Refused("cannot infer target; use --as tables/... or figures/...")


def root_path(root: Path) -> Path:
    root = Path(root).resolve(strict=True)
    if not root.is_dir():
        raise Refused("project root must be a directory")
    return root


def project_path(root: Path, value: str, prefix: str = "") -> Path:
    p = Path(value)
    if p.is_absolute():
        try:
            value = p.relative_to(root).as_posix()
        except ValueError:
            raise Refused("path must remain inside the project")
    p = relative_path(value)
    if prefix and (len(p.parts) < 2 or p.parts[0] != prefix):
        raise Refused("source must be under " + prefix + "/")
    return root / p


def validate_path(path: Path, *, regular: bool = False, missing: bool = True) -> None:
    """Check every existing component without resolving symlinks, including parents."""
    path = Path(path)
    if not path.is_absolute() or ".." in path.parts:
        raise Refused("expected an absolute path without traversal")
    current = Path(path.anchor)
    for i, part in enumerate(path.parts[1:]):
        current /= part
        try:
            st = current.lstat()
        except FileNotFoundError:
            if not missing:
                raise Refused("file not found: " + str(path))
            return
        if stat.S_ISLNK(st.st_mode):
            raise Refused("symlink paths are not permitted: " + str(current))
        final = i == len(path.parts) - 2
        if not final and not stat.S_ISDIR(st.st_mode):
            raise Refused("parent is not a directory: " + str(current))
        if final and regular and not stat.S_ISREG(st.st_mode):
            raise Refused("expected a regular file: " + str(path))


@contextmanager
def directory_fd(path: Path, *, create: bool = False):
    """Open each directory with O_NOFOLLOW so a swapped symlink cannot redirect I/O."""
    path = Path(path)
    if not path.is_absolute() or ".." in path.parts:
        raise Refused("expected absolute directory without traversal")
    fd = os.open(path.anchor, os.O_RDONLY | os.O_DIRECTORY)
    try:
        for part in path.parts[1:]:
            if create:
                try:
                    os.mkdir(part, 0o755, dir_fd=fd)
                except FileExistsError:
                    pass
            next_fd = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=fd)
            os.close(fd)
            fd = next_fd
        yield fd
    finally:
        os.close(fd)


@contextmanager
def open_regular(path: Path):
    with directory_fd(path.parent) as parent:
        fd = os.open(path.name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=parent)
        try:
            if not stat.S_ISREG(os.fstat(fd).st_mode):
                raise Refused("expected regular file: " + str(path))
            with os.fdopen(fd, "rb", closefd=False) as stream:
                yield stream
        finally:
            os.close(fd)


def read_bytes(path: Path, default=None):
    try:
        with open_regular(path) as stream:
            return stream.read()
    except FileNotFoundError:
        if default is not None:
            return default
        raise


def sha256(path: Path) -> str:
    with open_regular(path) as stream:
        h = hashlib.sha256()
        for chunk in iter(lambda: stream.read(1 << 20), b""):
            h.update(chunk)
        return h.hexdigest()


@contextmanager
def operation_lock(path: Path, *, write=True):
    validate_path(path, regular=True)
    with directory_fd(path.parent) as parent:
        flags = os.O_NOFOLLOW | os.O_NONBLOCK | (os.O_RDWR if write else os.O_RDONLY)
        try:
            if write:
                try:
                    # Exclusive creation avoids the macOS openat(O_CREAT |
                    # O_NOFOLLOW) race where concurrent creators can see ENOENT.
                    fd = os.open(path.name, flags | os.O_CREAT | os.O_EXCL, 0o600, dir_fd=parent)
                except FileExistsError:
                    fd = os.open(path.name, flags, dir_fd=parent)
            else:
                fd = os.open(path.name, flags, dir_fd=parent)
        except FileNotFoundError:
            if write:
                raise
            yield
            return
        try:
            st = os.fstat(fd)
            if not stat.S_ISREG(st.st_mode) or st.st_nlink != 1:
                raise Refused("lock must be a regular file with one link")
            fcntl.flock(fd, fcntl.LOCK_EX if write else fcntl.LOCK_SH)
            yield
        finally:
            os.close(fd)


def git_commit(root: Path) -> str:
    try:
        sha = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=root,
                             capture_output=True, text=True, check=True).stdout.strip()
        dirty = subprocess.run(["git", "status", "--porcelain"], cwd=root,
                               capture_output=True, text=True, check=True).stdout.strip()
        return sha + ("+dirty" if dirty else "")
    except (OSError, subprocess.SubprocessError):
        return "no-commit"


def esc(value) -> str:
    return " ".join(str(value).splitlines()).replace("\\", "&#92;").replace("|", "&#124;").strip()


def append_record(original: bytes, columns: list[str], values: list[str]) -> bytes:
    """Start a fresh Markdown table when the last block has a different schema."""
    header = "| " + " | ".join(columns) + " |"
    lines = original.decode("utf-8").splitlines()
    start = len(lines)
    while start and lines[start - 1].startswith("|"):
        start -= 1
    extra = "" if not original or original.endswith(b"\n") else "\n"
    if start == len(lines) or lines[start] != header:
        extra += "\n" + header + "\n|" + "---|" * len(columns) + "\n"
    extra += "| " + " | ".join(esc(value) for value in values) + " |\n"
    return original + extra.encode("utf-8")


def append_text(original: bytes, row: dict) -> bytes:
    return append_record(original, COLUMNS, [row.get(c, "") for c in COLUMNS])


def load_rows(root: Path, content: bytes, layout=None) -> list[dict]:
    layout = layout or load_layout(root)
    rows = []
    for line in content.decode("utf-8").splitlines():
        if not line.startswith("|"):
            continue
        cells = [c.strip().replace("\\|", "|") for c in re.split(r"(?<!\\)\|", line)[1:-1]]
        if cells in (COLUMNS, LEGACY_COLUMNS) or (cells and all(re.fullmatch(r":?-+:?", c) for c in cells)):
            continue
        if not line.rstrip().endswith("|") or len(cells) not in (len(COLUMNS), len(LEGACY_COLUMNS)):
            raise Refused("malformed promotion ledger row")
        row = dict(zip(COLUMNS, cells))
        row.setdefault("script_sha256", "")
        row["target"] = check_target(row["target"], layout)
        validate_path(root / layout.directory / row["target"], regular=True)
        if row["status"] not in ("active", "revoked"):
            raise Refused("unknown promotion ledger status")
        if row["source"]:
            validate_path(project_path(root, row["source"], "explorations"), regular=True)
        elif row["status"] == "active":
            raise Refused("active promotion is missing its source")
        if row["script"]:
            validate_path(project_path(root, row["script"]), regular=True)
        if row["script_sha256"] and (not row["script"] or not re.fullmatch(r"[0-9a-f]{64}", row["script_sha256"])):
            raise Refused("invalid script SHA-256 in promotion ledger")
        if (row["sha256"] or row["status"] == "active") and not re.fullmatch(r"[0-9a-f]{64}", row["sha256"]):
            raise Refused("invalid SHA-256 in promotion ledger")
        rows.append(row)
    return rows


def active_by_target(rows: list[dict]) -> dict[str, dict]:
    out = {}
    for row in rows:
        if row["status"] == "active":
            out[row["target"]] = row
        else:
            out.pop(row["target"], None)
    return out


def stage_bytes(parent: int, content: bytes, label: str, *, mode=0o644) -> str:
    name = "." + label + "-" + uuid.uuid4().hex
    fd = os.open(name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600, dir_fd=parent)
    try:
        with os.fdopen(fd, "wb", closefd=False) as stream:
            stream.write(content)
            stream.flush()
            os.fchmod(fd, mode & 0o777)
            os.fsync(fd)
    except BaseException:
        os.unlink(name, dir_fd=parent)
        raise
    finally:
        os.close(fd)
    return name


def stage_source(parent: int, source: Path) -> tuple[str, str]:
    name = ".clo-artifact-" + uuid.uuid4().hex
    fd = os.open(name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600, dir_fd=parent)
    h = hashlib.sha256()
    try:
        with open_regular(source) as incoming, os.fdopen(fd, "wb", closefd=False) as out:
            before = os.fstat(incoming.fileno())
            for chunk in iter(lambda: incoming.read(1 << 20), b""):
                out.write(chunk)
                h.update(chunk)
            after = os.fstat(incoming.fileno())
            if (before.st_size, before.st_mtime_ns, before.st_ctime_ns) != (after.st_size, after.st_mtime_ns, after.st_ctime_ns):
                raise Refused("source changed while copying; retry after its writer finishes")
            out.flush()
            # Do not broaden access to a confidential input while copying it.
            os.fchmod(fd, stat.S_IMODE(before.st_mode) & 0o777)
            os.fsync(fd)
    except BaseException:
        os.unlink(name, dir_fd=parent)
        raise
    finally:
        os.close(fd)
    return name, h.hexdigest()


def regular_stat(parent: int, name: str):
    try:
        result = os.stat(name, dir_fd=parent, follow_symlinks=False)
    except FileNotFoundError:
        return None
    if not stat.S_ISREG(result.st_mode):
        raise Refused("destination must be a regular file: " + name)
    return result


def commit_pair(dst: Path, ledger: Path, ledger_content: bytes, *, staged=None, parent=None,
                force=False, revoke=False, validate_install=None):
    """Commit one target plus ledger; restore only that target on ledger failure.

    Both staged files are fsynced before mutation. A lock serializes this CLI's
    writers. There is no two-file crash-atomic rename primitive: verify after a
    process/OS crash. Ordinary failures roll back the target using a same-dir link.
    """
    with directory_fd(ledger.parent) as ledger_parent:
        ledger_stat = regular_stat(ledger_parent, ledger.name)
        ledger_temp = stage_bytes(ledger_parent, ledger_content, "clo-ledger",
                                  mode=stat.S_IMODE(ledger_stat.st_mode) if ledger_stat else 0o644)
        backup = None
        keep_backup = False
        changed = False
        installed_identity = None
        try:
            existing = regular_stat(parent, dst.name)
            if existing:
                if not (force or revoke):
                    raise Refused("destination already exists; raw inputs cannot be replaced")
                backup_name = ".clo-backup-" + uuid.uuid4().hex
                os.link(dst.name, backup_name, src_dir_fd=parent, dst_dir_fd=parent, follow_symlinks=False)
                backup = backup_name
            if revoke:
                if existing:
                    os.unlink(dst.name, dir_fd=parent)
                    changed = True
            elif existing:
                staged_stat = regular_stat(parent, staged)
                installed_identity = (staged_stat.st_dev, staged_stat.st_ino)
                os.replace(staged, dst.name, src_dir_fd=parent, dst_dir_fd=parent)
                changed = True
            else:
                # Atomic exclusive creation, including against a racing external writer.
                staged_stat = regular_stat(parent, staged)
                installed_identity = (staged_stat.st_dev, staged_stat.st_ino)
                os.link(staged, dst.name, src_dir_fd=parent, dst_dir_fd=parent, follow_symlinks=False)
                changed = True
            try:
                if validate_install is not None:
                    validate_install()
                os.replace(ledger_temp, ledger.name, src_dir_fd=ledger_parent, dst_dir_fd=ledger_parent)
                ledger_temp = None
            except BaseException as failure:
                if changed:
                    try:
                        present = regular_stat(parent, dst.name)
                        identity = (present.st_dev, present.st_ino) if present else None
                        expected = None if revoke else installed_identity
                        if identity != expected:
                            raise Refused("target changed outside this operation during rollback")
                        if backup:
                            os.replace(backup, dst.name, src_dir_fd=parent, dst_dir_fd=parent)
                            backup = None
                        else:
                            os.unlink(dst.name, dir_fd=parent)
                    except BaseException as rollback_failure:
                        # Never delete another writer's replacement or discard the
                        # only original if storage prevents rollback itself.
                        keep_backup = True
                        recovery = str(dst.parent / backup) if backup else "no original target existed"
                        raise Refused("ledger update failed; rollback needs inspection: " +
                                      str(rollback_failure) + "; recovery: " + recovery) from failure
                raise
        finally:
            if backup and not keep_backup:
                os.unlink(backup, dir_fd=parent)
            if ledger_temp:
                os.unlink(ledger_temp, dir_fd=ledger_parent)


def replace_ledger(ledger: Path, prior: bytes, updated: bytes, evidence) -> None:
    """Publish an append-only correction without touching the promoted artifact."""
    with directory_fd(ledger.parent) as parent:
        info = regular_stat(parent, ledger.name)
        if not info:
            raise Refused("cannot correct an absent ledger")
        staged = stage_bytes(parent, updated, "clo-ledger", mode=stat.S_IMODE(info.st_mode))
        try:
            for path, expected in evidence:
                if sha256(path) != expected:
                    raise Refused("file changed during correction: " + str(path))
            if read_bytes(ledger) != prior:
                raise Refused("ledger changed during correction")
            os.replace(staged, ledger.name, src_dir_fd=parent, dst_dir_fd=parent)
        finally:
            try:
                os.unlink(staged, dir_fd=parent)
            except FileNotFoundError:
                pass


def producer_path(root: Path, value: str) -> Path:
    path = project_path(root, value)
    rel = path.relative_to(root)
    if len(rel.parts) < 2 or rel.parts[0] not in {"scripts", "explorations"}:
        raise Refused("producer must be under scripts/ or explorations/")
    validate_path(path, regular=True, missing=False)
    return path


def remind_stata_replication(script: Path | None) -> None:
    """Advise after a committed copy without changing the receipt or ledger."""
    if sys.stderr is None or (script is not None and script.suffix.lower() not in {".do", ".ado"}):
        return
    lead = "If Stata produced this result, keep" if script is None else "Keep"
    message = (f"{lead} the original Stata code and run evidence. Clean up a separate replication copy "
               "and request B1 (tools stata-reproduce) to check that results are unchanged. "
               "Promotion did not run B1.\n")
    try:
        if sys.stderr is sys.__stderr__:
            # Avoid a second buffered write to a closed pipe at interpreter shutdown.
            os.write(sys.stderr.fileno(), message.encode("ascii"))
        else:
            sys.stderr.write(message)
    except (OSError, ValueError):
        # A closed diagnostic stream cannot undo a committed promotion.
        pass


def check_target_aliases(directory: Path, active: dict, requested=None) -> None:
    """Case and normalization aliases must not create two active names for one result."""
    identities = {}
    for name in set(active).union({requested} if requested else set()):
        try:
            info = (directory / name).lstat()
        except FileNotFoundError:
            continue
        previous = identities.setdefault((info.st_dev, info.st_ino), name)
        if previous != name:
            raise Refused(f"ambiguous promotion targets {name} and {previous} refer to the same file")


def parse_args(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("add", allow_abbrev=False)
    p.add_argument("source")
    p.add_argument("--reason", required=True)
    p.add_argument("--as", dest="as_")
    p.add_argument("--script")
    p.add_argument("--force", action="store_true")
    p = sub.add_parser("correct", allow_abbrev=False, help="append corrected provenance for an unchanged active target")
    p.add_argument("target")
    p.add_argument("--source", required=True)
    p.add_argument("--script", required=True)
    p.add_argument("--reason", required=True)
    p = sub.add_parser("revoke", allow_abbrev=False)
    p.add_argument("target")
    p.add_argument("--reason")
    p = sub.add_parser("verify", allow_abbrev=False)
    p.add_argument("--strict", action="store_true")
    sub.add_parser("list", allow_abbrev=False)
    args = ap.parse_args(argv)
    if args.cmd in ("add", "correct") and not args.reason.strip():
        ap.error("--reason must be nonempty")
    if args.cmd in ("add", "correct") and args.script is not None and not args.script.strip():
        ap.error("--script must be nonempty")
    return args


def describe_operation(argv, root=ROOT):
    """Pure validation and path description; argv excludes interpreter/script.

    Writes lists final destinations and the lock. Temporary/rollback files stay
    within those destination parents. This describes scope, never PI authorization.
    """
    root = root_path(root)
    a = parse_args(argv)
    layout = load_layout(root)
    ledger = root / layout.path("PROMOTIONS.md")
    lock = root / layout.path(".promote.lock")
    validate_path(ledger, regular=True)
    validate_path(lock, regular=True)
    reads, writes = [str(ledger)], []
    if a.cmd in ("add", "correct"):
        src = project_path(root, a.source, "explorations")
        validate_path(src, regular=True, missing=False)
        target = a.target if a.cmd == "correct" else a.as_
        target = check_target(target if target is not None else default_target(src, layout), layout)
        reads.append(str(src))
        if a.script:
            producer = producer_path(root, a.script)
            if producer.samefile(src):
                raise Refused("the result cannot be its own producer")
            reads.append(str(producer))
    elif a.cmd == "revoke":
        target = check_target(a.target, layout)
    else:
        target = None
    if target:
        dst = root / layout.directory / target
        validate_path(dst, regular=True, missing=a.cmd != "correct")
        if a.cmd in ("add", "correct") and a.script and dst.exists() and producer.samefile(dst):
            raise Refused("a manuscript result cannot be its own producer")
        writes = [str(ledger), str(lock)]
        if a.cmd == "correct":
            reads.append(str(dst))
        else:
            writes.insert(0, str(dst))
    return {"command": a.cmd, "target": target, "reads": reads, "writes": writes,
            "layout_sha256": layout.fingerprint}


def run(a, root: Path, description):
    layout = load_layout(root)
    if description.get("layout_sha256") != layout.fingerprint:
        raise Refused("Manuscript layout changed after operation validation")
    ledger = root / layout.path("PROMOTIONS.md")
    prefix = layout.directory + "/"
    with operation_lock(root / layout.path(".promote.lock"), write=bool(description["writes"])):
        content = read_bytes(ledger, HEADER.encode("utf-8"))
        rows = load_rows(root, content, layout)  # Validate every row before opening referenced files.
        active = active_by_target(rows)
        if a.cmd == "verify":
            check_target_aliases(root / layout.directory, active)
        if a.cmd in ("add", "correct", "revoke"):
            target = description["target"]
            dst = root / layout.directory / target
            check_target_aliases(root / layout.directory, active, target)
            current = active.get(target)
            row = {"date": dt.date.today().isoformat(), "target": target, "commit": git_commit(root)}
            if a.cmd in ("add", "correct"):
                src = Path(description["reads"][1])
                digest = sha256(src)
                script = producer_path(root, a.script) if a.script else None
                if script and (script.samefile(src) or (dst.exists() and script.samefile(dst))):
                    raise Refused("the result cannot be its own producer")
                row.update(status="active", source=src.relative_to(root).as_posix(), sha256=digest,
                           script=script.relative_to(root).as_posix() if script else "",
                           script_sha256=sha256(script) if script else "", reason=a.reason)
                same_attribution = current and all(row[k] == current[k] for k in ("source", "script", "script_sha256"))
                if a.cmd == "correct":
                    if not current or current["sha256"] != digest or sha256(dst) != digest:
                        raise Refused("correction requires an active target and source matching its recorded hash")
                    if same_attribution:
                        print("provenance already recorded: " + prefix + target)
                        return 0
                    row["reason"] = "Provenance correction: " + a.reason
                    replace_ledger(ledger, content, append_text(content, row),
                                   [(dst, digest), (src, digest), (script, row["script_sha256"])])
                    print("recorded corrected provenance for " + prefix + target)
                    return 0
                if dst.exists():
                    if current and current["sha256"] == digest and sha256(dst) == digest:
                        if not same_attribution:
                            raise Refused("identical output with different provenance; use a PI-authorized correct operation")
                        print("already promoted and identical: " + prefix + target)
                        return 0
                    if not a.force:
                        raise Refused("destination exists; --force replaces only this validated target")
                def validate_install():
                    # Missing targets can alias only once a real file exists. Check inside
                    # the rollback window, using this volume's actual name resolution.
                    check_target_aliases(root / layout.directory, active, target)
                    if sha256(src) != digest or (script and sha256(script) != row["script_sha256"]):
                        raise Refused("source or producing script changed during promotion")

                with directory_fd(dst.parent, create=True) as parent:
                    staged, copied = stage_source(parent, src)
                    try:
                        if copied != digest:
                            raise Refused("source changed while staging the promotion")
                        commit_pair(dst, ledger, append_text(content, row), staged=staged, parent=parent,
                                    force=a.force, validate_install=validate_install)
                    finally:
                        try:
                            os.unlink(staged, dir_fd=parent)
                        except FileNotFoundError:
                            pass
                print("promoted " + row["source"] + " -> " + prefix + target + "\nsha256 " + row["sha256"])
                remind_stata_replication(script)
            else:
                if not current and not dst.exists():
                    raise Refused("target is neither present nor in the ledger")
                row.update(status="revoked", source=current["source"] if current else "",
                           script=current["script"] if current else "", sha256=current["sha256"] if current else "",
                           reason=a.reason or "revoked")
                with directory_fd(dst.parent, create=True) as parent:
                    commit_pair(dst, ledger, append_text(content, row), parent=parent, revoke=True)
                print("revoked " + prefix + target)
            return 0
        if a.cmd == "list":
            for target, row in sorted(active.items()):
                print(row["date"] + "  " + target + " <- " + row["source"] + " [" + row["sha256"][:10] + "]")
            if not active:
                print("no active promotions")
            return 0
        problems, warnings = [], []
        for target, row in sorted(active.items()):
            dst = root / layout.directory / target
            if not dst.exists():
                problems.append("MISSING " + prefix + target)
            elif sha256(dst) != row["sha256"]:
                problems.append("MODIFIED " + prefix + target)
            src = project_path(root, row["source"], "explorations")
            if not src.exists():
                warnings.append("NO-SOURCE " + row["source"])
            elif sha256(src) != row["sha256"]:
                warnings.append("STALE " + prefix + target)
            if not row["script"]:
                warnings.append("NO-SCRIPT " + prefix + target)
                continue
            script = project_path(root, row["script"])
            location = script.relative_to(root).parts[0]
            if location not in {"scripts", "explorations"}:
                warnings.append("SCRIPT-SCOPE " + row["script"])
                continue
            if location != "scripts":
                warnings.append("EXPLORATORY-SCRIPT " + row["script"])
            if not script.exists():
                warnings.append("MISSING-SCRIPT " + row["script"])
            elif (dst.exists() and script.samefile(dst)) or (src.exists() and script.samefile(src)):
                problems.append("SELF-PRODUCER " + row["script"])
            elif not row["script_sha256"]:
                warnings.append("NO-SCRIPT-HASH " + row["script"])
            elif sha256(script) != row["script_sha256"]:
                warnings.append("CHANGED-SCRIPT " + row["script"])
        for kind in (layout.tables, layout.figures):
            base = root / layout.directory / kind
            validate_path(base)
            if base.exists():
                # Never follow linked directories or open unvalidated discovered paths.
                for parent, dirs, names in os.walk(base, followlinks=False):
                    for name in dirs + names:
                        item = Path(parent) / name
                        validate_path(item)
                        if item.is_file() and item.name not in (".gitkeep", ".DS_Store"):
                            if item.relative_to(root / layout.directory).as_posix() not in active:
                                problems.append("UNLEDGERED " + item.relative_to(root).as_posix())
        for message in problems:
            print("FAIL " + message)
        for message in warnings:
            print("WARN " + message)
        print("promotions: {} active, {} failures, {} warnings".format(len(active), len(problems), len(warnings)))
        if active:
            print("File checks only. Verify the producing run and its inputs separately.")
        return int(bool(problems or (a.strict and warnings)))


def main(argv=None, *, root=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    a = parse_args(argv)
    try:
        actual_root = root_path(ROOT if root is None else root)
        description = describe_operation(argv, actual_root)
        return run(a, actual_root, description)
    except (Refused, LayoutError, OSError, UnicodeError) as error:
        print("refused: " + str(error), file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
