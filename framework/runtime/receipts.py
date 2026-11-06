"""Bounded local evidence for shared hook dispatch. Never store event payloads."""
from contextlib import contextmanager
import fcntl
import hashlib
import json
import os
import re
import stat
import time

from .context import FILE_TOOLS, SHELL_TOOLS, decode_hook_json


HOST_CONFIG = {"claude": (".claude", "settings.json"), "codex": (".codex", "hooks.json")}
EVENTS = {"PreToolUse": "guard", "PostToolUse": "lint", "SessionStart": "lifecycle",
          "PreCompact": "lifecycle", "SessionEnd": "lifecycle"}
TOOLS = FILE_TOOLS | SHELL_TOOLS
REASONS = {
    "guard": {"acted": {"allowed"}, "denied": {"careful", "freeze", "protected_path",
              "protected_pattern", "protected_operation"}, "skipped": {"unhandled_tool"},
              "error": {"invalid_input", "validation_failed", "handler_error"}},
    "lint": {"acted": {"lint_checked", "lint_findings"}, "skipped": {"unhandled_tool", "no_eligible_file"},
             "error": {"validation_failed", "handler_error"}},
    "lifecycle": {"acted": {"session_started", "snapshot_captured", "session_cleared"},
                  "skipped": {"unhandled_event", "missing_session", "no_bound_documents", "no_session_state"},
                  "error": {"state_unavailable", "document_unavailable", "validation_failed", "handler_error"}},
}
MAX_LOG = 128 * 1024                 # current plus one previous segment, per host
MAX_CONFIG = 512 * 1024              # each project settings file
LOCK_SECONDS = 0.05
CURRENT = "current.jsonl"
PREVIOUS = "previous.jsonl"
DIR_FLAGS = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
FILE_FLAGS = os.O_NOFOLLOW | os.O_NONBLOCK


def digest(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


@contextmanager
def directory(root, parts, create=False):
    """Walk fixed directory components using pinned descriptors, rejecting symlinks."""
    handle = os.open(root, DIR_FLAGS)
    try:
        for part in parts:
            if create:
                try:
                    os.mkdir(part, 0o700, dir_fd=handle)
                except FileExistsError:
                    pass
            child = os.open(part, DIR_FLAGS, dir_fd=handle)
            os.close(handle)
            handle = child
        yield handle
    finally:
        os.close(handle)


@contextmanager
def regular(parent, name, flags, mode="rb", private=False):
    # Exclusive creation gives simultaneous first writers one stable lock inode.
    fd = None
    if flags & os.O_CREAT:
        try:
            fd = os.open(name, flags | os.O_EXCL | FILE_FLAGS, 0o600, dir_fd=parent)
        except FileExistsError:
            if flags & os.O_EXCL:
                raise
    if fd is None:
        before = os.stat(name, dir_fd=parent, follow_symlinks=False)
        if not stat.S_ISREG(before.st_mode) or before.st_nlink != 1:
            raise ValueError("Unsafe diagnostic file")
        fd = os.open(name, (flags & ~os.O_CREAT) | FILE_FLAGS, dir_fd=parent)
    try:
        meta = os.fstat(fd)
        if not stat.S_ISREG(meta.st_mode) or meta.st_nlink != 1:
            raise ValueError("Unsafe diagnostic file")
        if private and (meta.st_uid != os.geteuid() or meta.st_mode & 0o077):
            raise ValueError("Diagnostic file must be private to its owner")
        with os.fdopen(fd, mode, closefd=False) as stream:
            yield stream
    finally:
        os.close(fd)


def bounded_read(parent, name, limit, private=False):
    with regular(parent, name, os.O_RDONLY, private=private) as stream:
        data = stream.read(limit + 1)
    if len(data) > limit:
        raise ValueError("Diagnostic file exceeds its size limit")
    return data


def project_configs(root, host):
    """Hash the exact project declaration files observed here, including local-layer presence."""
    folder, main = HOST_CONFIG[host]
    layers = {}
    with directory(root, [folder]) as parent:
        names = (main, "settings.local.json") if host == "claude" else (main,)
        for name in names:
            try:
                layers[name] = bounded_read(parent, name, MAX_CONFIG)
            except FileNotFoundError:
                continue
    if not layers:
        raise FileNotFoundError("Project hook declaration files are absent")
    parts = [name + ":" + hashlib.sha256(raw).hexdigest() for name, raw in layers.items()]
    return digest("\n".join(parts)), layers


@contextmanager
def locked_store(root, host, write=False):
    if host not in HOST_CONFIG:
        raise ValueError("Invalid diagnostic host")
    with directory(root, [".clo-author", "state", host, "diagnostics"], create=write) as parent:
        meta = os.fstat(parent)
        if meta.st_uid != os.geteuid() or meta.st_mode & 0o077:
            raise ValueError("Diagnostic directory must be private to its owner")
        flags = (os.O_RDWR | os.O_CREAT) if write else os.O_RDONLY
        try:
            with regular(parent, "store.lock", flags, private=True) as lock:
                operation = fcntl.LOCK_EX if write else fcntl.LOCK_SH
                deadline = time.monotonic() + LOCK_SECONDS
                while True:
                    try:
                        fcntl.flock(lock, operation | fcntl.LOCK_NB)
                        break
                    except BlockingIOError:
                        if time.monotonic() >= deadline:
                            raise TimeoutError("Diagnostic store is busy")
                        time.sleep(0.005)
                yield parent
        except FileNotFoundError:
            # A missing lock beside existing evidence cannot establish an empty store.
            if not write:
                for name in (CURRENT, PREVIOUS):
                    try:
                        os.stat(name, dir_fd=parent, follow_symlinks=False)
                    except FileNotFoundError:
                        continue
                    raise ValueError("Incomplete diagnostic store")
            raise


def append(root, host, row):
    data = (json.dumps(row, separators=(",", ":"), allow_nan=False) + "\n").encode("ascii")
    with locked_store(root, host, write=True) as parent:
        with regular(parent, CURRENT, os.O_WRONLY | os.O_CREAT | os.O_APPEND, "ab", private=True) as stream:
            size = os.fstat(stream.fileno()).st_size
            if size > MAX_LOG or len(data) > MAX_LOG:
                raise ValueError("Invalid diagnostic segment size")
            if size + len(data) <= MAX_LOG:
                stream.write(data)
                return
        # Keep one earlier segment. All readers/writers share the stable lock across rotation.
        try:
            with regular(parent, PREVIOUS, os.O_RDONLY, private=True):
                pass
        except FileNotFoundError:
            pass
        os.replace(CURRENT, PREVIOUS, src_dir_fd=parent, dst_dir_fd=parent)
        with regular(parent, CURRENT, os.O_WRONLY | os.O_CREAT | os.O_EXCL, "wb", private=True) as stream:
            stream.write(data)


def record(root, host, session, event, handler, result):
    if not isinstance(event, dict):
        event = {}
    name = event.get("hook_event_name")
    tool = event.get("tool_name")
    call = event.get("tool_use_id")
    try:
        config, _ = project_configs(root, host)
    except (OSError, ValueError):
        config = None
    row = {
        "v": 1, "time_ns": time.time_ns(), "project": digest(str(root)), "host": host,
        "session": digest(session) if session else None, "config": config,
        "event": name if isinstance(name, str) and name in EVENTS else "unknown",
        "tool": tool if isinstance(tool, str) and tool in TOOLS else "other",
        "call": digest(call) if isinstance(call, str) and 0 < len(call) <= 256 else None,
        "handler": handler, "outcome": result.outcome, "reason": result.reason,
    }
    if not valid(row):
        raise ValueError("Unsupported hook outcome")
    append(root, host, row)


def valid(row):
    fields = {"v", "time_ns", "project", "host", "session", "config", "event", "tool", "call",
              "handler", "outcome", "reason"}
    if not isinstance(row, dict) or row.keys() != fields:
        return False
    if type(row["v"]) is not int or row["v"] != 1 or type(row["time_ns"]) is not int or row["time_ns"] <= 0:
        return False
    for name in ("project", "session", "config", "call"):
        value = row[name]
        if value is None and name != "project":
            continue
        if not isinstance(value, str) or not re.fullmatch(r"[0-9a-f]{64}", value):
            return False
    if not all(isinstance(row[k], str) for k in ("host", "handler", "event", "tool", "outcome", "reason")):
        return False
    return (row["host"] in HOST_CONFIG and row["event"] in {*EVENTS, "unknown"}
            and row["tool"] in TOOLS | {"other"}
            and row["reason"] in REASONS.get(row["handler"], {}).get(row["outcome"], ()))


def read_store(root, host):
    """Report gaps explicitly; status never creates a directory or acquires a write lock."""
    rows, bad, rotated = [], 0, False
    try:
        with locked_store(root, host) as parent:
            for name in (PREVIOUS, CURRENT):
                try:
                    data = bounded_read(parent, name, MAX_LOG, private=True)
                except FileNotFoundError:
                    continue
                if name == PREVIOUS:
                    rotated = True
                for line in data.splitlines(keepends=True):
                    try:
                        if len(line) > 2048 or not line.endswith(b"\n"):
                            raise ValueError("Incomplete or oversized row")
                        item = decode_hook_json(line)
                        if not valid(item) or item["host"] != host:
                            raise ValueError("Invalid receipt")
                    except (ValueError, RecursionError):
                        bad += 1
                    else:
                        rows.append(item)
    except FileNotFoundError:
        return [], "empty", 0, False
    except (OSError, ValueError):
        return [], "unavailable", bad, rotated
    state = "partial" if bad else "available" if rows else "empty"
    return rows, state, bad, rotated
