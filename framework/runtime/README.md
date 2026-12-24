# Shared hook runtime

Both native adapters invoke `scripts/run_hook.py`; Python 3.9+ and a POSIX filesystem are required. The runtime uses only the standard library. These controls supplement the host sandbox and user authorization.

## Native setup and verification

Claude reads project `.claude/settings.json` and uses `CLAUDE_PROJECT_DIR`. Codex reads `.codex/hooks.json`; its commands find the nearest ancestor containing `framework/manifest.json` and `PROJECT.md` from the session working directory. No checkout-specific path or Git repository is required.

Review the configured commands and shared runtime before trusting hooks. In Codex, open `/hooks` to review and trust the changed project hooks; project configuration must also be trusted. Never enable a hook-trust bypass or rewrite the host's trust store. Hosts can skip untrusted, disabled, unavailable, or timed-out hooks. A fixture pass verifies code/command execution, not actual host loading. See the Step 2 compatibility record for the observed installation/dispatch status.

PreToolUse denial uses exit 2 and a bounded stderr reason on both hosts. Success is silent and grants no extra native permission. PostToolUse lint is advisory. Lifecycle errors cannot block a tool or Stop event. SessionEnd has a three-second timeout. Multiple matching hooks may run concurrently, so the package uses one guard handler per event and does not assume ordering with user hooks.

## Diagnose project hooks

Manuscript result protections read project-owned `project-layout.json` through `framework/project_layout.py`. They cover the configured table/figure directories and ledger as well as the historical default locations. Missing configuration uses defaults; invalid configuration denies operations requiring protection checks. The configuration itself is protected from routine edits; change it through an explicitly authorized staged setup or migration (`framework/project-layout.md`).

From the project root, run:

```sh
python3 scripts/hook_status.py
python3 scripts/hook_status.py --host codex --session ACTUAL_HOOK_SESSION_ID --hours 2 --json
```

The first command shows both adapters. The second selects the session ID printed by the host at SessionStart. `--root` selects an existing project. The default window is 24 hours (range 1–168), and the default report shows the eight most recently observed sessions per host. The report reads existing files. If its own dependencies are unavailable, run the script from a complete installation with `--root /path/to/affected/project`. A completed report returns 0 even when declarations or evidence are unavailable. Invalid CLI arguments or project roots return 2.

**Installed files.** The diagnostic checks the paths required by its version of the runner, including `framework/project_layout.py` and `framework/runtime/overleaf.py`. In JSON, `runtime.runner_files` and `runtime.receipt_files` separately report `present` or `incomplete`. See `runtime.issues` for individual paths. A missing runner import can prevent every handler from starting. Missing `receipts.py` alone leaves guard decisions intact but prevents recording them. A file marked present passed a static path and readability check. The diagnostic does not start the runner or test its behavior. Use a complete installation of the same version for `--root` when available.

**Project declarations.** Each event is compared with the structured reference in the inspected project’s `framework/distribution/` directory. An exact command, matcher and options are reported as `matches_package`. A different command or matcher remains `custom_or_other`. The report never executes project commands. Explicit project disable flags, absent declarations, and unreadable or invalid files are displayed separately. The inspected files are `.codex/hooks.json` and Claude's project `.claude/settings.json` plus `.claude/settings.local.json` when present. Host trust, global or managed overrides and effective native loading require inspection in the active host.

**Runner evidence.** The shared runner records whether it checked a tool, denied an operation, skipped inapplicable work, or encountered an error. Read the reason alongside the outcome. A guard denial is an observed policy decision. Invalid guard input still returns exit 2. Lint and lifecycle retain their advisory responses. A silent successful lint can mean a file was checked or no eligible file was available; the receipt distinguishes these cases.

Evidence is grouped by host, hashed session identity, current project directory and the project declaration bytes seen when the runner recorded the outcome. Rows from another configuration, project or time window are excluded and counted. The native host may have loaded its settings earlier. A receipt establishes that this runner was invoked; manual invocations and native dispatch share the entrypoint. Confirm native provenance with host event evidence when needed. A missing session ID stays unattributed.

**Event exposure.** SessionStart alone says nothing about whether a matching tool event happened. For a matching package guard, the report compares completed file-tool receipts with earlier guard receipts carrying the same hashed tool-use ID and tool in the same session, configuration and time window. Unpaired completions warrant inspection; the earlier entry might be outside retention or a receipt write might have failed. Without an ID, pairing is unknown. A pre-tool receipt alone cannot establish that the tool completed or that post-tool lint was due. Appearance of an old receipt never counts as confirmation for another session or configuration.

**Storage and limits.** Private, Git-ignored receipts use `.clo-author/state/<host>/diagnostics/`, separate from guard activation and snapshots. Each host retains two segments of up to 128 KiB. Existing diagnostic directories and files must be owner-private. An unsafe store is left for inspection. Bounded locking serializes appends, rotation and reads. Records contain only time, enumerated outcome metadata, and hashes for project, session, declarations and optional tool-use ID. Tool arguments, commands, file targets, denial text and document excerpts are omitted. Storage writes are best effort; a failed write leaves the host response intact. Unreadable or unsafe stores report `unavailable`, malformed rows report `partial`, and missing evidence leaves dispatch unknown. Receipts are local observations with bounded retention. No research or submission gate consumes this report.

## What is checked

- Claude Edit/Write/MultiEdit/NotebookEdit file targets; Codex `apply_patch` add/update/delete/move and multiple-file targets from `tool_input.command`. Malformed known write payloads are rejected.
- Lexical and resolved paths, configured external mirror roots, component containment, and case aliases on case-insensitive volumes. Mirror/raw paths and manuscript result directories/ledger are protected. The default protected basename patterns are `settings.json`, `strategy-memo-*.md`, `referee-report-*.md`, and `quality-score-*.json`; reading them is allowed.
- Common direct shell writes and redirections: copy/move, remove, touch, directory creation, install, links, rsync, permissions, tee, dd, common in-place editing, and a limited set of literal Python writes. Moving a protected source or recursively mutating an ancestor is checked. Read-only source use is allowed.
- An exact standalone invocation of the actual project's `scripts/promote.py` or `scripts/ingest_raw.py` can write only the paths returned by its validated operation descriptor. Shell chains, redirects, active expansions, comments naming a script, and unrelated same-named programs confer no exception. Mirror protection and freeze still apply.
- Recognized direct Git pushes/send-pack to Overleaf URLs or configured Overleaf remotes, and direct pushes from the Overleaf bridge, are denied. Use the separate `scripts/overleaf_sync.py` workflow only after explicit PI approval of the prepared plan. This helper never grants a protected manuscript-write exception. See `framework/overleaf.md` for per-attempt approval, stale-plan checks and the human-authorization boundary. Git aliases and arbitrary upload programs are outside the bounded shell recognizer; the contract still forbids bypassing approval.

The shell recognizer is deliberately bounded. It does **not** evaluate arbitrary programs, variables, command substitutions, glob results, shell functions/aliases, opaque `bash -c` programs, child processes, interactive `write_stdin`, remote programs, concurrent adversarial filesystem replacement, or tools a host does not dispatch through hooks. Hard links and filesystem aliases beyond checked paths also need native controls. Use the sandbox, read-only mounts, and OS permissions for those boundaries. Never present these hooks as a complete filesystem security boundary.

## Session state and compaction

Use the exact host/session identity printed by SessionStart; Codex subagent hooks may carry their parent's hook session ID; its documented SessionEnd event runs only for the main thread, so child teardown does not clear the parent guard. The CLI requires explicit `--session`. If identity is missing, always-on path protection still works, but session guard activation is unavailable.

State lives at `.clo-author/state/<host>/<sha256(session_id)>.json`, is ignored by Git and scaffolding, and is atomically updated under a session-specific lock. Guard activation expires after 24 hours; SessionEnd clears only its session JSON. Lock files remain for safe concurrent access. Corrupt active state is reported rather than treated as disabled protection. Existing `.claude/state/` mirror and Obsidian configuration is preserved; old global guard/snapshot files are not imported or deleted.

Bind only the current task's documents. For a plan or a standalone handoff, supply its project Markdown path. Replace the host and `ACTUAL_ID` with the values from the current hook context.

```sh
python3 scripts/session_guards.py --host codex --session ACTUAL_ID bind-plan quality_reports/plans/my-plan.md
python3 scripts/session_guards.py --host codex --session ACTUAL_ID bind-checkpoint quality_reports/my-handoff.md
```

### Selecting one entry in a shared report

After appending the handoff, supply exactly the bytes of that entry to `bind-checkpoint` on standard input. Include the heading, body and original line endings. Omit the report header, previous entries and surrounding blank lines that belong to other entries. The command reads an existing report. It never appends to it. For example, if the following two lines are the complete saved entry, preview the selection from the project root with

```sh
python3 -B scripts/session_guards.py --host codex --session ACTUAL_ID bind-checkpoint SESSION_REPORT.md --entry-stdin --dry-run <<'ENTRY'
## 2026-12-17 10:00 -- Measurement review
Checked the sample definition. Next, verify missing values in the input.
ENTRY
```

Omit `--dry-run` to bind the saved entry. The preview checks the match without creating session state or locks. A checkpoint workflow preview skips binding entirely. Always use `--entry-stdin` for shared logs. The CLI requires it for `SESSION_REPORT.md` and `research_journal.md`. Use a nonempty UTF-8 entry of up to 1 MiB made up of complete lines. The project file must be regular and free of symbolic and hard links.

Binding searches the specified file once for a unique match. Missing, changed or duplicate text leaves the previous binding and snapshot intact. Check the saved bytes before retrying. `bind-checkpoint off` clears the binding. A successful bind or unbind invalidates the old snapshot. Neither operation changes the plan binding or guard settings.

The session record holds the path, zero-based `start_byte`, exclusive `end_byte` and SHA-256 of the selected bytes. Later appends are safe. PreCompact verifies that range and captures a bounded excerpt. SessionStart verifies the same bytes again before restoring it for the same unexpired host and session with `source=compact|resume`. A changed, missing or unsafe entry, or an older shared-log binding without a range, produces an advisory warning. Verify the intended entry and rebind it. A valid plan can still be restored.

Recovery names both documents and shows the selected range before excerpts. It limits each excerpt to 700 characters and total context to 2,500 characters, marking truncation. It never guesses a log entry or writes host memory.

## Controlled research-file operations

Promotion requires the PI's explicit authorization for the specific result. Skill discovery metadata, an argument named `--reason`, and a passing score are not authorization. After that instruction, run the established CLI directly:

```sh
python3 scripts/promote.py add explorations/study/output/table.tex --as tables/table.tex --script scripts/stata/04_estimate.do --reason 'PI authorized this result'
python3 scripts/promote.py verify --strict
```

For an explicitly PI-authorized correction to attribution of unchanged output, use `python3 scripts/promote.py correct TARGET --source SOURCE --script SCRIPT --reason TEXT`. The only persistent writes are the ledger and its lock. Retain the original row. Check execution evidence separately from file hashes.

Append a new raw input with source registration.


```sh
python3 scripts/ingest_raw.py add /physical/path/input.csv vendor/input.csv --source-id vendor-release --source-url https://example.org/source --origin restricted --description 'Original input' --license 'Project-authorized access'
```

Ingestion requires an existing `data/SOURCES.md`, complete metadata, and a new raw target. Sources must be regular files with physically resolved paths: on macOS use `/private/tmp/input.csv` rather than `/tmp/input.csv`. Existing inputs are never overwritten. Both CLIs reject symlink components, validate destinations and ledger content, preserve private file permissions, and serialize their writers. Normal failures roll back their target change; external replacements are preserved. Two-file target/ledger updates cannot be atomic across process kills or OS crashes: inspect retained recovery backups and verify ledger/hash agreement after interruption.

The manual `lint-scripts.sh` compatibility entrypoints retain the existing R/Python/Julia checks. Automatic post-edit checks use actual event paths, include Stata `.do` files, and produce at most five advisory findings. Lint never executes edited code or blocks task completion for style warnings.

Native contracts checked against [Codex hook documentation](https://learn.chatgpt.com/docs/hooks) and [Claude hook documentation](https://code.claude.com/docs/en/hooks). Runtime behavior still needs host/version-specific smoke evidence.
