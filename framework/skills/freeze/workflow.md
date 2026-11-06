# Freeze: restrict writes for this session

Apply the user's directory restriction immediately as a policy constraint. Mechanical checks require the active host's project hooks to be enabled and trusted; see `framework/runtime/README.md` for coverage and setup.

1. Take the actual `host` and `session_id` from this session's hook context. Do not invent an ID or substitute a child thread ID. If unavailable, report that mechanical activation is unavailable and continue within the requested restriction.
2. From the project root, run `python3 scripts/session_guards.py --host HOST --session ID freeze DIR [DIR ...]`. Use existing directories and quote paths with spaces. Check the command's result before reporting activation.
3. Report the allowed directories and expiry. To deactivate after the user requests it, run the same command with `freeze off`.

State is isolated by project, host, and hook session ID. Guards survive compaction, expire 24 hours after activation, and are cleared when that host emits SessionEnd. SessionEnd may be delayed; expiry remains the fallback. Old project-wide `.claude/state/session-guards.json` files are preserved but ignored.

Freeze checks every supported file/patch target and every recognized shell write, including the source of moves and all destinations of controlled promotion/ingestion. It does not exempt `.claude/`, `.codex/`, or `.agents/`. The session controller can turn freeze off without making those directories generally writable. Read operations remain available. Disabling freeze does not disable raw-data, mirror, or promotion protection.

The shell recognizer cannot enforce arbitrary programs, expansions, interactive input, or writes through unknown tools. Use native filesystem permissions for those boundaries; never claim that a state file or a parser fixture alone proves active host enforcement.
