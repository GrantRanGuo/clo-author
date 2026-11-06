# Analysis Gotchas

## Scope and evidence

A strategy memo is not required for inspection or cleaning to explicit definitions. For analysis, use the actual reviewed strategy or sufficiently specified user request. Missing consequential choices hold dependent work; they do not prevent independent data checks.

A results summary is required for estimates handed to the writer, not for every code edit. Record actual execution and output paths. A successful run, a formatted table, and a passed independent review are different pieces of evidence.

## Data and execution

- Validate join cardinality, keys, match rates, and unmatched groups or periods. Do not infer success from a generic match-rate cutoff or convert missing/unmatched values to zero.
- Verify `.dta` handoffs for types, date encodings, labels, precision, and missing-value rules. Different languages have different defaults for missing group keys and categorical ordering.
- Discover actual runner capabilities. A named Stata tool in a guide may not be available in the current host; a prepared do-file is not an executed estimate.
- Persist the reusable data, fitted estimates, and outputs needed for audit. Use the consumer's supported format and exploration output paths; do not force R serialization on other languages.
- Guard empty subsets, non-finite quantities, convergence failures, inverse-link boundaries, and floating-point comparisons. Use tolerances chosen for the quantity and report differences rather than silently clipping substantive anomalies.

## Output and replication

Inspect exports: package defaults can introduce table float wrappers or plot titles. Scripts produce bare `tabular` fragments; manuscript captions and notes are added after specific PI-authorized promotion. Export vector PDF for plots and PNG for raster content.

Cross-language agreement requires aligned sample membership, definitions, inference, and tolerances. Check small-sample corrections and optimizer settings when estimates or standard errors differ. An equal sample size does not prove equal observations, and matching estimates do not exclude shared errors.

For R package and language pitfalls, load `framework/skills/analyze/references/r-output.md` only during R work.
