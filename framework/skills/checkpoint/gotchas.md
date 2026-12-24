# Checkpoint Gotchas

- Configuration indicates a destination exists; it does not authorize a write. A checkpoint or `--auto` request does not override the host's memory policy or grant external-vault access.
- If a requested destination is unavailable, complete the other authorized saves and report the exact unsaved destination. Never claim that a prepared entry was written.
- Preserve existing `SESSION_REPORT.md` and research-journal entries. Avoid duplicating an outcome already recorded by its workflow.
- Use absolute dates for durable records. Distinguish current task work from unrelated dirty files and plans from executed results.
- Do not put secrets in local state, reports, memory, or Obsidian configuration. A gitignore rule does not make a secret safe to store there.
- Use an existing pipeline's structured state only for supported transitions; a pending required review is not a passed gate. Do not create full pipeline bookkeeping for a small isolated task.
- Bind the exact saved entry with `--entry-stdin` using the current hook-provided host and session identity. A child task ID or the newest entry in a shared report can belong to different work. On a mismatch, check the saved text and line endings before retrying. Leave the log intact.
- A workflow dry run skips all writes and binding. A binding preview with `bind-checkpoint ... --dry-run` checks an entry that has already been saved.
