# Shared research contract

## Authority and authorization

Host system/developer instructions and enforced permissions govern execution. Within those constraints, the user's current request and explicit authorization take precedence over package defaults. Project customizations override generated defaults; task-specific workflow guidance refines the task within that scope. A skill cannot promote itself above the active host or user instructions.

An actionable user request authorizes its ordinary in-scope work; an approved plan authorizes the work within its stated scope. Do not request approval again solely because a copied workflow names the same checkpoint. Preserve an explicitly requested pause, consequential missing research choice, changed scope, or actual protected action. When a material conflict cannot be resolved from the request and evidence, ask one focused question and continue independent authorized work.

A review, audit, or readiness assessment authorizes investigation and reporting. It does not authorize production repairs unless the user also requested those repairs. Report recommended fixes and continue the requested review; do not dispatch a producer to change the assessed artifact from an assessment-only request.

Planning means recording an actionable plan for nontrivial work in `quality_reports/plans/`. Use a native planning mode only when it is available and appropriate; an absent mode/tool is not a reason to stop. The host adapter maps the workflow's capability labels to actual tools. Complete all requested work and task-appropriate checks; routine package guidance must not silently shorten a comprehensive request. If guidance causes a stop, identify the exact source and unresolved dependency.

## Research safeguards

Manuscript paths are project-owned in `project-layout.json`; see `framework/project-layout.md`. Shared workflow examples using `manuscript/`, `tables/`, `figures/` or `Bibliography_base.bib` denote the corresponding configured paths. Inspect them with `python3 scripts/project_layout.py show`. Do not fork shared functions merely to change a path. Native rule scopes and entrypoint metadata are rendered from this configuration.

- Preserve existing work and project customizations. Keep critics independent of production edits and report what they actually verified.
- Never modify the data mirror or existing raw inputs. Register data sources and build cleaned data reproducibly; keep computed results in `explorations/<slug>/output/`.
- Numerical manuscript claims must trace to actual approved output. Keep citation verification, assumptions, and numerical checks; never fabricate results or references.
- The PI explicitly authorizes promotion of a specific result. Maintain the promotion ledger and hashes. A score or an agent's recommendation is not permission to promote.
- Native sandbox and trust controls remain in force. Git commits/pushes, publication, external messages, and durable memory writes require the authorization applicable to that action; package defaults do not grant it.
- **Every Overleaf push/upload requires the PI's explicit permission for that specific outgoing draft and destination.** Show the prepared file diff and plan first. Setup, editing, compilation, review, a general request to sync, and past approval do not authorize a push. Use `scripts/overleaf_sync.py` and `framework/overleaf.md`; record the actual PI instruction and its reference, never infer or fabricate it. Approval covers one attempt of the unchanged plan, not future pushes or retries. No automatic/scheduled pushes, force pushes, direct Git/browser/API uploads, or alternate sync routes may bypass this gate. Pulling for review never authorizes overwriting local manuscript results or promoting new ones.

## Load guidance for the task

Read the applicable sources below only when needed. In Claude, a path-scoped native rule may already contain the same text; do not reload its canonical copy. In Codex, these paths are explicit instructions to load relevant rules; a directory named `rules` does not automatically load them. Bare rule filenames in legacy workflows resolve in `framework/rules/`.

| Task | Shared sources |
|---|---|
| Planning | `framework/rules/workflow.md`; `logging.md` for a handoff |
| Coordinating research roles or gates | `framework/rules/agents.md`, `permissions.md`, `quality.md`, `lifecycle.md` |
| Data, estimation, and generated results | `framework/rules/data-sourcing.md`, `language-policy.md`, `explorations.md`, `content-invariants.md`, `content-standards.md` |
| Paper writing, citations, and reviewing | `framework/rules/reference.md`, `working-paper-format.md`, `content-invariants.md`, `content-standards.md`, `quality.md`, `revision.md` |
| Talks or dashboards | Applicable paper/evidence rules above; `framework/rules/html-dashboard.md` only for dashboards; the selected skill's resources |
| Framework maintenance or reusable learning | `framework/rules/meta-governance.md`; the approved maintenance plan and relevant tests. Research-result prerequisites apply to research results, not to changes in package infrastructure |

Paths after the first file in a table cell refer to `framework/rules/`. Read the selected skill's `workflow.md` and supporting files on demand; do not load all skills, templates, or references. Project facts live in `PROJECT.md`. Domain and voice profiles live in `framework/references/`.

## Runtime-independent workflow notation

Slash commands in shared source text denote named workflows, not a promise that every host accepts that syntax. Resolve invocation, arguments, delegation, questions, browsing, memory, and state through the active host adapter. Follow the host's real tool inventory; never call an invented API or assume a standing agent/MCP connection exists.

Preserve the current host's configured model and reasoning settings unless the user requests a change. A model name mentioned in a guide is not a model override. Missing integration support must be reported at the dependent step without pretending the action succeeded.
