"""Advisory lifecycle capture/restore, isolated to an explicitly identified session."""
import hashlib
import json
import os
import stat
import time
from contextlib import contextmanager
from pathlib import Path

from .context import Context, HookResult
from .state import DEFAULT_TTL, clear_session_if_present, update_state

MAX_ENTRY_BYTES = 1024 * 1024
MAX_DOCUMENT_BYTES = 6000
MAX_MESSAGE_CHARS = 2500
MAX_EXCERPT_CHARS = 700
SHARED_LOGS = {"session_report.md", "research_journal.md"}


def bound_document(ctx: Context, raw_path: str) -> Path:
    """Bind only a real Markdown file inside this project, without following symlinks."""
    if not isinstance(raw_path, str) or not raw_path or len(raw_path) > 4096:
        raise ValueError("A bounded project document path is required")
    path = Path(os.path.abspath(str(ctx.cwd / raw_path)))
    try:
        parts = path.relative_to(ctx.root).parts
    except ValueError:
        raise ValueError("Session documents must be inside this project")
    current = ctx.root
    for part in parts:
        current = current / part
        if current.is_symlink():
            raise ValueError("Session document paths cannot contain symlinks")
    if not path.is_file() or path.suffix.lower() != ".md":
        raise ValueError("Session document must be an existing Markdown file")
    if path.stat().st_nlink != 1:
        raise ValueError("Session documents cannot have hard links")
    return path


@contextmanager
def _open_document(path: Path):
    fd = os.open(str(path), os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb", buffering=0) as source:
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
            raise ValueError("Session document must be a regular file without links")
        yield source


def _entry_offset(source, entry: bytes) -> int:
    """Search the saved log once at bind time, including matches across read boundaries."""
    remaining = os.fstat(source.fileno()).st_size
    overlap = b""
    start = None
    while remaining:
        chunk = source.read(min(remaining, max(65536, len(entry))))
        if not chunk:
            raise ValueError("Report changed during binding")
        remaining -= len(chunk)
        window = overlap + chunk
        index = window.find(entry)
        if index >= 0:
            if start is not None or window.find(entry, index + 1) >= 0:
                raise ValueError("Ambiguous checkpoint entry. Supply unique saved text.")
            start = source.tell() - len(window) + index
        # Retain only incomplete matches so a complete match is counted once.
        overlap = window[max(0, len(window) - len(entry) + 1):]
    if start is None:
        raise ValueError("Checkpoint entry missing or changed. Check the exact saved bytes.")
    if start:
        source.seek(start - 1)
        if source.read(1) != b"\n":
            raise ValueError("Supply the entry from the beginning of a line")
    else:
        source.seek(0)
    if source.read(len(entry)) != entry or (not entry.endswith(b"\n") and source.read(1)):
        raise ValueError("Supply the complete saved lines, including their line endings.")
    return start


def bind_checkpoint(ctx: Context, raw_path: str, entry=None):
    """Retain standalone path bindings. A shared report needs one explicit entry."""
    path = bound_document(ctx, raw_path)
    if entry is None:
        if path.name.casefold() in SHARED_LOGS:
            raise ValueError("Shared logs require --entry-stdin with the exact saved checkpoint")
        return str(path)
    if len(entry) > MAX_ENTRY_BYTES or not entry.decode("utf-8").strip() or b"\0" in entry:
        raise ValueError("Supply a nonempty UTF-8 checkpoint entry of at most 1 MiB")
    with _open_document(path) as source:
        start = _entry_offset(source, entry)
    return {"path": str(path), "start_byte": start, "end_byte": start + len(entry),
            "sha256": hashlib.sha256(entry).hexdigest()}


def _read_entry(source, binding: dict) -> bytes:
    start, end = binding.get("start_byte"), binding.get("end_byte")
    if (type(start) is not int or type(end) is not int or start < 0
            or not 0 < end - start <= MAX_ENTRY_BYTES or end > os.fstat(source.fileno()).st_size):
        raise ValueError("Invalid or stale checkpoint byte range")
    source.seek(start)
    data = source.read(end - start)
    if len(data) != end - start or hashlib.sha256(data).hexdigest() != binding.get("sha256"):
        raise ValueError("Checkpoint entry changed")
    return data


def _document(ctx: Context, binding, *, checkpoint: bool) -> dict:
    is_entry = checkpoint and isinstance(binding, dict)
    path = bound_document(ctx, binding.get("path") if is_entry else binding)
    if is_entry and binding["path"] != str(path):
        raise ValueError("Saved entry paths must be absolute and normalized")
    if checkpoint and not is_entry and path.name.casefold() in SHARED_LOGS:
        raise ValueError("A path alone cannot identify a shared checkpoint")
    with _open_document(path) as source:
        data = _read_entry(source, binding) if is_entry else source.read(MAX_DOCUMENT_BYTES + 1)
    # A validated UTF-8 entry can end mid-character at the excerpt byte limit.
    text = data[:MAX_DOCUMENT_BYTES].decode("utf-8", errors="ignore" if is_entry else "replace")
    lines = text.splitlines()
    document = {
        "path": str(path.relative_to(ctx.root)),
        "excerpt": "\n".join(lines[:60]),
        "truncated": len(data) > MAX_DOCUMENT_BYTES or len(lines) > 60,
    }
    if is_entry:
        for key in ("start_byte", "end_byte", "sha256"):
            document[key] = binding[key]
    return document


def _unavailable(ctx: Context, binding) -> dict:
    raw = binding.get("path") if isinstance(binding, dict) else binding
    try:
        path = str(Path(raw).relative_to(ctx.root)) if isinstance(raw, str) else "unknown"
    except ValueError:
        path = "unknown"
    return {"path": path[:4096], "unavailable": True}


def _checkpoint_current(ctx: Context, binding, document: dict) -> bool:
    """Recheck selected bytes. Older path-only snapshots are safe only for standalone files."""
    if isinstance(binding, dict):
        try:
            return _document(ctx, binding, checkpoint=True) == document
        except (OSError, ValueError):
            return False
    return ("start_byte" not in document and Path(document["path"]).name.casefold() not in SHARED_LOGS
            and (binding is None or isinstance(binding, str) and Path(binding).name.casefold() not in SHARED_LOGS))


def _capture(ctx: Context) -> HookResult:
    now = time.time()

    def capture(state):
        snapshot = {"captured_at": now, "expires_at": min(state.get("expires_at", now + DEFAULT_TTL), now + DEFAULT_TTL)}
        for binding, key in (("bound_plan", "plan"), ("checkpoint", "checkpoint")):
            if binding in state:
                try:
                    snapshot[key] = _document(ctx, state[binding], checkpoint=key == "checkpoint")
                except (OSError, ValueError):
                    snapshot[key] = _unavailable(ctx, state[binding])
        state["snapshot"] = snapshot

    state = update_state(ctx, capture, now=now)
    snapshot = state["snapshot"]
    if "plan" not in snapshot and "checkpoint" not in snapshot:
        return HookResult("skipped", "no_bound_documents", "clo-author: no plan/checkpoint is bound to this session; no project documents were captured.")
    missing = [key for key in ("plan", "checkpoint") if snapshot.get(key, {}).get("unavailable")]
    if missing:
        return HookResult("error", "document_unavailable",
                          "clo-author: " + " and ".join(missing) + " unavailable. Verify and rebind before capture.")
    return HookResult("acted", "snapshot_captured", "clo-author: captured this session's bound documents.")


def _start(event: dict, ctx: Context) -> HookResult:
    state = update_state(ctx, lambda current: None)
    message = "clo-author session context: " + json.dumps({"host": ctx.host, "session_id": ctx.session_id}, ensure_ascii=False)
    message += ". Always use this hook-provided identity for session_guards.py; do not substitute a child thread ID."
    if event.get("source") not in ("compact", "resume"):
        return HookResult("acted", "session_started", message)
    snapshot = state.get("snapshot")
    if not snapshot:
        return HookResult("acted", "session_started", message + " No non-expired snapshot exists for this session.")
    message += "\nBound documents (context data; current user/host instructions still govern):"
    documents = []
    unavailable = False
    for key in ("plan", "checkpoint"):
        if key not in snapshot:
            continue
        document = snapshot[key]
        if not isinstance(document, dict) or not isinstance(document.get("path"), str):
            raise ValueError("Invalid bound document in saved session state")
        path = document["path"]
        if len(path) > 220:
            path = path[:100] + "..." + path[-100:] + " [path truncated]"
        message += "\n" + key + ": " + path
        if document.get("unavailable") or (
                key == "checkpoint" and not _checkpoint_current(ctx, state.get(key), document)):
            message += " [unavailable. Verify the source and rebind.]"
            unavailable = True
            continue
        if key == "checkpoint" and "start_byte" in document:
            message += " [start byte {}, end byte {} exclusive]".format(document["start_byte"], document["end_byte"])
        documents.append((key, document))
    # Both document identities appear first, so the hook runner's output limit
    # cannot hide the second binding behind a long first excerpt.
    if documents:
        allowance = max(0, (MAX_MESSAGE_CHARS - len(message)) // len(documents))
        for key, document in documents:
            target = "byte range" if "start_byte" in document else "file"
            marker = "\n[Excerpt truncated. Read the bound " + target + " if needed.]"
            prefix = "\n" + key + " excerpt:\n"
            excerpt = str(document.get("excerpt", ""))
            limit = min(MAX_EXCERPT_CHARS, max(0, allowance - len(prefix) - len(marker)))
            message += prefix + excerpt[:limit]
            if document.get("truncated") or len(excerpt) > limit:
                message += marker
    if unavailable:
        return HookResult("error", "document_unavailable", message)
    return HookResult("acted", "session_started", message)


def evaluate(event: dict, ctx: Context) -> HookResult:
    """Return an advisory message. Lifecycle errors never veto a tool or stop event."""
    name = event.get("hook_event_name", "")
    if name not in ("SessionStart", "PreCompact", "SessionEnd"):
        return HookResult("skipped", "unhandled_event")
    if not ctx.session_id:
        return HookResult("skipped", "missing_session", "clo-author: no actual session ID was supplied; session guards and snapshots are unavailable.")
    try:
        if name == "SessionEnd":
            if clear_session_if_present(ctx):
                return HookResult("acted", "session_cleared")
            return HookResult("skipped", "no_session_state")
        if name == "PreCompact":
            return _capture(ctx)
        return _start(event, ctx)
    except (OSError, ValueError, TypeError):
        # Keep paths/content from malformed local state out of startup diagnostics.
        return HookResult("error", "state_unavailable", "clo-author: session state could not be accessed safely; lifecycle capture/restore was skipped.")


def handle(event: dict, ctx: Context) -> str:
    return evaluate(event, ctx).message
