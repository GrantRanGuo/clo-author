# Claim-Source Map — [Project Name]

Use `quality_reports/claim_source_map_{project}.md` for INV-22. Record the actual producer, revision and date. The writer-critic checks the map independently and reports findings in the review. The producer or coordinator can reference that report here. A role assignment never establishes verification.

- Prepared by [actual producer, date and manuscript revision]
- Independent verification pending
- Reviewer and evidence [leave blank until checked, then cite the reviewer, report, scope, revision, status and date]

Keep prior reviews tied to their revisions. Mark changed entries pending until checked again.

---

## Map

| Claim | Manuscript location | Source and locator | Output locator | Promotion record |
|-------|---------------------|--------------------|----------------|------------------|
| [Project finding, e.g., "4.2 pp increase"] | [results.tex:L23] | [scripts/stata/09_estimation.do:L142] | [main_results.tex:col3] | [Configured target, active ledger row, artifact hash and producer hash when recorded] |
| [Magnitude from prior literature, if used] | [intro.tex:L18] | [Verified citation key and source page/table] | [Source estimate and units] | [N/A for prior literature] |

---

## Headline findings across the paper and talk

Use this section only for project findings the PI selects for tracking or central numerical results that appear more than once, including once in the paper and once in a talk. A central result answers the main research question or carries the abstract, conclusion or key results slide. Repetition alone does not make a control, sample count or robustness check a headline. Keep the ordinary map above for all manuscript numbers, including cited literature.

Give each selected finding a stable ID in the Claim cell above. Reuse the same ID here. A different outcome, contrast, sample, weighting or model needs a separate entry. Preserve prior revisions and review records. Use equivalent fields in an existing project map when available.

| ID and source revision | Outcome, direction and reference group | Model, sample, weights or run ID | Source file, row, column and native unit | Full-precision result or available precision | Rounding rule |
|---|---|---|---|---|---|
| [ID, revision] | [quantity and comparison] | [specification] | [exact cell or figure data] | [link to saved value] | [producer's convention] |

| ID | Artifact revision and location | Unit and conversion | Decimal places | Expected from source | As displayed | Finding |
|---|---|---|---:|---|---|---|
| [ID] | [file and line, panel and cell, or slide and element] | [scale] | [digits] | [formatted value] | [observed value] | [status and evidence] |

1. Search the current materials in scope for each selected finding, including other wording and units. Add one row per appearance in prose, exhibits and available slides, including backups. Record any coverage gaps. A paper alone needs no deck.
2. Match the promoted artifact and its originating copy to the active ledger hash. Check the producer hash when recorded and disclose missing provenance. Separately link the full-precision value to the same run and revision using saved evidence. A table hash alone cannot verify a separate estimates file.
3. Inspect the cited row, column, sign, comparison group and labels in the source and rendered artifact. Distinguish a percentage-point difference from a relative percent change.
4. Convert the original value to each display unit, then round once using the stated rule. Never round an already rounded display to supply another. For example, under half-up rounding a proportion difference of 0.3449 gives 0.345 at three decimals, 0.34 at two and 34.49 percentage points.
5. Flag conflicting appearances for review. If only a rounded source is available, disclose its precision and leave any comparison it cannot uniquely determine pending, even at fewer decimal places. Keep missing locators, stale evidence and unverified conversions pending. Distinguish source inspection, an actual rerun and independent recalculation. Cite what was checked and leave unperformed steps explicit.

When an appearance moves, changes or disappears, update or retire its location in the current revision. Mark the affected checks pending, including all linked appearances if the source changes. Retain earlier review records. Record the actual independent reviewer, scope, date and evidence above when available. This section uses the existing review and promotion rules.

---

## Verification Status

- [ ] All numerical claims in manuscript have entries
- [ ] Project source scripts and output artifacts exist at listed paths
- [ ] Project finding artifacts have active promotion entries and matching hashes
- [ ] Literature claims have verified source locators
- [ ] Numbers match between manuscript text and source output
- [ ] Entries correspond to the current source/output versions; timestamps alone are not proof of freshness
