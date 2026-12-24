# Framework checks

These are framework-authoring and CI checks. The test dependencies and this
directory are not copied into scaffolded research projects. Runtime utilities
continue to use only the Python standard library.

From the repository root, use an isolated environment:

```sh
python3 -m venv /path/to/temporary/venv
. /path/to/temporary/venv/bin/activate
python -m pip install -r tests/requirements.txt
python scripts/sync_adapters.py --check
python -m unittest discover -s tests -v
```

Activation puts the environment first in PATH so scaffold and hook subprocesses
that invoke `python3` use the same interpreter as the parent test run.

The suite exercises both host exports, hooks, protection/state behavior,
scaffolding, first-time adoption, legacy migration, instruction-block preservation,
successive upgrades, rollback/retry, relocation, and dashboard metadata in
disposable directories. YAML is parsed with PyYAML; TOML uses `tomllib` on Python
3.11+ and `tomli` on older versions. These parser checks establish serialization
and package invariants; they do not establish native host discovery, trusted hook
dispatch, model behavior, or the availability of research integrations.

Python 3.9 is the package compatibility floor. Use a maintained Python release
for new environments. The commands above exercise the checkout on the local
operating system. Hosted CI results require a separate hosted run.

`test_talk_examples.py` renders the bundled examples in temporary directories.
It uses Quarto for RevealJS and latexmk, XeLaTeX, Beamer, kpsewhich and pdftotext
for PDF checks. The citation examples additionally use biblatex and Biber.
An unavailable dependency leaves the corresponding build pending as a reported
skip. Check the skip list before claiming coverage of both engines. These tests
inspect output files and resource links. Visual review and rehearsal are separate.

`test_project_installation.py` exercises the unified installer. The fixtures under
`fixtures/` retain exact hashes and provenance: four original Claude-era guidance
files are treated as data, and the captured schema-2 runtime tests format migration
and old-tool refusal. These are representative compatibility fixtures, not a
claim that every historical fork or native host has been tested.

Use generic project names, bibliography filenames and synthetic content in new fixtures. Preserve alternate layouts, capitalization, spaces and nested-path coverage without copying a real research project's identity or data. Historical compatibility fixtures remain hash-checked evidence and are not rewritten to change their provenance.

`test_scaffold_templates.py` checks that only explicit curated templates seed new projects, local research/history/state stay out of the payload, unsafe mappings and missing templates fail closed, and template changes invalidate staged creation. It also checks historical path-only manifest support. Project-specific migration reports belong in the separate non-distributed history area, indexed by `quality_reports/PROJECT_HISTORY.md`.

## Reviewer calibration during development

`python3 -m unittest discover -s tests -p test_reviewer_calibration.py -v` checks
five synthetic loan variants against arithmetic computed from the source literals
and captured command results. It runs neither the scripts nor any reviewers.

For an optional fresh round, run `python3 tests/test_reviewer_calibration.py --case birch`
once per name (`aspen`, `birch`, `cedar`, `laurel`, `maple`). Give only that command’s
output to a fresh coder-critic for each case. Withhold the files, other variants,
answer key and earlier decisions. Record the reviewer instructions, actual
assignments, returns and isolation limits separately.

Have an independent reader adjudicate one CSV per round with header
`case,loans,portfolio,spread` and one row per name. Use `PASS`, `DEFECT` or
`PENDING`. Credit a planted defect only with a correct numerical diagnosis and
require an explicit reason to leave a missing input pending. Use `UNSUPPORTED`
for an omitted check or an unsubstantiated answer that would earn credit.
Preserve false allegations as `DEFECT` and unwarranted clearances as `PASS`.

`python3 tests/test_reviewer_calibration.py --tally round.csv` compares those
decisions with arithmetic. Each pair counts cases meeting the criterion and total
eligible cases. Multiple false allegations on a clean case count once. Handling
missing evidence requires completing both unaffected checks. Incomplete rounds
are rejected. Keep repeats separate. These variants of one script cannot establish
general reviewer reliability.
