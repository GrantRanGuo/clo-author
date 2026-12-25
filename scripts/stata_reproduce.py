#!/usr/bin/env python3
"""Prepare paired Stata MCP do-files and check their declared evidence on demand."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import shutil
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from framework import stata_evidence
from framework.project_layout import load_layout

SIDES = ("before", "after")
NAME = r"[A-Za-z_][A-Za-z_0-9]{0,31}"
# Reject macro expansion and quoted command fragments in generated Stata paths.
PATH = r"[\w ./+()@,=-]+"
REQUIRED = {"before", "after", "root", "inputs", "models", "objects", "samples", "keys", "exports"}


def need(ok, message):
    if not ok:
        raise ValueError(message)


def digest(path):
    h = hashlib.sha256()
    with path.open("rb") as source:
        for block in iter(lambda: source.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def read_json(path):
    def unique(items):
        obj = dict(items)
        need(len(obj) == len(items), f"Duplicate JSON property in {path}")
        return obj
    data = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique)
    need(isinstance(data, dict), f"Expected a JSON object in {path}")
    return data


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8") as dest:
        dest.write(text)


def save(path, data):
    write(path, json.dumps(data, indent=2, allow_nan=False, ensure_ascii=False) + "\n")


def relative(name):
    need(isinstance(name, str) and re.fullmatch(PATH, name) and
         all(p.strip() == p and p and not p.casefold().startswith((".", "_b1")) for p in name.split("/")),
         f"Unsafe project-relative file name {name!r}")
    need(not name.lower().startswith(("data/raw/", "data/mirror/")), "Use prepared files only")
    return name


def check_locations(project, run, inputs):
    """Protect raw and mirror locations even when the run is outside the runner project."""
    for root in {Path.cwd(), project}:
        reserved = [root / p for p in ("data/raw", "data/mirror", ".git", "manuscript/tables",
                                       "manuscript/figures")]
        layout = load_layout(root, validate_locations=False).paths()
        reserved.extend(root / layout[key] for key in ("tables", "figures", "ledger"))
        config = root / ".claude/state/data-mirror.json"
        if config.exists():
            mirror = Path(read_json(config)["root"])
            need(mirror.is_absolute(), "Configured data mirror root must be absolute")
            reserved.append(mirror)
        for path in reserved:
            base = path.resolve().as_posix().casefold().rstrip("/") + "/"
            for name in inputs:
                need(not (project / name).as_posix().casefold().startswith(base),
                     f"Protected input {name}")
            for dest in (run, Path.cwd() / ".statamcp"):
                need(not (dest.as_posix().casefold() + "/").startswith(base),
                     f"Protected destination {dest}")


def regular(base, name, *, staged=False):
    p = base / name
    need(p.is_file() and p.resolve() == p and p.stat().st_size and
         (not staged or p.stat().st_nlink == 1), f"Missing, linked or empty file {p}")
    return p


def validate(spec):
    missing = REQUIRED - spec.keys()
    extra = spec.keys() - REQUIRED - {"project", "indicator", "sha256"}
    need(not missing and not extra, f"Missing settings {sorted(missing)}, unknown settings {sorted(extra)}")
    for key in ("project", "after"):
        if key in spec:
            need(isinstance(spec[key], str) and spec[key].strip(), f"Invalid {key} path")
    for key in ("inputs", "models", "keys", "exports"):
        values = spec[key]
        need(isinstance(values, list) and values and all(isinstance(v, str) for v in values)
             and len(set(values)) == len(values), f"Expected nonempty, unique strings in {key}")
    need(all(re.fullmatch(NAME, k) for k in spec["keys"]), "Invalid key column")
    if "indicator" in spec:
        flag = spec["indicator"]
        need(isinstance(flag, str) and re.fullmatch(NAME, flag) and flag not in spec["keys"],
             "Invalid sample indicator")
    need(all(re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_-]{0,119}", m) for m in spec["models"]),
         "Invalid model ID")
    root = spec["root"]
    need(isinstance(root, dict) and len(root) == 1, "Declare a single root mapping")
    mode, value = next(iter(root.items()))
    if mode == "prefixes":
        need(isinstance(value, list) and value and all(isinstance(p, str) and p.endswith("/")
             and relative(p[:-1]) for p in value), "Expected quoted path prefixes ending in /")
    else:
        need(mode in ("local", "global") and isinstance(value, str) and re.fullmatch(NAME, value),
             "Expected a local or global root macro")
    need(relative(spec["before"]).lower().endswith(".do") and spec["after"].lower().endswith(".do"),
         "Both files must be do-files")
    files = [spec["before"], *spec["inputs"], *spec["exports"]]
    for field, suffixes in (("objects", (".ster",)), ("samples", (".csv", ".tsv", ".dta"))):
        pattern = spec[field]
        need(isinstance(pattern, str) and pattern.count("{model}") == 1 and
             "{model}" in Path(pattern).name and pattern.endswith(suffixes),
             f"Expected {{model}} in the {field} filename with extension {suffixes}")
        files.extend(pattern.replace("{model}", model) for model in spec["models"])
    paths = {relative(p).casefold() for p in files}
    need(len(paths) == len(files), "Colliding source, input, model or export paths")
    for name in paths:
        need(not any(p.as_posix() in paths for p in Path(name).parents),
             f"File is also used as a directory in {name}")
    for field in ("objects", "samples"):
        pattern = Path(spec[field].casefold())
        prefix, suffix = pattern.name.split("{model}")
        matches = [p for p in map(Path, paths) if p.parent == pattern.parent
                   and p.name.startswith(prefix) and p.name.endswith(suffix)]
        need(len(matches) == len(spec["models"]), f"Other files overlap {field} pattern")
    hashes = spec.get("sha256", {})
    need(isinstance(hashes, dict) and hashes.keys() <= set(spec["inputs"]) and
         all(isinstance(h, str) and re.fullmatch("[a-f0-9]{64}", h) for h in hashes.values()),
         "Expected SHA-256 hashes keyed by declared input paths")


def redirect(source, mapping, base):
    """Only redirect the declared root. The host reviews both staged entry points."""
    kind, name = next(iter(mapping.items()))
    if kind == "global":
        reference = r'(?m)^[ \t]*local[ \t]+\w+[ \t]+"\$(?:' + name + r'|\{' + name + r'\})"'
        need(re.search(reference, source),
             f"Source does not reference the declared global {name}")
        return f'global {name} "{base}"\n' + source
    if kind == "local":
        anchor = rf'(?m)^([ \t]*local[ \t]+{name}[ \t]+)"\."(?=[ \t]*(?://.*)?$)'
        result, count = re.subn(anchor, lambda m: m[1] + f'"{base}"', source)
        need(count == 1, f'Expected one local {name} "." declaration')
        return result
    for prefix in name:
        need('"' + prefix in source, f"Missing quoted path prefix {prefix}")
        source = source.replace('"' + prefix, f'"{base}/{prefix}')
    return source


# Extract from the live Stata binary format. Sample membership comes separately
# from the script's live e(sample) export, never from a reloaded .ster.
EXTRACT = r"""
    quietly estimates use "`b1object'"
    matrix b1b = e(b)
    matrix b1V = e(V)
    local k = colsof(b1b)
    local terms : colfullnames b1b
    local rows : rowfullnames b1V
    local cols : colfullnames b1V
    if rowsof(b1b)!=1 | rowsof(b1V)!=`k' | colsof(b1V)!=`k' error 503
    if "`terms'"!="`rows'" | "`terms'"!="`cols'" error 503
    file write b1out "`id'" _tab "terms" _tab "`terms'" _n
    foreach f in cmd depvar absvars clustvar vce {
        file write b1out "`id'" _tab "`f'" _tab `"`e(`f')'"' _n
    }
    local fields : e(scalars)
    foreach f of local fields {
        file write b1out "`id'" _tab "s.`f'" _tab %25.17e (e(`f')) _n
    }
    file write b1out "`id'" _tab "b"
    forvalues j=1/`k' {
        file write b1out _tab %25.17e (b1b[1,`j'])
    }
    file write b1out _n "`id'" _tab "V"
    forvalues j=1/`k' {
        forvalues l=1/`k' {
            file write b1out _tab %25.17e (b1V[`j',`l'])
        }
    }
    file write b1out _n
"""

def table_commands(name, dest, columns=None, indicator=None):
    """Serialize native tables in Stata. Keep the native files for inspection."""
    base = "`b1root'/"
    commands = [f'    use "{base}{name}", clear']
    if columns:
        commands += [f'    keep {" ".join(columns)}']
    else:
        commands += [f'    export delimited using "{base}{dest}.labels.csv"',
                     "    preserve", "    describe, replace clear",
                     f'    export delimited using "{base}{dest}.schema.csv", nolabel', "    restore"]
    commands += ["    quietly ds, has(type numeric)",
                 '    if "`r(varlist)\'" != "" format `r(varlist)\' %25.17e']
    if columns:
        commands += ["    foreach key in " + " ".join(columns) + " {",
                     "        assert !missing(`key')", "    }"]
        if indicator:
            commands += [f"    assert inlist({indicator}, 0, 1)", f"    format {indicator} %1.0f"]
    commands.append(f'    export delimited using "{base}{dest}", nolabel datafmt')
    return commands


def evidence_spec(spec):
    result = dict(spec)
    if result["samples"].endswith(".dta"):
        result["samples"] = "_b1samples/{model}.csv"
    exports = []
    for name in spec["exports"]:
        if name.endswith(".dta"):
            dest = "_b1tables/" + name + ".csv"
            exports.extend([dest, dest + ".schema.csv", dest + ".labels.csv"])
        else:
            exports.append(name)
    result["exports"] = exports
    return result


def program(spec, base, source, marker):
    body = redirect(source, spec["root"], base)
    objects = spec["objects"].replace("{model}", "`id'")
    # The named log is exclusive. An accidental retry stops before the first fit.
    lines = ["version 17", "set more off", f'log using "{base}/_b1.log", text name(b1trace)',
             f'display "BEGIN {marker}"', f'confirm file "{base}/{spec["before"]}"']
    for item in spec["inputs"]:
        lines.append(f'confirm file "{base}/{item}"')
    lines += [body, "", "* Read the saved evidence only after the script returns successfully.",
              "version 17", "clear all", "set more off", "set varabbrev off",
              'set linesize 160', f'local b1root "{base}"',
              """file open b1out using "`b1root'/_b1.tsv", write text""",
              "foreach id in " + " ".join(spec["models"]) + " {",
              f"""    local b1object "`b1root'/{objects}" """.rstrip(), EXTRACT.rstrip()]
    if spec["samples"].endswith(".dta"):
        keys = spec["keys"] + ([spec["indicator"]] if "indicator" in spec else [])
        lines += table_commands(spec["samples"].replace("{model}", "`id'"),
                                "_b1samples/`id'.csv", keys, spec.get("indicator"))
    lines += ["}", "file close b1out"]
    for name in spec["exports"]:
        if name.endswith(".dta"):
            lines += table_commands(name, "_b1tables/" + name + ".csv")
    lines += [f'display "COMPLETE {marker} " c(stata_version)', "log close b1trace", ""]
    return "\n".join(lines)


def prepare(config, run):
    spec = read_json(config)
    validate(spec)
    project = (config.resolve().parent / spec.get("project", ".")).resolve(strict=True)
    check_locations(project, run, spec["inputs"])
    before = regular(project, spec["before"])
    after = project / spec["after"]
    need(after.is_file() and not after.is_symlink() and after.stat().st_size,
         "Candidate must be a nonempty regular file")
    inputs = {name: digest(regular(project, name)) for name in spec["inputs"]}
    for name, h in spec.get("sha256", {}).items():
        need(inputs[name] == h, f"Input differs from the registered hash for {name}")
    token = secrets.token_hex(12)
    base = Path(os.path.relpath(run)).as_posix()
    need(re.fullmatch(PATH, base), "Use a plain run path without quotes, macros or control characters")
    sources = dict(before=before, after=after)
    staged = {}
    for side, src in sources.items():
        code = src.read_text(encoding="utf-8-sig")
        staged[side] = program(spec, base + "/" + side, code, token + "_" + side)
    # MCP accepts entry points inside the active project. Data can stay in a
    # separate private directory. Never link a writable copy back to the source.
    spool = Path.cwd() / ".statamcp" / ("reproduce-" + token)
    need(not spool.parent.is_symlink(), "The Stata runner directory cannot be a link")
    run.mkdir(mode=0o700)
    spool.mkdir(parents=True, mode=0o700)
    inventory = {"spec": spec, "project": str(project), "inputs": inputs, "token": token,
                 "cwd": str(Path.cwd()), "sources": {}, "runners": {}}
    for side, src in sources.items():
        tree = run / side
        for path, original in [(spec["before"], src)] + [(p, project / p) for p in inputs]:
            copy = tree / path
            copy.parent.mkdir(parents=True, exist_ok=True)
            with original.open("rb") as incoming, copy.open("xb") as outgoing:
                shutil.copyfileobj(incoming, outgoing)
            os.chmod(copy, 0o400)
            need(digest(copy) == (inputs[path] if path in inputs else digest(src)),
                 f"Source changed during staging at {path}")
        inventory["sources"][side] = digest(tree / spec["before"])
        for pattern in [spec["objects"], spec["samples"], *evidence_spec(spec)["exports"],
                        evidence_spec(spec)["samples"], *spec["exports"]]:
            (tree / pattern).parent.mkdir(parents=True, exist_ok=True)
        runner = spool / (side + ".do")
        write(runner, staged[side])
        write(run / runner.name, staged[side])
        inventory["runners"][side] = digest(runner)
    save(run / "manifest.json", inventory)
    write(spool / "manifest.sha256", digest(run / "manifest.json"))
    print(f"Prepared {len(spec['models'])} model pairs in {run}")
    print("Review all paths in the staged programs before running them via Stata MCP.")
    for side in SIDES:
        print(spool / (side + ".do"))
    return 0


def check_side(run, manifest, side):
    spec = manifest["spec"]
    token = manifest["token"]
    tree = run / side
    source = regular(tree, spec["before"], staged=True)
    project = Path(manifest["project"])
    original = project / spec[side]
    need(not original.is_symlink(), f"Linked {side} source")
    need(digest(original) == digest(source) == manifest["sources"][side], f"Changed {side} source")
    for name in spec["inputs"]:
        need(digest(regular(tree, name, staged=True)) == manifest["inputs"][name] == digest(regular(project, name)),
             f"Input changed in {side} or project at {name}")
    marker = token + "_" + side
    name = side + ".do"
    runner = regular(Path.cwd() / ".statamcp" / ("reproduce-" + token), name, staged=True)
    expected = program(spec, Path(os.path.relpath(tree)).as_posix(),
                       source.read_text(encoding="utf-8-sig"), marker)
    need(digest(regular(run, name, staged=True)) == digest(runner) == manifest["runners"][side] and
         runner.read_text(encoding="utf-8") == expected, f"Changed {side} do-file or mapping")
    trace = regular(tree, "_b1.log", staged=True)
    log = trace.read_text(encoding="utf-8")
    versions = re.findall(rf"^COMPLETE {marker} ([0-9]+(?:\.[0-9]+)*)$", log, re.M)
    lines = log.splitlines()
    need(len(versions) == 1 and lines.count(f"BEGIN {marker}") == 1
         and lines.index(f"BEGIN {marker}") < lines.index(f"COMPLETE {marker} {versions[0]}")
         and not re.search(r"^r\([1-9][0-9]*\);", log, re.M),
         f"{side} has no unique successful run in _b1.log")
    # Exact file sets prevent a partial run from silently dropping or adding a fit.
    material = evidence_spec(spec)
    files = set(spec["exports"] + material["exports"] + ["_b1.tsv"])
    for pattern in {spec["objects"], spec["samples"], material["samples"]}:
        paths = {pattern.format(model=m) for m in spec["models"]}
        found = {p.relative_to(tree).as_posix() for p in tree.glob(pattern.replace("{model}", "*"))}
        need(found == paths, f"{side} missing or unexpected files for {pattern}")
        files.update(paths)
    hashes = {}
    prepared = (run / "manifest.json").stat().st_mtime_ns
    completed = trace.stat().st_mtime_ns
    for path in sorted(files):
        file = regular(tree, path, staged=True)
        stat = file.stat()
        # A copied archive can retain its old mtime. On POSIX, changing the
        # file or restoring a timestamp also updates ctime.
        need(prepared <= stat.st_mtime_ns <= completed and stat.st_ctime_ns <= completed,
             f"{side} evidence stale or changed after completion at {path}")
        hashes[path] = digest(file)
    hashes["_b1.log"] = digest(trace)
    return versions[0], hashes


def render(report):
    lines = ["# Stata reproducibility check", "", "**" + report["status"].upper() + "**", ""]
    if "error" in report:
        return "\n".join(lines + ["Evidence could not be verified.", "", report["error"], ""])
    rows = report["models"]
    lines += [f"Stata {report['stata']} · {len(rows)} model pairs · "
              f"{sum(m['terms'] for m in rows):,} original coefficients · "
              f"{sum(m['covariances'] for m in rows):,} original covariance entries", "",
              "Exact comparison of declared sample keys, estimates, uncertainty and exports. "
              "The manifest records inputs and source hashes. This check does not assess research validity.",
              "", "| Model | Before N | After N | Max Δb | Max ΔSE | Max ΔV | Finding |",
              "|---|---:|---:|---:|---:|---:|---|"]
    for row in rows:
        deltas = [row[key] for key in ("max_abs_b", "max_abs_se", "max_abs_V")]
        values = " | ".join("n/a" if d is None else str(d) for d in deltas)
        message = ". ".join(row["differences"]) or "Match"
        lines.append(f"| `{row['model']}` | {row['n_before']} | {row['n_after']} | {values} | {message} |")
    lines += ["", "## Exports", ""]
    for export in report["exports"]:
        lines.append(f"- {export['status'].capitalize()} · `{export['path']}`")
    return "\n".join(lines) + "\n"


def finish(run):
    manifest = read_json(regular(run, "manifest.json"))
    spec = manifest["spec"]
    validate(spec)
    need(re.fullmatch(r"[0-9a-f]{24}", manifest["token"]), "Malformed run token")
    check_locations(Path(manifest["project"]), run, spec["inputs"])
    target = run / "result"
    target.mkdir()
    try:
        need(manifest["cwd"] == str(Path.cwd()), "Run compare from the original runner root")
        spool = Path.cwd() / ".statamcp" / ("reproduce-" + manifest["token"])
        seal = regular(spool, "manifest.sha256", staged=True).read_text(encoding="utf-8")
        need(digest(run / "manifest.json") == seal, "Changed run manifest")
        (version, first), (second_version, second) = [check_side(run, manifest, side) for side in SIDES]
        need(version == second_version, "Stata versions differ")
        report = stata_evidence.compare(run / "before", run / "after", evidence_spec(spec))
        report["stata"] = version
        save(target / "evidence.json", {"before": first, "after": second})
    except (OSError, ValueError, KeyError) as error:
        report = {"status": "incomplete", "error": str(error)}
    report["manifest_sha256"] = digest(run / "manifest.json")
    save(target / "report.json", report)
    write(target / "report.md", render(report))
    print(report["status"].upper(), target / "report.md")
    if "error" in report:
        print(report["error"], file=sys.stderr)
    return {"match": 0, "different": 1, "incomplete": 2}[report["status"]]


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    stage = sub.add_parser("prepare", help="Stage a new run without launching Stata")
    stage.add_argument("config", type=Path)
    stage.add_argument("--run", type=Path, required=True, help="New directory with an existing parent")
    check = sub.add_parser("compare", help="Finalize a run once after both Stata MCP calls")
    check.add_argument("run", type=Path)
    args = parser.parse_args(argv)
    try:
        need(not args.run.is_symlink(), "Run directory cannot be a symlink")
        run = args.run.resolve()
        if args.command == "prepare":
            return prepare(args.config, run)
        return finish(run)
    except (OSError, ValueError, KeyError, TypeError) as error:
        print(f"INCOMPLETE · {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
