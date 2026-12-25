"""Compare two staged Stata runs. Incomplete evidence cannot yield a verdict."""

import csv
from decimal import Decimal, InvalidOperation
import glob
import hashlib
from pathlib import Path
import re
import sys


_META = {"cmd", "depvar", "absvars", "clustvar", "vce"}
_REQUIRED = _META | {"terms", "b", "V", "s.N"}
_MISSING = re.compile(r"\.[a-z]?")
_NUMBER = re.compile(r"[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?")


def _file(root, name):
    path = root / name
    if not path.is_file() or path.resolve() != root.resolve() / name:
        raise ValueError(f"Expected a regular evidence file at {path}")
    return path


def _numeric(value, field, context):
    # Some estimators return missing ancillary statistics, e.g. F with few
    # clusters. Preserve the missing code and never coerce it to zero.
    value = value.strip()
    if field.startswith("s.") and field != "s.N" and _MISSING.fullmatch(value):
        return value
    if _NUMBER.fullmatch(value):
        try:
            x = Decimal(value)
            # Keep all printed digits for comparison and enough range to
            # serialize a finite absolute difference across opposite signs.
            magnitude = abs(float(x))
            if magnitude <= sys.float_info.max / 2 and (x == 0 or magnitude != 0):
                return x
        except InvalidOperation:
            pass
    raise ValueError(f"{context} has invalid numerical field {field}")


def _read_fits(root, models):
    """Read Stata's full-precision e(b), e(V), term order, scalars and metadata."""
    fits = {}
    with _file(root, "_b1.tsv").open(encoding="utf-8-sig") as source:
        for number, line in enumerate(source, 1):
            row = line.rstrip("\n").split("\t")
            if len(row) < 3 or "\0" in line:
                raise ValueError(f"{root.name} malformed matrix record on line {number}")
            model, field, *values = row
            fit = fits.setdefault(model, {})
            context = f"{root.name} {model}"
            if field in fit or (len(values) != 1 and field not in {"b", "V"}):
                raise ValueError(f"{context} duplicate or malformed field {field}")
            if field in _META:
                fit[field] = values[0]
            elif field == "terms":
                fit[field] = values[0].split()
            elif field in {"b", "V"}:
                fit[field] = [_numeric(v, field, context) for v in values]
            elif re.fullmatch(r"s\.[A-Za-z_][A-Za-z_0-9]*", field):
                fit[field] = _numeric(values[0], field, context)
            else:
                raise ValueError(f"{context} unknown estimation field {field}")
    if not models or list(fits) != models:
        raise ValueError(f"{root.name} missing, unexpected or out-of-order model IDs")
    for model, fit in fits.items():
        context = f"{root.name} {model}"
        if _REQUIRED - fit.keys() or not fit["cmd"].strip() or not fit["depvar"].strip():
            raise ValueError(f"{context} incomplete estimation record")
        k = len(fit["terms"])
        if not k or len(set(fit["terms"])) != k or len(fit["b"]) != k or len(fit["V"]) != k * k:
            raise ValueError(f"{context} ambiguous term names or inconsistent matrix dimensions")
        if any(x < 0 for x in fit["V"][::k + 1]):
            raise ValueError(f"{context} negative variance")
    return fits


def _sample(root, spec, model, n):
    # Keys remain strings so 0008 and 8 are distinct. Never echo identifiers.
    path = _file(root, spec["samples"].format(model=model))
    flag = spec.get("indicator")
    required = spec["keys"] + ([flag] if flag else [])
    seen, retained = set(), set()
    with path.open(newline="", encoding="utf-8-sig") as source:
        rows = csv.reader(source, delimiter="\t" if path.suffix.lower() == ".tsv" else ",", strict=True)
        try:
            header = next(rows, [])
            if (not header or any(not h.strip() or "\0" in h for h in header) or len(set(header)) != len(header)
                    or not set(required).issubset(header)):
                raise ValueError(f"{path} invalid sample header")
            columns = [header.index(key) for key in spec["keys"]]
            use = header.index(flag) if flag else None
            for row in rows:
                if len(row) != len(header) or any("\0" in cell for cell in row):
                    raise ValueError(f"{path} malformed sample row {rows.line_num}")
                key = tuple(row[i] for i in columns)
                if key in seen or any(not x.strip() or _MISSING.fullmatch(x.strip()) for x in key):
                    raise ValueError(f"{path} duplicate or missing key on row {rows.line_num}")
                seen.add(key)
                if use is not None and row[use] not in {"0", "1"}:
                    raise ValueError(f"{path} invalid sample indicator on row {rows.line_num}")
                if use is None or row[use] == "1":
                    retained.add(key)
        except csv.Error as exc:
            raise ValueError(f"{path} malformed sample CSV on row {rows.line_num}") from exc
    if not retained or n != len(retained):
        raise ValueError(f"{path} expected nonempty estimation sample with e(N) distinct keys")
    return retained


def _fit_report(model, old, new, old_keys, new_keys):
    differences = []
    terms = old["terms"]
    k = len(terms)
    removed = len(old_keys - new_keys)
    added = len(new_keys - old_keys)
    if removed or added:
        differences.append(f"Sample keys removed {removed}, added {added}")
    result = {"model": model, "n_before": len(old_keys), "n_after": len(new_keys),
              "terms": k, "covariances": k * k, "differences": differences,
              "max_abs_b": None, "max_abs_se": None, "max_abs_V": None}
    for field in sorted((old.keys() | new.keys()) - {"terms", "b", "V"}):
        if old.get(field) != new.get(field):
            differences.append(f"Changed {field}")
    if terms != new["terms"]:
        first = next((i for i, (x, y) in enumerate(zip(terms, new["terms"])) if x != y),
                     min(k, len(new["terms"])))
        differences.append(f"Changed coefficient names or order at position {first + 1}. Matrix deltas unavailable.")
    else:
        for field in ("b", "V"):
            changes = [abs(x - y) for x, y in zip(old[field], new[field])]
            result["max_abs_" + field] = float(max(changes))
            if any(changes):
                i = next(i for i, delta in enumerate(changes) if delta)
                label = terms[i] if field == "b" else f"{terms[i // k]}, {terms[i % k]}"
                differences.append(f"Changed {field}[{label}]")
        # Zero variances may represent omitted coefficients.
        diagonal = zip(old["V"][::k + 1], new["V"][::k + 1])
        result["max_abs_se"] = float(max(abs(x.sqrt() - y.sqrt()) for x, y in diagonal))
    result["status"] = "different" if differences else "match"
    return result


def _digest(path):
    sha = hashlib.sha256()
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            sha.update(chunk)
    if not path.stat().st_size:
        raise ValueError(f"Empty export at {path}")
    return sha.hexdigest()


def compare(before: Path, after: Path, spec: dict) -> dict:
    """Compare a validated run specification. Only complete evidence can match."""
    names = spec["models"]
    files = {spec["samples"].format(model=m) for m in names}
    pattern = glob.escape(spec["samples"]).replace("{model}", "*")
    for root in (before, after):
        if {p.relative_to(root).as_posix() for p in root.glob(pattern)} != files:
            raise ValueError(f"{root.name} missing or unexpected sample files")
    first, second = (_read_fits(root, names) for root in (before, after))
    models, exports = [], []
    for model in names:
        old, new = first[model], second[model]
        models.append(_fit_report(model, old, new, _sample(before, spec, model, old["s.N"]),
                                  _sample(after, spec, model, new["s.N"])))
    for path in spec["exports"]:
        a, b = (_digest(_file(root, path)) for root in (before, after))
        exports.append({"path": path, "sha256_before": a, "sha256_after": b,
                        "status": "match" if a == b else "different"})
    if not exports:
        raise ValueError("At least one export is required")
    match = all(row["status"] == "match" for row in models + exports)
    return {"status": "match" if match else "different", "models": models, "exports": exports}
