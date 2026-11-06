"""Bounded, host/session-scoped local state, shared by independent hook handlers."""
import copy
import fcntl
import hashlib
import json
import math
import os
import stat
import time
import uuid
from contextlib import contextmanager
from pathlib import Path

from .context import Context

DEFAULT_TTL = 24 * 60 * 60
MAX_STATE_BYTES = 65536
LOCK_TIMEOUT = 0.35


class MissingSessionError(ValueError):
    pass


class StateError(ValueError):
    pass


def _identity(ctx: Context) -> None:
    if not ctx.session_id:
        raise MissingSessionError("No actual session ID: session safeguards cannot be activated")
    if not ctx.host or not ctx.host.replace("-", "").replace("_", "").isalnum():
        raise StateError("Invalid state host")


def _directory(ctx: Context, create: bool = False) -> Path:
    _identity(ctx)
    current = ctx.root
    for part in (".clo-author", "state", ctx.host):
        current = current / part
        if create:
            try:
                current.mkdir(mode=0o700)
            except FileExistsError:
                pass
        try:
            mode = current.lstat().st_mode
        except FileNotFoundError:
            if not create:
                return ctx.root / ".clo-author" / "state" / ctx.host
            raise
        if stat.S_ISLNK(mode) or not stat.S_ISDIR(mode):
            raise StateError("Session state directories must be real directories, not symlinks")
    return current


def session_path(ctx: Context, create: bool = False) -> Path:
    """Return only this identity's state path, rejecting existing symlink components."""
    directory = _directory(ctx, create=create)
    digest = hashlib.sha256(ctx.session_id.encode("utf-8")).hexdigest()
    path = directory / (digest + ".json")
    try:
        mode = path.lstat().st_mode
    except FileNotFoundError:
        return path
    if stat.S_ISLNK(mode) or not stat.S_ISREG(mode):
        raise StateError("Session state must be a regular file, not a symlink")
    return path


@contextmanager
def _locked(ctx: Context):
    path = session_path(ctx, create=True)
    lock = path.with_suffix(".lock")
    fd = os.open(str(lock), os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW, 0o600)
    try:
        if not stat.S_ISREG(os.fstat(fd).st_mode):
            raise StateError("Invalid session lock file")
        deadline = time.monotonic() + LOCK_TIMEOUT
        while True:
            try:
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except BlockingIOError:
                if time.monotonic() >= deadline:
                    raise StateError("Session state is busy; retry the requested operation")
                time.sleep(0.01)
        # Recheck paths after obtaining the lock, before accessing state.
        yield session_path(ctx)
    finally:
        os.close(fd)


def _epoch(value, default: float) -> float:
    if isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value):
        return float(value)
    return default


def _expiry(value) -> float:
    result = _epoch(value, float("nan"))
    if not math.isfinite(result):
        raise StateError("Missing or invalid session expiry")
    return result


def _load(path: Path, ctx: Context, now: float) -> dict:
    try:
        fd = os.open(str(path), os.O_RDONLY | os.O_NOFOLLOW)
    except FileNotFoundError:
        return {}
    with os.fdopen(fd, "rb") as source:
        if not stat.S_ISREG(os.fstat(source.fileno()).st_mode):
            raise StateError("Session state must be a regular file")
        raw = source.read(MAX_STATE_BYTES + 1)
    if len(raw) > MAX_STATE_BYTES:
        raise StateError("Session state exceeds its size bound")
    try:
        state = json.loads(raw)
    except (ValueError, UnicodeError):
        raise StateError("Session state is invalid JSON")
    if (not isinstance(state, dict) or state.get("schema") != 1
            or state.get("host") != ctx.host or state.get("session_id") != ctx.session_id
            or state.get("root") != str(ctx.root)):
        raise StateError("Session state identity/schema mismatch")
    expiry = _expiry(state.get("expires_at"))
    if expiry <= now:
        return {}
    # Invalid or out-of-bound expiries cannot silently turn into permanent guards.
    if expiry > now + DEFAULT_TTL:
        raise StateError("Session state expiry exceeds 24 hours")
    guards = state.get("guards", {})
    if not isinstance(guards, dict):
        raise StateError("Invalid session safeguards")
    valid_guards = {}
    for name, value in guards.items():
        if name not in ("freeze", "careful") or not isinstance(value, dict) or not isinstance(value.get("active"), bool):
            raise StateError("Invalid session safeguard record")
        guard_expiry = _expiry(value.get("expires_at"))
        if guard_expiry > now + DEFAULT_TTL:
            raise StateError("Session safeguard expiry exceeds 24 hours")
        if name == "freeze":
            allowed = value.get("allowed_paths")
            if (not isinstance(allowed, list) or any(not isinstance(item, str) or not Path(item).is_absolute() for item in allowed)
                    or (value["active"] and not allowed)):
                raise StateError("Invalid freeze paths")
        if guard_expiry > now:
            valid_guards[name] = value
    state["guards"] = valid_guards
    snapshot = state.get("snapshot")
    if not isinstance(snapshot, dict) or _epoch(snapshot.get("expires_at"), 0) <= now:
        state.pop("snapshot", None)
    return state


def load_state(ctx: Context, now=None) -> dict:
    if not ctx.session_id:
        return {}
    # Atomic replacement lets readers see one complete version without creating locks.
    return _load(session_path(ctx), ctx, time.time() if now is None else now)


def update_state(ctx: Context, mutator, now=None) -> dict:
    """Apply a small in-memory mutation under a bounded lock, preserving other fields."""
    _identity(ctx)
    now = time.time() if now is None else now
    with _locked(ctx) as path:
        state = _load(path, ctx, now)
        state.setdefault("guards", {})
        result = mutator(state)
        if result is not None:
            if not isinstance(result, dict):
                raise StateError("State mutator must return a dictionary or None")
            state = result
        state.update(schema=1, host=ctx.host, session_id=ctx.session_id, root=str(ctx.root))
        state["updated_at"] = now
        state["expires_at"] = min(_epoch(state.get("expires_at"), now + DEFAULT_TTL), now + DEFAULT_TTL)
        data = (json.dumps(state, ensure_ascii=False, sort_keys=True, allow_nan=False) + "\n").encode("utf-8")
        if len(data) > MAX_STATE_BYTES:
            raise StateError("Session state exceeds its size bound")
        temporary = path.with_name(path.name + "." + uuid.uuid4().hex + ".tmp")
        fd = os.open(str(temporary), os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        try:
            with os.fdopen(fd, "wb") as target:
                target.write(data)
                target.flush()
                os.fsync(target.fileno())
            session_path(ctx)
            os.replace(str(temporary), str(path))
        finally:
            try:
                temporary.unlink()
            except FileNotFoundError:
                pass
        return copy.deepcopy(state)


def clear_session(ctx: Context) -> None:
    """Existing session-cleanup entry point."""
    clear_session_if_present(ctx)


def clear_session_if_present(ctx: Context) -> bool:
    """Report whether this session file was actually removed under the lock."""
    if not ctx.session_id:
        return False
    if not session_path(ctx).exists():
        return False
    with _locked(ctx) as path:
        # Identity validation prevents clearing somebody else's manually misplaced state.
        _load(path, ctx, time.time())
        try:
            path.unlink()
        except FileNotFoundError:
            return False
        return True
