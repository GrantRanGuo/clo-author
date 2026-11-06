# Checkpoint Gotchas

- Configuration indicates a destination exists; it does not authorize a write. A checkpoint or `--auto` request does not override the host's memory policy or grant external-vault access.
- If a requested destination is unavailable, complete the other authorized saves and report the exact unsaved destination. Never claim that a prepared entry was written.
- Preserve existing `SESSION_REPORT.md` and research-journal entries. Avoid duplicating an outcome already recorded by its workflow.
- Use absolute dates for durable records. Distinguish current task work from unrelated dirty files and plans from executed results.
- Do not put secrets in local state, reports, memory, or Obsidian configuration. A gitignore rule does not make a secret safe to store there.
- Use an existing pipeline's structured state only for supported transitions; a pending required review is not a passed gate. Do not create full pipeline bookkeeping for a small isolated task.
- Bind continuity documents using the current hook-provided host/session identity. Do not use a child task ID or infer the newest report belongs to the current session.
