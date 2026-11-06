"""Resolve a hook's project and identity without host-specific global defaults."""
import json
import os
import re
from dataclasses import dataclass
from pathlib import Path
from typing import NamedTuple, Optional


FILE_TOOLS = {'Edit', 'Write', 'MultiEdit', 'NotebookEdit', 'apply_patch'}
SHELL_TOOLS = {'Bash', 'exec_command', 'shell', 'shell_command'}


def unique_fields(pairs):
    """Reject ambiguous duplicate keys in hook payloads and evidence."""
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate field in hook JSON")
        result[key] = value
    return result


def decode_hook_json(raw: bytes):
    """Decode bounded, unambiguous UTF-8 JSON from a hook or its diagnostics."""
    def invalid_number(_value):
        raise ValueError("Non-finite number in hook JSON")
    return json.loads(raw.decode("utf-8"), object_pairs_hook=unique_fields, parse_constant=invalid_number)


class HookResult(NamedTuple):
    """Handler outcome and its existing native response text."""
    outcome: str
    reason: str
    message: str = ""


@dataclass(frozen=True)
class Context:
    root: Path
    cwd: Path
    host: str
    session_id: str


def discover_root(start: Path) -> Path:
    """Find the nearest clo-author root; nested tool working directories are valid."""
    start = Path(start).expanduser().resolve()
    if start.is_file():
        start = start.parent
    for candidate in (start,) + tuple(start.parents):
        if ((candidate / "framework/manifest.json").is_file()
                and (candidate / "PROJECT.md").is_file()):
            return candidate
    raise ValueError("No clo-author project root found (framework/manifest.json and PROJECT.md required)")


def context_from_event(event: dict, host: str, root: Optional[Path] = None) -> Context:
    if not isinstance(event, dict):
        raise ValueError("Hook event must be an object")
    if not isinstance(host, str) or not re.fullmatch(r"[a-z][a-z0-9_-]{0,31}", host):
        raise ValueError("Invalid host name")
    raw_cwd = event.get("cwd") or os.getcwd()
    if not isinstance(raw_cwd, str):
        raise ValueError("Hook cwd must be a path string")
    cwd = Path(raw_cwd).expanduser().resolve()
    project = discover_root(Path(root) if root is not None else cwd)
    if root is not None and project != Path(root).expanduser().resolve():
        raise ValueError("Explicit root is not a clo-author project root")
    session_id = event.get("session_id", "")
    if session_id is None:
        session_id = ""
    if (not isinstance(session_id, str) or len(session_id) > 256
            or any(ord(c) < 32 or ord(c) == 127 for c in session_id)):
        raise ValueError("Invalid session identity")
    if not session_id.strip():
        session_id = ""
    return Context(project, cwd, host, session_id)
