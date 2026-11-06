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

`test_project_installation.py` exercises the unified installer. The fixtures under
`fixtures/` retain exact hashes and provenance: four original Claude-era guidance
files are treated as data, and the captured schema-2 runtime tests format migration
and old-tool refusal. These are representative compatibility fixtures, not a
claim that every historical fork or native host has been tested.
