# Checkpoint: Session Handoff

Save an evidence-based project handoff. A checkpoint request authorizes the relevant local project records: `SESSION_REPORT.md` and, when agent work occurred, `quality_reports/research_journal.md`. Use `framework/rules/logging.md` for format and scope. Do not add a generic confirmation before these authorized saves.

Durable host memory and an external Obsidian vault are separate destinations. Use them only under the active host's instructions and explicit applicable authorization. A config file, the word “checkpoint,” or `--auto` does not authorize every destination. Preserve a user-requested preview or pause; a dry run writes nothing.

## 1. Gather relevant evidence

Use the conversation and current task artifacts, then inspect `PROJECT.md`, branch/status, relevant diffs, and any referenced plan or report. Read only the history needed to distinguish completed work from pending work. Do not infer that all working-tree changes were made in this session, or that a plan proves execution.

Record concrete outputs and paths, verified results, consequential decisions and their reasons, remaining blockers, and the next action. Include commit hashes only when commits actually exist. Exclude credentials, tokens, secrets, and unrelated private information from logs and state.

## 2. Save the authorized project handoff

Append one concise entry to `SESSION_REPORT.md`. Create the file with `# Session Report — [Project Name]` when absent. Keep the exact UTF-8 bytes of the new entry in memory for continuity, including its heading, body and final line ending. Leave the file header and earlier entries out of that selection. Link detailed reports. Append relevant agent outcomes to `quality_reports/research_journal.md` only if they are not already recorded. Preserve prior entries and avoid duplicate checkpoints.

For an active multi-phase pipeline, update its existing `quality_reports/pipeline_state.json` only when the requested scope includes that state and the evidence supports the transition. Required checks still pending must remain pending. A completed producer task is not automatically a passed independent review.

Refresh `project_dashboard.html` only when requested or already part of the checkpoint's authorized deliverables. A dashboard is a derived view; do not infer pipeline status or authorization from a stale dashboard row.

## 3. Apply separately authorized destinations

### Host-managed memory

Follow the host's prescribed memory mechanism, location, format, and authorization. Do not invent a memory root, require a `MEMORY.md` index, or edit system-managed memory directly. Load `templates/memory-entry-types.md` only when an authorized memory update is part of the request.

If memory is not requested or not authorized, omit the write and complete the project handoff. If the user explicitly requested a memory write and it is unavailable, report that destination as pending or unavailable rather than claiming it saved.

### Obsidian

Use `.claude/state/obsidian-config.md` only when Obsidian sync is requested or covered by existing explicit authorization. This compatibility path is local configuration, not permission. Read the specific vault/project mapping without exposing private paths or credentials unnecessarily.

Discover the available connector capabilities before use. Read the target note and use a non-destructive update that preserves its other content. Do not delete a note and recreate it to append a journal entry. If no safe update capability is available, retain the authorized local handoff and report the vault update as unavailable.

Update only the named destinations: for example, the matched project note, dashboard, or daily journal. Do not expand a project-note request to all vault records. Preserve existing stage decisions and avoid overwriting concurrent changes.

## 4. Report the outcome

State which requested records were saved, which remain pending or unavailable, and the next task. Report the handoff save and any session binding separately. A successful binding alone cannot establish that a native hook ran. Report a failed destination independently while completing the other authorized saves.

## Flags

| Flag | Effect |
|---|---|
| `--auto` | Save the already-authorized destinations directly; does not bypass permissions or broaden scope |
| `--memory-only` | Explicitly request the host-permitted memory update; do not write project logs or external notes |
| `--scaffold-only` | Save project records only; exclude host memory and Obsidian |
| `--dry-run` | Preview the proposed entries and destinations without writing |
| `--setup-obsidian` | Prepare local Obsidian configuration using the available example and supplied mapping; do not sync vault content |

## Obsidian setup on request

Inspect `.claude/state/obsidian-config.md.example` if available. Preserve any existing local configuration; fill only known project/vault fields and ask only for missing information needed for setup. If the example or connector is absent, describe that limitation and retain the prepared configuration. Verify that local configuration is excluded from version control. Do not start installation, enable global integrations, or write to the vault from a setup request alone.

## Compaction continuity

After saving the project handoff, use the current hook-provided host and session ID when available. From the project root, pass the exact saved entry on standard input to `python3 -B scripts/session_guards.py --host HOST --session ACTUAL_ID bind-checkpoint SESSION_REPORT.md --entry-stdin`. A successful selection replaces this session's previous checkpoint binding. Never select the first or last entry by position. For a standalone handoff dedicated to this task, `bind-checkpoint PATH` still binds the document.

Skip binding for previews, memory-only requests and setup without a saved handoff. If the identity is unavailable or the saved text cannot be matched uniquely, retain the handoff and report the binding as unavailable. A failed selection leaves any prior binding intact. Avoid appending the entry a second time. See `framework/runtime/README.md` for verification, recovery and unbinding.

## Resources

Load only the relevant template under `framework/skills/checkpoint/templates/`: `session-report-entry.md`, `research-journal-entry.md`, or `memory-entry-types.md`. `gotchas.md` covers destination and continuity pitfalls. The host and user's current instructions govern all of these defaults through `framework/CONTRACT.md`.
