"""Conservative recognition of common shell writes; this is not a shell sandbox.

Opaque programs, expansions and interactive input require native filesystem
permissions. Only an exact standalone operation CLI receives an exception.
"""
import shlex
from dataclasses import dataclass
from pathlib import Path
from typing import List

from .paths import Change, absolute

SEPARATORS = {';', '&&', '||', '|', '&', '(', ')'}
REDIRECTS = {'>', '>>', '>|', '<>', '&>', '&>>'}


@dataclass
class Shell:
    commands: List[list]
    writes: List[Change]
    uncertain: bool
    destructive: bool
    standalone: bool


class Token(str):
    def __new__(cls, value, syntax=False, expands=False):
        obj = str.__new__(cls, value)
        obj.syntax = syntax
        obj.expands = expands
        return obj


def tokens(command: str):
    """Keep quoted syntax literal and consume heredoc bodies as input data."""
    if not isinstance(command, str) or not command.strip():
        raise ValueError('Shell tool requires a nonempty command')
    result, word, quote, started, expansion, i = [], '', None, False, False, 0
    heredocs = []
    def flush():
        nonlocal word, started, expansion
        if started:
            if result and result[-1].syntax and result[-1] in ('<<', '<<-'):
                heredocs.append((word, result[-1] == '<<-'))
            result.append(Token(word, expands=expansion))
        word, started, expansion = '', False, False
    while i < len(command):
        char = command[i]
        if quote:
            if char == quote:
                quote = None
            elif char == "\\" and quote == '"' and i + 1 < len(command) and command[i + 1] in ('$', '`', '"', "\\", "\n"):
                i += 1
                if command[i] != "\n":
                    word += command[i]
            else:
                word += char
                expansion = expansion or (quote == '"' and char in '$`')
        elif char in ("'", '"'):
            quote, started = char, True
        elif char == "\\":
            i += 1
            if i >= len(command):
                raise ValueError('Unterminated shell escape')
            if command[i] != "\n":
                word += command[i]
                started = True
        elif char == '#' and not started:
            end = command.find("\n", i)
            i = len(command) if end < 0 else end - 1
        elif char in ' \t\r':
            flush()
        elif char in '; &|<>()\n':
            flush()
            value = char
            while i + 1 < len(command) and command[i + 1] in ';&|<>()' and char != "\n":
                i += 1
                value += command[i]
            if value == '<<' and i + 1 < len(command) and command[i + 1] == '-':
                i += 1
                value = '<<-'
            result.append(Token(value, True))
            if char == '\n' and heredocs:
                cursor = i + 1
                for delimiter, strip_tabs in heredocs:
                    while cursor < len(command):
                        end = command.find('\n', cursor)
                        end = len(command) if end < 0 else end
                        line = command[cursor:end]
                        cursor = end + 1 if end < len(command) else end
                        if (line.lstrip('\t') if strip_tabs else line) == delimiter:
                            break
                    else:
                        raise ValueError('Unterminated shell heredoc')
                heredocs.clear()
                i = cursor - 1
        else:
            word += char
            expansion = expansion or char in '$`*?~'
            started = True
        i += 1
    if quote:
        raise ValueError('Unterminated shell quote')
    flush()
    if heredocs:
        raise ValueError('Unterminated shell heredoc')
    return result


def operands(argv):
    """Operands and common target-directory options for filesystem utilities."""
    result, target, options = [], None, True
    it = iter(argv)
    for arg in it:
        if options and arg == '--':
            options = False
        elif options and arg in ('-t', '--target-directory'):
            target = next(it, None)
            if target is None:
                raise ValueError('Missing target directory')
        elif options and arg.startswith('-t') and not arg.startswith('--') and len(arg) > 2:
            target = arg[2:]
        elif options and arg.startswith('--target-directory='):
            target = arg.split('=', 1)[1]
        elif options and arg.startswith('-'):
            continue
        else:
            result.append(arg)
    return result, target


def careful(argv):
    if not argv:
        return False
    name, args = Path(argv[0]).name, argv[1:]
    if name in ('sudo', 'env', 'command', 'exec', 'nohup'):
        return any(careful(argv[i:]) for i in range(1, len(argv)))
    if name == 'rm':
        flags = ''.join(a[1:] for a in args if a.startswith('-') and not a.startswith('--'))
        return 'r' in flags.lower() or '--recursive' in args or '--force' in args or 'f' in flags
    if name == 'git':
        return (('reset' in args and '--hard' in args)
                or ('clean' in args and any(a.startswith('-') and 'f' in a for a in args))
                or ('push' in args and any(a == '-f' or a.startswith('--force') for a in args))
                or ('branch' in args and '-D' in args)
                or ('checkout' in args and '--' in args)
                or ('restore' in args and ('.' in args or '--worktree' in args)))
    if name == 'chmod':
        return any(a.lstrip('0') == '777' for a in args)
    if name in ('psql', 'mysql', 'sqlite3'):
        import re
        return any(re.search(r'\bDROP\s+(TABLE|DATABASE)\b', a, re.I) for a in args)
    return False


def analyze(command: str, cwd: Path) -> Shell:
    raw = tokens(command)
    commands, current, writes = [], [], []
    uncertain, redirected = False, False
    for token in raw:
        if token.syntax and (token in SEPARATORS or token == '\n'):
            if current:
                commands.append(current)
                current = []
        else:
            current.append(token)
    if current:
        commands.append(current)
    clean_commands = []
    destructive = False
    for segment in commands:
        args, i = [], 0
        while i < len(segment):
            arg = segment[i]
            if arg.syntax and arg in REDIRECTS:
                redirected = True
                if i + 1 >= len(segment):
                    raise ValueError('Missing shell redirection target')
                target = segment[i + 1]
                if target not in ('&1', '&2'):
                    writes.append(Change(absolute(target, cwd)))
                i += 2
                continue
            if arg.syntax and arg in ('<', '<<', '<<-', '<<<', '>&', '<&'):
                redirected = True
                uncertain = uncertain or arg in ('<<', '<<-', '<<<')
                i += 2
                continue
            args.append(arg)
            i += 1
        clean_commands.append(args)
        if not args:
            continue
        destructive = destructive or careful(args)
        name = Path(args[0]).name
        vals, target = operands(args[1:])
        uncertain = uncertain or any('$' in a or '`' in a or '*' in a or '?' in a for a in args)
        if name == 'cd':
            if len(vals) == 1:
                cwd = absolute(vals[0], cwd)
            else:
                uncertain = True
            continue
        if name in ('sudo', 'env', 'command', 'exec', 'nohup'):
            # Retain inner direct utility writes, without granting operation exceptions.
            start = next((j for j, a in enumerate(args[1:], 1)
                          if not a.startswith('-') and '=' not in a), None)
            if start is not None:
                inner = analyze(shlex.join(args[start:]), cwd)
                writes.extend(inner.writes)
                uncertain = uncertain or inner.uncertain
            continue
        recursive = name in ('rm', 'rmdir', 'mv', 'rsync', 'chmod', 'chown') or (name == 'cp' and any(a.startswith('-') and ('r' in a or 'R' in a or a in ('-a', '--archive', '--recursive')) for a in args[1:]))
        selected = []
        if name in ('rm', 'rmdir', 'unlink', 'touch', 'mkdir', 'truncate', 'shred'):
            selected = vals
        elif name in ('chmod', 'chown'):
            selected = vals if any(a.startswith('--reference=') for a in args) else vals[1:]
        elif name in ('cp', 'mv', 'install', 'ln', 'rsync'):
            if target:
                selected = [target]
                # cp -t DIR source/settings.json mutates DIR/settings.json.
                selected += [str(Path(target) / Path(v).name) for v in vals]
            elif vals:
                selected = [vals[-1]]
                dst = absolute(vals[-1], cwd)
                if dst.is_dir() or len(vals) > 2:
                    selected += [str(dst / Path(v).name) for v in vals[:-1]]
            if name == 'mv' or name == 'rsync' and '--remove-source-files' in args:
                selected += vals if target else vals[:-1]
        elif name == 'tee':
            selected = vals
        elif name == 'dd':
            selected = [a[3:] for a in args[1:] if a.startswith('of=')]
        elif name in ('sed', 'perl') and any(a == '--in-place' or a.startswith('-i') for a in args[1:]):
            selected = vals[1:]
        elif name in ('python', 'python3') and '-c' in args:
            # Literal writes are observable; arbitrary Python remains outside shell coverage.
            selected = literal_python_writes(args[args.index('-c') + 1]) if args.index('-c') + 1 < len(args) else []
            uncertain = True
        elif name not in ('cat', 'ls', 'pwd', 'echo', 'printf', 'head', 'tail', 'rg', 'grep', 'find', 'git', 'test', 'true', 'false', 'wc', 'stat', 'sha256sum', 'shasum'):
            uncertain = True
        writes.extend(Change(absolute(v, cwd), recursive) for v in selected if v != '-')
    return Shell(clean_commands, writes, uncertain, destructive,
                 len(commands) == 1 and not redirected and not any(t.expands for t in raw) and not any(t.syntax and (t in SEPARATORS or t == "\n") for t in raw))


def literal_python_writes(code):
    import ast
    try:
        tree = ast.parse(code)
    except SyntaxError:
        return []
    targets = []
    def literal(node):
        return node.value if isinstance(node, ast.Constant) and isinstance(node.value, str) else None
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        if isinstance(node.func, ast.Name) and node.func.id == 'open' and node.args:
            mode = literal(node.args[1]) if len(node.args) > 1 else next((literal(k.value) for k in node.keywords if k.arg == 'mode'), 'r')
            path = literal(node.args[0])
            if path and mode and any(c in mode for c in 'wax+'):
                targets.append(path)
        if isinstance(node.func, ast.Attribute):
            obj = node.func.value
            if node.func.attr in ('write_text', 'write_bytes', 'unlink', 'mkdir', 'touch', 'rmdir') and isinstance(obj, ast.Call) and obj.args:
                path = literal(obj.args[0])
                if path:
                    targets.append(path)
    return targets
