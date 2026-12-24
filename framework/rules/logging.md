---
paths:
  - "SESSION_REPORT.md"
  - "quality_reports/research_journal.md"
  - "quality_reports/plans/**"
---

# Logging

Record evidence needed to resume work or assess a decision. Keep user-facing progress concise and follow the host's communication requirements. Logging does not add a new approval checkpoint, require a restart, or justify cutting short a detailed requested deliverable.

## Project handoff

For an authorized checkpoint or substantial session handoff, append to `SESSION_REPORT.md`. Create it if needed with `# Session Report — [Project Name]`. Record operations and artifact paths, decisions and reasons, verified results, and pending work. Include commit hashes only for actual commits. Link detailed evidence instead of duplicating it, omit empty sections, and preserve prior entries.

Use `framework/skills/checkpoint/templates/session-report-entry.md` when a template helps. A small completed task can be reported directly unless a handoff record is requested or needed by the active workflow. Do not pause productive work merely to produce a per-turn log.

For compaction continuity, follow `framework/skills/checkpoint/workflow.md`. Bind only the exact entry saved for this session in a shared report. If recovery warns that the entry is unavailable, verify its source before rebinding. Never substitute a different session's entry.

## Research journal

Append material agent outcomes, independent-review verdicts, and phase decisions to `quality_reports/research_journal.md` for an active research workflow. Avoid duplicate entries from a producer, orchestrator, and checkpoint for the same outcome. Routine worker messages and unchanged polls do not need separate journal entries.

Use `framework/skills/checkpoint/templates/research-journal-entry.md`. Identify the artifact and version, mode and scope of review, the actual outcome, remaining dependencies, and report path. Record a score only when a scoring review actually produced one. “Not scored” is not the same as justified N/A for a required gate.

The journal is a navigation record, not independent proof that a check passed. Gate decisions use the actual current artifacts and reports under `quality.md`; stale scores and narrative claims are insufficient.

## Pipeline state and traces

For a multi-phase pipeline that uses structured state, maintain `quality_reports/pipeline_state.json` from `templates/pipeline-state.json`. Update relevant entries after material artifact, review, or phase changes; retain report links and distinguish pending, passed, failed, and justified N/A according to `quality.md`. An isolated inspection or small fix does not require a new pipeline-state file.

During recovery, read the bound handoff and the state relevant to the active task. Verify that their artifacts and review versions still match. Do not assume another task's most recent state belongs to this session.

Execution traces under `quality_reports/traces/` and cross-run learning analysis are useful when requested or when diagnosing repeated failures; do not generate and analyze them after every ordinary task. Any proposed durable learning follows `meta-governance.md` and the host's memory policy. A log or checkpoint request does not authorize arbitrary memory writes.

## Dashboard and privacy

The dashboard is a derived view managed by the dashboard skill. Refresh it when requested or part of the current deliverable, not after every log update. Follow `framework/skills/dashboard/workflow.md` when relevant.

Never write credentials, tokens, or secrets into reports, state, logs, or templates. Read only task-relevant local configuration, preserve existing customizations, and use actual host capabilities for any separately authorized external save.
