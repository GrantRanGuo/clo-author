# Careful: additional destructive-command checks

Apply the user's request as a policy constraint. Mechanical checks require enabled, trusted project hooks; coverage and setup are in `framework/runtime/README.md`.

1. Read the actual host and session ID from this session's hook context. Missing identity means mechanical activation is unavailable; do not fabricate one.
2. Run `python3 scripts/session_guards.py --host HOST --session ID careful on` from the project root. Confirm activation only after the command succeeds.
3. When the user requests deactivation, use `careful off`. An approval for a particular operation does not silently rewrite the guard; use a reversible operation or an explicitly requested mode change.

Careful recognizes common destructive shell commands: recursive or forced `rm`; Git hard reset, forced push/clean/branch deletion, checkout of working files and broad restore; `chmod 777`; and literal DROP TABLE/DATABASE statements passed to common SQL clients. Quoted text printed by `echo` is not itself a destructive command. This is command recognition, not a parser for arbitrary scripts or SQL programs.

State is separate from freeze and belongs to the actual project/host/session. It survives compaction, expires 24 hours after activation, and clears on SessionEnd when the host delivers that event. Deactivation leaves research-path protections and native host permissions in place.
