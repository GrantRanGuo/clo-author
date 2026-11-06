# Explanation: <exact project-relative script path>

**Goal/specification:** <source and location, or stated goal; disclose missing specification>
**Evidence context:** <observed run ID/date and source, or static inspection only>
**Prior version:** <record path if used; otherwise none>
**Review:** <performed with report link / pending / unrequested>

## Consequential finding

What does the script produce, and which observed choice or unresolved discrepancy matters most? Distinguish intended code behavior from observed executed output.

## Sample or measurement ledger

| Branch/model | Step and code location | Unit before → after | Count before | Count after | Change/reconciliation | Evidence location and run |
|---|---|---|---|---|---|---|
| <branch> | <restriction, join, aggregation, or estimator> | <rows/entities/etc.> | <observed / NOT INSTRUMENTED> | <observed / NOT INSTRUMENTED> | <exclude, expand, change unit, or unresolved> | <log line/output cell or UNKNOWN> |

Keep separate estimation samples separate. Count differences across units are not drops. Mark sample counts not applicable with a reason for non-sample scripts; use relevant moments, simulation replications, states, or other observed quantities instead. Identify each unreconciled end sample without stopping unrelated explanation work.

## Variable definitions and handoffs

| Research quantity | Code name and location | Construction choice, units, timing | Source/evidence or gap |
|---|---|---|---|
| <quantity> | <variable> | <deflator, trim, tie-break, missingness, etc.> | <location> |

Name the actual artifacts passed between languages/stages, relevant precision/label/missing-value conventions, and whether each handoff is observed or inferred.

## Choices relative to the specification

State the documented choice, code behavior, and any unresolved departure. Do not invent motives or treat an unexplained implementation choice as approved.

## Sensitivities and open questions

Separate sensitivities supported by actual output from those not run. Give a direction or magnitude only when evidence supports it. List missing counts, source/run/version links, and unresolved measurement or reconciliation questions. Report no observed gap when warranted; do not invent one to fill a section.

## Evidence coverage

List declared scripts/helpers, configuration/specification, input or provenance records, logs and outputs. Explain excluded/unavailable dependencies and run-link limitations. The accompanying record captures these files at explanation time, not proof of the versions used in the original run. Every material gap also belongs in the record's `unknowns`.
