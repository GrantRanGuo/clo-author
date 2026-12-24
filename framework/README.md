# Framework source and generated adapters

Edit shared research guidance here, then run:

```bash
python3 scripts/sync_adapters.py --check
python3 scripts/sync_adapters.py --write
```

`--write` updates only unchanged managed exports or new targets. Modified native files are customization conflicts and remain untouched; reconcile them into the canonical source before regenerating. Do not bypass a conflict by deleting a custom file or editing recorded hashes. Initial migration uses a captured baseline through `--bootstrap`; ordinary use does not.

| Editable source | Native view |
|---|---|
| `PROJECT.md`, contract, entrypoint templates | `CLAUDE.md`, `AGENTS.md` |
| `manifest.json` skill metadata and `skills/<name>/workflow.md` / resources | `.claude/skills/<name>/`, `.agents/skills/<name>/` |
| `manifest.json` role metadata and `agents/<name>.md` | `.claude/agents/<name>.md`, `.codex/agents/clo-<name>.toml` |
| `rules/*.md` including path frontmatter | `.claude/rules/*.md`; Codex loads shared rules explicitly |
| `references/*.md` | `.claude/references/*.md` compatibility views |

`generated-manifest.json` records the source and digest of each managed export. It is machine-maintained. `manifest.json` contains the declared skill/role set and host-specific metadata, declaring Claude capabilities and model inheritance while omitting unsupported Codex skill fields.

Domain/voice profiles in `references/` and facts in `PROJECT.md` are project customizations. They are never overwritten by the renderer. Native custom edits are detected, not discarded. Local settings, hooks, state, credentials, research outputs, and unrelated user files are outside renderer ownership. Versioned upstream upgrades use `scripts/upgrade_project.py`; see `distribution/README.md` for staged comparisons, reviewed hashes, backups, rollback, and supported baseline formats.

Authorization is defined in `CONTRACT.md`, role dependencies in `rules/permissions.md`, and thresholds/statuses/weights in `rules/quality.md`. Skills refine the requested task; they do not add duplicate approvals. Review execution and isolation use `skills/review/references/review-contract.md`. Hook implementation and native verification are recorded separately in the Step 2 implementation report.

Codex's external-agent importer can also read `.claude/agents/` and create
unprefixed native roles, independently of this renderer. Maintain this migrated
project through its canonical sources and keep its project setup out of later
Claude imports. When unexpected copies appear, use the native import history and
file hashes to establish ownership before recovery; preserve custom content.
Automatic import preferences belong to the user and may affect other projects.

## Standalone referee calculation

Run `python3 -B -m framework.referee_scoring` from the project root and supply
one JSON object on standard input. The calculator reads only the structured
input and the [rubric registry](referee_rubrics.json). It leaves the original
review intact. The following reduced-form review yields **12.25** with a
warning about the reported 14.

```json
{
  "rubric_version": 1,
  "rubric": "methods/reduced-form",
  "status": "final",
  "reported": 14,
  "dimensions": [
    {"id": "identification", "score": 5},
    {"id": "estimation", "score": 15},
    {"id": "inference", "score": 5},
    {"id": "robustness", "score": 5},
    {"id": "replication", "score": 100}
  ]
}
```

Use the five IDs from the selected rubric in any order. Supply a numeric
`weight` in percentage points for every row or omit all weights. Supplied
weights must match the registry. Both `reported` and `subtotal` are optional.
Use `final` for a complete review, `failed` for a known blocker, or
`provisional`, `stale` or `pending` as appropriate. An optional `--minimum 80`
checks an individual floor. The full submission threshold applies separately
to the project aggregate under [the quality policy](rules/quality.md).

The JSON result retains each contribution and any differences as exact decimal
strings. Ordinary whole-number rounding includes either direction at a tie.
Warnings appear in the result and on standard error. A change in the advisory
band or across the supplied floor requires reconciliation even for rounding.
Ambiguous inputs also require reconciliation. Correct the source evidence
and calculate again. A confirmed failure still blocks.

`calculated_score` is diagnostic. `score` is available only for a final,
unambiguous calculation with no unresolved consequential discrepancy or
failed minimum. The command exits 0 when `score` is available and 1 when it
is withheld. Neither an advisory band nor a successful calculation establishes
editorial acceptance or readiness. Report parsing and evidence verification
remain separate.

## Referee scores in generated reports

Run `python3 -B scripts/generate_html_report.py peer-review` with the paths
of the selected reports for one revision. The normal project dashboard
command, `python3 -B scripts/generate_dashboard.py`, shows each referee file
separately in History. Both views use [the shared reader](referee_reports.py).
They preserve source files. Neither view infers a decision from a referee
recommendation or uses an average to evaluate a paper.

For [current reports](skills/review/templates/peer-review-v1.md) the reader
checks the declared assignment and format using the coordinator's validator.
The actual assignment, source currency, coverage and independence still
require verification. A difference is the printed value minus the calculation.
Corrections within a band show a warning. A boundary change or ambiguous
input requires reconciliation. A documented blocker can coexist with a
completed review and a reasoned editorial decision.

Historical reports retain their printed values. When the rubric and named
rows are clear, the reader reconstructs the arithmetic from three- or
four-column tables and supported older layouts. It labels inferred weights
and keeps legacy calculations diagnostic. See the original when a field is
missing or the reported revisions cannot be matched.

In each page's embedded JSON, `referee_scores` is keyed by role in the peer
report and by project-relative file in the dashboard. Use its exact decimal
strings. `score` is null when withheld and `calculated_score` is diagnostic.
The older numeric fields may be null where precision would be lost. For
headline-only archives they can retain unverified printed values and the
historical mean for compatibility.

## Readiness checks

Use [the readiness record](../templates/quality-report.md) and run the
[quality gate command](rules/quality.md#checking-referee-evidence-and-readiness)
after verification. The CLI, dashboard and quality detail page use the
[same assessment](quality_gate.py). Each applicable referee row cites one
saved project-relative Markdown file under `quality_reports/`. Use the
SHA-256 values from the selected editorial handoff. Do not refresh a hash
merely to clear a mismatch.

Read the top-level `result` in the CLI, `gate_result` in the dashboard or
`result` in the detail page. The command also checks the requested gate,
revision, paper type and round against the current assignment. Exit 0 means
the requested check passed, 1 means readiness was withheld, and 2 indicates
invalid command usage. HTML generation can succeed for a blocked record.
In the embedded `review_record`, `result` describes the recorded decision.
`assessment` gives the recalculation for that recorded revision, warnings
and reconciliation flag. Each referee component retains the original row
and a `referee` check with the source audit when available. A diagnostic
aggregate cannot clear a hold. Recheck the current files before relying on a
prior result. Other review evidence and the substantive currency of the
manuscript remain independent checks.
