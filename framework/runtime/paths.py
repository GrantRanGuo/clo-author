"""Normalize edit targets without mistaking prefix siblings or symlink aliases."""
import os
from dataclasses import dataclass
from pathlib import Path
from typing import List


@dataclass(frozen=True)
class Change:
    path: Path
    recursive: bool = False


def absolute(value: str, cwd: Path) -> Path:
    if not isinstance(value, str) or not value or '\x00' in value or '\n' in value:
        raise ValueError('A write target must be a nonempty path string')
    path = Path(value).expanduser()
    return Path(os.path.abspath(str(path if path.is_absolute() else cwd / path)))


def case_insensitive(path: Path) -> bool:
    """Probe identity without writes; macOS volumes may be case-sensitive or not."""
    for candidate in (path,) + tuple(path.parents):
        if not candidate.name or candidate.name.swapcase() == candidate.name:
            continue
        try:
            return candidate.samefile(candidate.with_name(candidate.name.swapcase()))
        except (FileNotFoundError, NotADirectoryError):
            if candidate.exists():
                return False
    return False


def inside(path: Path, parent: Path) -> bool:
    if path == parent or parent in path.parents:
        return True
    if case_insensitive(parent):
        parts, base = tuple(p.casefold() for p in path.parts), tuple(p.casefold() for p in parent.parts)
        return parts[:len(base)] == base
    return False


def variants(path: Path):
    return {path, path.resolve()}


def overlaps(change: Change, protected: Path) -> bool:
    return any(inside(p, q) or (change.recursive and inside(q, p))
               for p in variants(change.path) for q in variants(protected))


def patch_changes(patch: str, cwd: Path) -> List[Change]:
    """Read apply_patch file headers, never headers inside added/context content."""
    if not isinstance(patch, str):
        raise ValueError('apply_patch requires tool_input.command containing a patch')
    lines = patch.splitlines()
    if not lines or lines[0] != '*** Begin Patch' or lines[-1] != '*** End Patch':
        raise ValueError('Malformed apply_patch envelope')
    changes = []
    operation = None
    moved = False
    for line in lines[1:-1]:
        if line.startswith(('*** Add File: ', '*** Update File: ', '*** Delete File: ')):
            operation, value = line[4:].split(' File: ', 1)
            changes.append(Change(absolute(value, cwd), operation == 'Delete'))
            moved = False
        elif line.startswith('*** Move to: '):
            if operation != 'Update' or moved:
                raise ValueError('Patch move must follow an update')
            changes.append(Change(absolute(line[len('*** Move to: '):], cwd)))
            moved = True
        elif operation is None:
            raise ValueError('Patch content precedes its file header')
        elif line.startswith(('*** ',)) and line != '*** End of File':
            raise ValueError('Unrecognized patch header')
        elif not (line.startswith(('+', '-', ' ', '@@')) or line == '*** End of File'):
            raise ValueError('Malformed patch content')
    if not changes:
        raise ValueError('Patch has no file targets')
    return changes


def file_changes(event: dict, cwd: Path) -> List[Change]:
    tool = event.get('tool_name')
    data = event.get('tool_input')
    if not isinstance(data, dict):
        raise ValueError('File tool input must be an object')
    if tool == 'apply_patch':
        return patch_changes(data.get('command', data.get('input')), cwd)
    field = 'notebook_path' if tool == 'NotebookEdit' else 'file_path'
    return [Change(absolute(data.get(field), cwd))]
