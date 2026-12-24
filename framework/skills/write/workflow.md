# Write

Draft paper sections, clean up existing prose, or extract a personal style guide using the Writer role. Resolve invocation and delegation through the active host adapter; `framework/rules/permissions.md` defines the role's dependencies.

**Input:** `$ARGUMENTS` — a section (`intro`, `data`, `strategy`, `model`, `results`, `conclusion`, `abstract`, `full`), `humanize [file]`, or `style-guide [paper-dir]`. Infer the target from the request and current artifact when clear; ask only if the missing target changes the work.

## Draft a Section or Full Paper

### 1. Load the Relevant Context

Read the target section and enough surrounding prose to preserve its argument and notation. Load the applicable strategy/specification, bibliography entries, domain profile, and any populated personal style guide. Do not read all plans, literature reports, or promoted outputs merely because they exist.

Follow the user's directions, applicable project and venue requirements and any populated voice guide. Preserve the existing manuscript's voice when extending it. For unspecified prose, use the Journal of Finance default in `framework/rules/content-standards.md`. If the guide is absent or a template, state the fallback briefly and continue. Exact voice calibration is a prerequisite only when the user explicitly requires it.

Identify the paper type from the strategy or draft: reduced-form, structural, theory + empirics, or descriptive/measurement. Use the relevant parts of `templates/section-templates.md` and `templates/paragraph-moves.md`; do not force a causal design onto a descriptive paper.

### 2. Check Prerequisites for the Claims Being Written

| Work | Required evidence |
|---|---|
| Introduction, literature positioning, data, strategy, or model exposition | Supported source material and the relevant research choices; empirical finding previews need the same evidence as Results |
| Project numerical findings anywhere in the manuscript | Actual approved output, an active promotion ledger entry for the cited artifact, and claim-source traceability; inspect the relevant output and ledger/hash evidence |
| Results or conclusion based on findings | The promoted evidence needed for those specific findings; a table-only result does not also require a figure |
| Theory-only exposition or conclusion | The stated assumptions and supported formal results; empirical outputs are required only for empirical claims |
| `humanize [file]` | The existing text; preserve claims, numbers, citations, assumptions, and appropriate uncertainty |

Run `python3 scripts/promote.py list` when using project result artifacts. Do not infer promotion authorization or insert exploration results directly into the manuscript. A strategy memo's predicted outcome is not an observed finding.

If required evidence is missing, identify the affected claims and leave them explicitly pending. Continue authorized sections or prose edits that do not depend on it. A requested skeleton may use clearly labeled placeholders, but is not a completed Results section. Never invent findings, references, or support for a claim.

### 3. Draft Within the Authorized Scope

Pass the Writer the target, applicable paper type, source artifacts, and any user checkpoint. A request for `full` authorizes the full draft within its stated scope: use `templates/drafting-gates.md` to organize progress, with pauses only where the user requested one or a material research decision is unresolved. Do not add a new approval gate after each section.

Keep approved design choices intact. If a necessary choice would change the estimand, sample, specification, or interpretation, surface that dependency and continue independent work. Draft an abstract from supported material in the paper; do not require every other section to be finished first when sufficient evidence already exists.

### 4. Check and Review the Affected Artifact

Run the cleanup pass in `templates/cleanup-patterns.md` without removing scientifically necessary hedging or changing meaning. Check the affected argument, notation, citation keys and source support. Update `quality_reports/claim_source_map_{project}.md` or its recorded project equivalent for affected numerical claims using `templates/claim-source-map.md`.

For selected headline findings, use the template's additional rows in that same map. Check each in-scope appearance against the approved source at its own units and precision. Report conflicts in other artifacts without editing them outside the requested scope.

Use `python3 scripts/project_layout.py show` to resolve the manuscript and bibliography. When a build checks the change, run `python3 scripts/project_layout.py compile` with the project configuration. Reuse a current successful build for unchanged source; disclose unavailable build dependencies instead of treating the check as passed. Plain-text cleanup does not require a full research pipeline.

Meaningful manuscript drafting receives independent writer-critic review according to `framework/rules/permissions.md`; thresholds and pending/failed/N/A handling are in `framework/rules/quality.md`. A writer's self-check is not an independent score.

Present the draft with remaining evidence or decision dependencies. Report which checks actually ran. Missing optional voice calibration is a stated default, not a blocked item.

## Extract a Personal Style Guide

`/write style-guide [paper-dir]` extracts observed voice from the user's prior papers into `framework/references/personal-style-guide.md`. If no directory is supplied, inspect `reference/own-work/` in the current project. Do not redirect work to another checkout or write outside the authorized project.

Read `templates/style-extraction-protocol.md` for corpus sampling, measurements, evidence, and self-citation checks. One paper supports a provisional profile with an explicit limitation; an empty or unreadable corpus blocks extraction, not unrelated drafting. Preserve an existing project customization unless replacing it is part of the request. Present the resulting profile; require a separate activation checkpoint only if the user requested it.

## Cleanup Only

`/write humanize [file]` uses `templates/cleanup-patterns.md` to identify wording that obscures meaning or disrupts the author’s voice. Preserve content and appropriate domain language. Load the surrounding prose and populated voice guide only as needed. Do not turn cleanup into new results, literature collection, or strategy redesign.

## Resources

| Resource | Load when |
|---|---|
| `templates/section-templates.md`, `templates/paragraph-moves.md` | Drafting the selected section; length ranges are defaults subject to the user's request and journal requirements |
| `templates/cleanup-patterns.md` | Prose cleanup after drafting or in humanize mode |
| `templates/style-extraction-protocol.md` | Extracting a style guide |
| `templates/drafting-gates.md` | Organizing a full draft or honoring requested checkpoints |
| `templates/claim-source-map.md` | Adding or changing numerical claims |
| `references/notation-protocol.md` | Writing or checking notation |
| `gotchas.md` | Diagnosing a matching writing failure |

Use the project’s citation commands and bibliography configuration. Verify citation keys and source support. Use `framework/rules/working-paper-format.md` for unspecified details. Follow `framework/rules/content-invariants.md` for manuscript evidence and formatting safeguards.
