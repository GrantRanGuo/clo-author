"""Shared pre-tool policy for Claude file tools and Codex patch/shell events."""
import contextlib
import fnmatch
import importlib.util
import io
import json
from pathlib import Path

from .context import Context, FILE_TOOLS, HookResult, SHELL_TOOLS
from .paths import Change, absolute, file_changes, inside, overlaps, variants, case_insensitive
from .shell import analyze
from .overleaf import denial as overleaf_denial
from .state import load_state
from ..project_layout import load_layout

PROTECTED_PATTERNS = ('settings.json', 'strategy-memo-*.md', 'referee-report-*.md', 'quality-score-*.json')
OPERATION_SCRIPTS = {'promote.py', 'ingest_raw.py'}


def _operation(args, cwd, root):
    if not args:
        return None
    position = 1 if Path(args[0]).name in ('python', 'python3') else 0
    if len(args) <= position or args[position].startswith('-'):
        return None
    script = absolute(args[position], cwd)
    if script.name not in OPERATION_SCRIPTS:
        return None
    expected = root / 'scripts' / script.name
    if script != expected or script.resolve() != expected or not script.is_file():
        return None
    spec = importlib.util.spec_from_file_location('clo_operation_' + script.stem, str(script))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    with contextlib.redirect_stderr(io.StringIO()), contextlib.redirect_stdout(io.StringIO()):
        return module.describe_operation(args[position + 1:], root)


def _protected(ctx):
    layout = load_layout(ctx.root)
    protections = [
        (ctx.root / 'data/mirror', 'The data mirror is read-only.'),
        (ctx.root / 'data/raw', 'Raw inputs are immutable. Add a new registered source with scripts/ingest_raw.py; clean data in data/cleaned/.'),
        (ctx.root / 'manuscript/tables', 'Use the PI-authorized scripts/promote.py operation for manuscript results.'),
        (ctx.root / 'manuscript/figures', 'Use the PI-authorized scripts/promote.py operation for manuscript results.'),
        (ctx.root / 'manuscript/PROMOTIONS.md', 'The promotion ledger is maintained only by scripts/promote.py.'),
    ]
    for key in ('tables', 'figures', 'ledger'):
        protections.append((ctx.root / layout.paths()[key],
                            'Use the PI-authorized scripts/promote.py operation for configured manuscript results.'))
    protections.append((ctx.root / 'project-layout.json',
                        'Project layout is project-owned. Change it only through an explicitly authorized, validated setup or migration.'))
    config = ctx.root / '.claude/state/data-mirror.json'
    if config.exists():
        try:
            obj = json.loads(config.read_text())
            mirror = obj.get('root')
            if not isinstance(mirror, str) or not Path(mirror).is_absolute():
                raise ValueError('Configured mirror root must be an absolute path')
            protections.append((absolute(mirror, ctx.root), 'The configured external data mirror is read-only.'))
        except (OSError, ValueError, AttributeError) as exc:
            raise ValueError('Cannot validate configured data mirror: ' + str(exc))
    return protections


def evaluate(event: dict, ctx: Context) -> HookResult:
    tool = event.get('tool_name')
    if not isinstance(tool, str) or not tool.strip() or tool != tool.strip():
        return HookResult('error', 'invalid_input', 'Cannot validate operation: tool_name must be a nonempty string.')
    if tool not in FILE_TOOLS | SHELL_TOOLS:
        return HookResult('skipped', 'unhandled_tool')
    data = event.get('tool_input')
    if not isinstance(data, dict):
        return HookResult('error', 'invalid_input', 'Cannot validate file/shell operation: tool_input must be an object.')
    try:
        cwd = absolute(data.get('workdir') or data.get('cwd') or str(ctx.cwd), ctx.cwd)
        state = load_state(ctx)
        guards = state.get('guards', {})
        exception = None
        if tool in FILE_TOOLS:
            changes = file_changes(event, cwd)
        else:
            shell = analyze(data.get('command', data.get('cmd')), cwd)
            overleaf_reason = overleaf_denial(shell, cwd, ctx.root)
            if overleaf_reason:
                return HookResult('denied', 'protected_operation', overleaf_reason)
            if guards.get('careful', {}).get('active') and shell.destructive:
                return HookResult('denied', 'careful', 'Careful mode blocks this destructive command. Use a reversible operation, or have the user explicitly disable careful mode for this session.')
            # Exceptions are capabilities of validated programs, never substrings.
            for args in shell.commands:
                operation = _operation(args, cwd, ctx.root)
                if operation is not None:
                    if not shell.standalone:
                        return HookResult('denied', 'protected_operation', 'Run the protected operation as a standalone command, without shell chaining or redirection.')
                    exception = operation
            changes = ([Change(Path(p)) for p in exception['writes']]
                       if exception is not None else shell.writes)
        protections = _protected(ctx)
        freeze = guards.get('freeze', {})
        for change in changes:
            if freeze.get('active'):
                allowed = [Path(p) for p in freeze['allowed_paths']]
                if not all(any(inside(p, a) for a in allowed) for p in variants(change.path)):
                    return HookResult('denied', 'freeze', "Freeze mode: write target is outside this session's allowed directories: " + str(change.path))
            for protected, reason in protections:
                # Controlled operations still cannot mutate any configured mirror.
                is_mirror = reason.startswith(('The data mirror', 'The configured external'))
                if (exception is None or is_mirror) and overlaps(change, protected):
                    return HookResult('denied', 'protected_path', reason + ' Target: ' + str(change.path))
            if exception is None:
                if any(fnmatch.fnmatchcase(p.name.casefold() if case_insensitive(p.parent) else p.name, pattern) for p in variants(change.path)
                       for pattern in PROTECTED_PATTERNS):
                    return HookResult('denied', 'protected_pattern', 'Protected file pattern: ' + str(change.path) + '. Review and edit this protected artifact directly through the user-controlled workflow.')
        return HookResult('acted', 'allowed')
    except (ValueError, OSError, RuntimeError, SystemExit) as exc:
        return HookResult('error', 'validation_failed', 'Cannot validate protected operation: ' + str(exc)[:400])


def check(event: dict, ctx: Context) -> str:
    """Native denial reason, or empty text without granting approval."""
    return evaluate(event, ctx).message
