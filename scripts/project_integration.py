"""Explicit project/package ownership for installation and later regeneration."""

import hashlib
import re

ENTRYPOINTS = frozenset(("AGENTS.md", "CLAUDE.md"))
PAPER_CI = ".github/workflows/compile-paper.yml"
BEGIN = b"<!-- clo-author:begin -->\n"
END = b"<!-- clo-author:end -->\n"


def policy(record):
    """Schema 3 is required so older upgraders refuse mixed ownership."""
    if "integration" not in record:
        return {}
    value = record["integration"]
    if record.get("schema_version") != 3 or not isinstance(value, dict):
        raise ValueError("Integration ownership requires metadata schema 3")
    if set(value) != {"origin", "entrypoints", "omitted"}:
        raise ValueError("Unsupported integration ownership fields")
    if value["origin"] not in ("new", "adopt", "migrate"):
        raise ValueError("Invalid installation origin")
    for key, allowed in (("entrypoints", ENTRYPOINTS), ("omitted", {PAPER_CI})):
        names = value[key]
        if (not isinstance(names, list) or any(not isinstance(x, str) for x in names)
                or len(names) != len(set(names)) or not set(names) <= allowed):
            raise ValueError("Invalid integration ownership: " + key)
    return value


def split_block(data):
    """Keep surrounding bytes, including their original line endings, verbatim."""
    if data is None:
        raise ValueError("Missing managed instruction block; review the local deletion")
    starts = list(re.finditer(rb"(?m)^<!-- clo-author:begin -->\r?\n", data))
    ends = list(re.finditer(rb"(?m)^<!-- clo-author:end -->(?:\r?\n|$)", data))
    if len(starts) != 1 or len(ends) != 1 or starts[0].end() > ends[0].start():
        raise ValueError("Missing, duplicate, or malformed clo-author instruction markers")
    a, b = starts[0], ends[0]
    return data[:a.start()], data[a.end():b.start()], data[b.end():]


def compose(data, generated, initialize=False):
    if initialize and b"<!-- clo-author:" not in (data or b""):
        before, after = data or b"", b""
        if before and not before.endswith(b"\n\n"):
            before += b"\n" if before.endswith(b"\n") else b"\n\n"
    else:
        before, _, after = split_block(data)
    return before + BEGIN + generated.rstrip(b"\r\n") + b"\n" + END + after


def block_hash(data):
    return hashlib.sha256(split_block(data)[1]).hexdigest()
