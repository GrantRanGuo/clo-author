# Analysis Input Record

Use this record for new or materially changed analysis. It may be a section of the plan or results summary; it is not a separate approval checkpoint. For inspection, cleaning to an existing definition, or a bounded repair, retain only fields relevant to that task.

## Task and source of specification

- **Requested scope:** [inspection / cleaning / estimation / repair / replication]
- **Specification:** [strategy memo and applicable review, explicit user specification, or existing script/version]
- **Paper type, when relevant:** [reduced-form / structural / theory+empirics / descriptive]
- **Languages and runners:** [Python preparation; Stata estimation; any justified supplemental language; actually available tools]
- **Applicable standards:** [only sources loaded for this task]

## Research choices, when needed

- **Question and estimand:** [from the specification]
- **Identification or measurement design:** [from the specification]
- **Sample and timing:** [population, restrictions, unit of observation, as-of conventions]
- **Estimator and inference:** [estimator, fixed effects, clustering or uncertainty method]
- **Required diagnostics and robustness:** [from the specification]
- **Estimation history, if applicable:** [required specification IDs, timing relative to seeing outcomes, planned comparisons, independent dispatch log and how each attempt will be captured]

## Variable mapping and data

| Paper symbol or concept | Code name | Definition, units, and timing | Source |
|---|---|---|---|
| [concept] | [name] | [construction] | [registered file/field] |

- **Inputs:** [paths and provenance]
- **Observed dimensions and keys:** [verified values, or pending inspection]
- **Missingness and joins:** [known handling and validation checks]
- **Missing inputs:** [affected work and available independent work]

## Output and validation plan

- **Scripts and run order:** [paths]
- **New Stata estimates** — [model and attempt IDs, log and `.ster` paths, live sample keys, result files and column or row mapping]
- **Reusable data:** [`data/cleaned/` outputs, if any]
- **Computed results:** [`explorations/<slug>/output/`; project output organization]
- **Checks:** [appropriate execution, numerical, schema, and output checks]
- **Required review:** [from `framework/rules/quality.md` and `permissions.md`]
- **Pending decisions:** [consequential missing choices; no invented assumptions]
- **Routine assumptions:** [reversible implementation choices and reasons]

A missing strategy memo is not itself a blocker when the user or existing approved specification supplies the necessary choices. Missing consequential inputs keep only the dependent work pending; continue authorized independent work. Do not fill result fields with placeholders that could be mistaken for observed values. Update the naming map when an authorized change affects definitions, and carry it through to scripts and the results summary.
