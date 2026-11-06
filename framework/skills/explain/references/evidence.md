# Evidence capture and bounded freshness

Read this when saving or checking an explanation record. `scripts/explainer_status.py` is a standard-library Python 3.9+ helper. It never discovers dependencies, executes research code, modifies inputs, or authenticates run provenance.

## Save a new version

Save the draft at a new path under `quality_reports/explainers/`, checking for collisions first. All CLI file paths are normalized project-relative paths; run from the project root or put `--root /path/to/project` **before** the subcommand. Spaces require shell quoting.

```sh
python3 scripts/explainer_status.py capture \
  --script scripts/stata/main.do \
  --explanation quality_reports/explainers/main-draft-20261106-01.md \
  --evidence helper=scripts/stata/common.do \
  --evidence specification=quality_reports/strategy/design.md \
  --evidence log=explorations/baseline/output/run.log \
  --evidence output=explorations/baseline/output/tables/models.csv \
  --evidence provenance=data/docs/input-provenance.json \
  --run-context 'run-20261105; link to current script version unverified' \
  --unknown 'Input bytes were not rehashed; only their provenance record was inspected.' \
  --unknown 'The log does not identify the script version used in this run.' \
  --json
```

Declare only the files used for the explanation. Supported roles are `helper`, `input`, `config`, `specification`, `log`, `output`, `provenance`, and `other`; script and copied explanation are added automatically. Repeat `--evidence ROLE=PATH` and `--unknown TEXT` as needed. A file can appear once; choose its primary role. Do not hash a large raw dataset just to fill a record: use available provenance and explicitly disclose that the underlying input is unchecked. Symlinked/external inputs cannot be read through this helper; reference a local provenance artifact and retain that coverage gap.

`--run-context` is a label supplied by the caller, not a verified fact. Use an observed run identifier with its supporting source, or state “static inspection only; no execution verified.” If omitted, the helper adds an unknown. Unknown dependency or count coverage must be stated by the author; the helper cannot infer it from code. Missing declared evidence is retained with a null hash and leads to `INCOMPLETE`; missing script/draft or unsafe paths are errors.

Each capture creates a new directory under `quality_reports/explainers/<script-name>-<path-digest>/<UTC-time>-<unique-id>/` containing `explanation.md` and `evidence.json`. The full project-relative script path is the identity; different paths with identical names or code cannot share a record. Previous versions are never replaced. The record stores full SHA-256 hashes and byte sizes for the copied explanation, script, and declared evidence. It does not retain copies of the research inputs or outputs.

## Check only this record

```sh
python3 scripts/explainer_status.py check \
  quality_reports/explainers/<identity>/<version>/evidence.json \
  --script scripts/stata/main.do --json
```

Use the exact record path returned by capture. The required script argument prevents accidental reuse for a different target. A project can move: paths are relative. Hashing is byte-exact, including whitespace and line endings. Changing a helper, specification, input, output, or explanation is detected only if it was recorded. A missing dependency later appearing remains `UNRECORDED` until a new capture; it cannot retroactively supply the earlier evidence.

| Status | Meaning |
|---|---|
| `UNCHANGED` | All recorded files still have the captured bytes; no declared unknowns. Undeclared dependencies, original execution, claim correctness, and completeness remain unverified. |
| `STALE` | At least one recorded file changed. Also inspect `incomplete`, artifact states, and unknowns. |
| `INCOMPLETE` | No detected byte change, but a file is missing/unavailable/unrecorded, supporting evidence/run context is absent, or an unknown was declared. |

Completed advisory checks return 0, including `STALE` and `INCOMPLETE`. Invalid CLI/JSON, an invalid identity/schema, or failure to read the record returns 2. Exit 0 is not a pass. `check` writes nothing; `capture` creates only its new report version. Status is not proof of successful execution, data validity, a complete dependency graph, scientific correctness, or author understanding. Records are ordinary local JSON, not tamper-proof attestations. No pipeline, quiz, or submission gate consumes them.
