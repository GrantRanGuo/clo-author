# Claude Code adapter

Claude loads `CLAUDE.md`, its native `.claude/rules/` rules, `.claude/skills/`, and `.claude/agents/`. These are generated views of the shared framework. Use Claude's native path-scoped rule loading and the generated capability metadata. Models inherit the host configuration. Read canonical supporting resources only when the selected task requires them, and do not reload a rule already present in context.

## Capabilities

| Workflow capability | Claude implementation |
|---|---|
| Invoke a skill; resolve arguments | `/name` using `.claude/skills/name/SKILL.md`; native `$ARGUMENTS` expansion or the explicit user request |
| Read, search, edit, execute | The active Read/Grep/Glob/Edit/Write/Bash tools; use only currently available tools |
| Plan or ask | Native plan/question tools when available; otherwise a saved plan and a concise user question. An already approved scope does not need to be approved again |
| Delegate or review | The installed local role with the name in `framework/manifest.json`. Use the active Agent/Task interface; verify the role exists, provide bounded ownership, and retain creator/critic separation |
| Browse or use integrations | Active search/fetch tools and confirmed MCP connections. A standing-agent request requires a real reachable target and authorization; otherwise record the request locally |

## Memory and state

Use Claude's actual memory instructions and resolved memory location. The package does not hardcode a memory root, force index edits, or override host memory restrictions. Project logs remain ordinary project files. An optional external vault is used only when configured, connected, and authorized.

Project hooks use the shared `framework/runtime/` implementation. Read `framework/runtime/README.md` for enabled/trusted hook setup, coverage limits, and actual-session state. Native settings and machine-local `.claude/state/` configuration are preserved outside the guidance renderer. Session guards use `.clo-author/state/`; a saved configuration or parser fixture alone does not prove actual host enforcement.

## Role fallback

If a local role is not discoverable, inspect its canonical body at `framework/agents/<name>.md` and the registry requirements. If delegation is available, supply that body explicitly to a generic child with the same bounded role; disclose the fallback. If independent review cannot be performed, report it as unavailable and do not manufacture an independent score.

## Tool access and review execution

The coder, coder-critic, and verifier omit a static native tool allowlist so they can inherit configured MCP tools such as Stata, whose names vary by installation. Other reviewers expose file inspection, report writing, temporary execution, and source lookup as needed. These capability declarations do not bypass native permissions or authorize production edits, external messages, or result promotion. Review write ownership comes from the review contract, not an operating-system read-only sandbox.

Discover actual tools before using an integration. If a needed tool is unavailable inside a child, return the blocked step to the coordinating session to use an authorized available capability, or mark it pending. Do not silently substitute a different estimator or claim execution. If nested delegation is unavailable, the parent dispatches the editor's requested referees and returns their independent reports.
