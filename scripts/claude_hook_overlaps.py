"""Inspect Claude package registrations without executing project hook commands."""

import re
from typing import NamedTuple

import framework_package as pkg


SETTINGS = ".claude/settings.json"
HANDLERS = {"PreToolUse": "guard", "PostToolUse": "lint", "SessionStart": "lifecycle",
            "PreCompact": "lifecycle", "SessionEnd": "lifecycle"}
# Only these reviewed forwarding scripts are interchangeable with the direct runner.
# A project can keep an independently edited script under any of these names.
LIFECYCLE_SHA = "aa696e00247daa5e85f2c9579edb7b8baa66b3d314d7c8171ec5aa7e4fe92848"
WRAPPERS = {
    "PreToolUse": {"protect-files.sh": (5, "96e9258e967e05604e245e2fc26abc5d9620cd291e0e2c2eaf906f5225567a8e"),
                   "session-guard.py": (5, "2690f902ce67e5ff1d066f53ee6159cf7556b881f13401ff75d856cd5a3ffb34")},
    "PostToolUse": {"post-edit-lint.sh": (10, "46ea09368d95d48fdf3237e392d24599e4891d524a9c3ea2a1ddd1a65eaf254d")},
    "PreCompact": {"pre-compact.py": (10, LIFECYCLE_SHA)},
    "SessionStart": {"post-compact-restore.py": (5, LIFECYCLE_SHA)},
    "SessionEnd": {"session-end.py": (3, LIFECYCLE_SHA)},
}


def wrapper_path(name):
    return ".claude/hooks/" + name


WRAPPER_PATHS = tuple(wrapper_path(name) for names in WRAPPERS.values() for name in names)


class Registration(NamedTuple):
    position: tuple
    path: str
    group: dict
    hook: dict

    @property
    def matcher(self):
        return self.group.get("matcher", "")

    @property
    def plain_group(self):
        return set(self.group) <= {"matcher", "hooks"}


def enabled(entry):
    return entry.get("enabled") is not False and not entry.get("disabled")


def commands_for(event):
    direct = 'python3 "${CLAUDE_PROJECT_DIR}/scripts/run_hook.py" --host claude --handler ' + HANDLERS[event]
    commands = {direct: "scripts/run_hook.py"}
    for name in WRAPPERS[event]:
        path = wrapper_path(name)
        interpreter = "python3 " if name.endswith(".py") else ""
        for spelling in ('"$CLAUDE_PROJECT_DIR"/' + path, '"${CLAUDE_PROJECT_DIR}/' + path + '"',
                         '"$CLAUDE_PROJECT_DIR/' + path + '"'):
            commands[interpreter + spelling] = path
    return direct, commands


def replaces_disabled_wrapper(event, addition, groups):
    if event not in HANDLERS:
        return False
    direct, known = commands_for(event)
    return addition.get("command") == direct and any(
        hook.get("type") == "command" and hook["command"] in known and (not enabled(group) or not enabled(hook))
        for group in groups for hook in group["hooks"])


def matcher_relation(keeper, other):
    """Prove coverage for equality, match-all and literal alternatives only."""
    if not isinstance(keeper, str) or not isinstance(other, str):
        return "unknown"
    if keeper == other or keeper in ("", "*"):
        return "covered"
    if other in ("", "*"):
        return "partial"
    literal = r"[A-Za-z0-9_]+(?:\|[A-Za-z0-9_]+)*"
    if not all(re.fullmatch(literal, m) for m in (keeper, other)):
        return "unknown"
    keep, check = set(keeper.split("|")), set(other.split("|"))
    if check <= keep:
        return "covered"
    return "partial" if check & keep else "disjoint"


def registrations(groups, commands):
    for i, group in enumerate(groups):
        if enabled(group):
            for j, hook in enumerate(group["hooks"]):
                if hook.get("type") == "command" and enabled(hook) and hook["command"] in commands:
                    yield Registration((i, j), commands[hook["command"]], group, hook)


def can_remove(event, entry, keeper, files):
    if not entry.plain_group or matcher_relation(keeper.matcher, entry.matcher) != "covered":
        return False
    if entry.path == "scripts/run_hook.py":
        return entry.hook == keeper.hook
    timeout, digest = WRAPPERS[event][entry.path.rsplit("/", 1)[1]]
    wrapper = files.get(entry.path)
    return (wrapper is not None and pkg.digest(wrapper["data"]) == digest and
            entry.hook == {"command": entry.hook["command"], "type": "command", "timeout": timeout})


def inspect(data, defaults, files):
    """Return the safe candidate and findings. Files contain the proposed wrapper bytes."""
    settings = pkg.strict_json(data)
    events = pkg.validate_hook_shape(settings)
    reference = pkg.validate_hook_shape(pkg.strict_json(defaults))
    if "disableAllHooks" in settings and type(settings["disableAllHooks"]) is not bool:
        raise pkg.PackageError("Invalid project disable flag")
    if settings.get("disableAllHooks"):
        return data, []
    findings = []
    for event, handler in HANDLERS.items():
        direct, commands = commands_for(event)
        groups = events.get(event, [])
        rows = list(registrations(groups, commands))
        if len(rows) < 2:
            continue
        defaults_for_event = [(r.matcher, r.hook) for r in registrations(
            reference.get(event, []), {direct: "scripts/run_hook.py"})
            if r.plain_group and set(r.hook) <= {"command", "type", "timeout"}]
        keeper = next((r for r in rows if r.plain_group and (r.matcher, r.hook) in defaults_for_event), None)
        removed = set()
        if keeper is not None:
            for entry in rows:
                if entry is not keeper and can_remove(event, entry, keeper, files):
                    removed.add(entry.position)
                    findings.append({"event": event, "handler": handler, "duplicate": entry.path,
                                     "matcher": entry.matcher, "kept": keeper.path, "fixable": True})
        remaining = [row for row in rows if row.position not in removed]
        for i, first in enumerate(remaining):
            for second in remaining[i + 1:]:
                if matcher_relation(first.matcher, second.matcher) != "disjoint":
                    findings.append({"event": event, "handler": handler, "first": first.path, "second": second.path,
                                     "matchers": [first.matcher, second.matcher], "fixable": False})
        if removed:
            for i, j in sorted(removed, reverse=True):
                del groups[i]["hooks"][j]
                if not groups[i]["hooks"]:
                    del groups[i]
    return (pkg.json_bytes(settings) if any(f["fixable"] for f in findings) else data), findings
