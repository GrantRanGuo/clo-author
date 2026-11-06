"""Small advisory checks using actual changed paths; never execute edited code."""
import re
from .context import FILE_TOOLS, HookResult
from .paths import file_changes, absolute


def evaluate(event, ctx):
    tool = event.get('tool_name')
    if not isinstance(tool, str) or not tool.strip() or tool != tool.strip():
        raise ValueError('Lint tool_name must be a nonempty string')
    if tool not in FILE_TOOLS:
        return HookResult('skipped', 'unhandled_tool')
    data = event.get('tool_input', {})
    if not isinstance(data, dict):
        raise ValueError('Lint input must be an object')
    cwd = absolute(data.get('workdir') or data.get('cwd') or str(ctx.cwd), ctx.cwd)
    findings = []
    inspected = False
    for change in file_changes(event, cwd):
        path = change.path
        if path.suffix.lower() not in ('.py', '.r', '.jl', '.do') or not path.is_file():
            continue
        if path.stat().st_size > 1024 * 1024:
            continue
        inspected = True
        content = path.read_text(errors='replace')
        # Portability and data safety signals only; a match is not a correctness verdict.
        for line_no, line in enumerate(content.splitlines(), 1):
            if re.search(r'(?:/Users/|/home/|[A-Z]:\\Users\\)', line):
                findings.append(f'{path.name}:{line_no}: check hard-coded machine path')
            if path.suffix.lower() == '.do' and re.search(r'^\s*(?:save|export\s+\w+)\s+.*data[/\\](?:raw|mirror)[/\\].*\breplace\b', line, re.I):
                findings.append(f'{path.name}:{line_no}: script may overwrite protected input data')
            if len(findings) >= 5:
                break
        if len(findings) >= 5:
            break
    if findings:
        return HookResult('acted', 'lint_findings', ('Advisory script checks:\n' + '\n'.join(findings))[:1800])
    if inspected:
        return HookResult('acted', 'lint_checked')
    return HookResult('skipped', 'no_eligible_file')


def handle(event, ctx):
    return evaluate(event, ctx).message
