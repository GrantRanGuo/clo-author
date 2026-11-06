# Codex adapter

Codex reads `AGENTS.md`, discovers skills in `.agents/skills/`, and discovers native role definitions in `.codex/agents/`. There is no `.Codex/rules/` or `.Codex/references/` dependency. Load the relevant shared rules through the contract's routing table, then the selected skill's resources. Do not load every exported and canonical copy.

## Capabilities

| Workflow capability | Codex implementation |
|---|---|
| Invoke a skill; resolve arguments | `$name` or explicitly request the named skill. Arguments come from the user's request; `$ARGUMENTS` in an inherited excerpt is a notation, not an environment variable |
| Read, search, edit, execute | Available file tools or shell commands (`rg` for search); `apply_patch` for edits and `exec_command` for shell when exposed. Tools may be called through the host's tool orchestrator rather than directly |
| Plan or ask | Use the available plan/checklist tool, or a plan file when absent. Only the host can change collaboration mode. Use an available question tool or a concise question; do not require `EnterPlanMode` or `AskUserQuestion` |
| Delegate or review | Use the actual collaboration API with `clo-<role>` for names in `framework/manifest.json`, for example `clo-coder`. Check discovery first; generic `coder` can mean a different installed agent. Do not create user-owned sidebar tasks as internal subagents |
| Browse or use integrations | Available web/search and MCP tools. Map legacy WebSearch/WebFetch labels by capability; verify an integration or standing task before using it. External messages require prior authorization |

Only delegate when the user or applicable project/skill instructions authorize it. Each child owns a bounded artifact or independent review, knows others share the workspace, and preserves other work. Use the same configured model/effort by default. Native role files omit model overrides so they inherit the active configuration.

## Role fallback and review independence

If `clo-<role>` is absent from the callable inventory, read `framework/agents/<role>.md` and pass that contract explicitly to a generic child when delegation is available. Do not substitute a similarly named global specialist. If delegation is unavailable, continue work that does not require independent review and report the review as unavailable; never self-certify an independent score.

A blind review receives the raw artifacts, applicable rules and task, without the creator's verdict or previous review. Use fresh child context when the host supports it. When context isolation cannot be achieved, disclose that limit rather than claiming blindness. A remediation check may receive the prior issue list.

## Memory, state, and protection

Use the host's current memory instructions and real capabilities. Do not construct a `~/.Codex/projects/...` location, write durable memory without the required user request, or assume Claude's memory/index format. Project checkpoints may still save authorized local logs when durable memory is unavailable.

`promote` retains explicit-only invocation through native `agents/openai.yaml`. This metadata is a discovery preference, not an authorization barrier: promotion still requires the PI's explicit instruction for the specific result.

Project hooks use the shared `framework/runtime/` implementation. Read `framework/runtime/README.md` when using freeze/careful, changing hooks, or diagnosing enforcement. Hooks must be enabled and trusted in the actual host before claiming protection; parser fixtures alone are insufficient. Keep native sandbox/trust controls. Session guard state uses actual hook identity under `.clo-author/state/`; existing mirror/Obsidian configuration stays in `.claude/state/`. No `.Codex/state/` store is used.
