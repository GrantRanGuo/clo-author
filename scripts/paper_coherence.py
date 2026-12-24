#!/usr/bin/env python3
"""Advisory checks for literal LaTeX sources; never a research-readiness gate.

Adapted from hugosantanna/clo-author (MIT), commit 142c9f7.
Attribution and input hashes: framework/third_party/clo-author/.
This is a bounded source scanner, not a TeX interpreter or a provenance audit.
"""
from __future__ import annotations

import argparse
from bisect import bisect_right
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
import hashlib
import json
import os
from pathlib import Path
import re
import sys
import tempfile
from typing import List, NamedTuple, Optional

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from framework.project_layout import load_layout

INPUT = re.compile(r"\\(?:input|include|subfile)\s*\{([^{}]+)\}")
LABEL = re.compile(r"\\label\s*\{([^{}]+)\}")
REF = re.compile(r"\\(?:ref|eqref|pageref|autoref|[cC]ref|[vV]ref|[fF]ref)\*?\s*\{([^{}]+)\}")
CITE = re.compile(r"\\(?:cite[a-zA-Z]*|[tT]extcite|[pP]arencite|[aA]utocite|nocite)\*?(?:\s*\[[^\]]*\])*\s*\{([^{}]+)\}")
BIB = re.compile(r"\\(?:bibliography|addbibresource)(?:\[[^\]]*\])?\s*\{([^{}]+)\}")
GRAPHIC = re.compile(r"\\includegraphics\*?(?:\s*\[[^\]]*\])?\s*\{([^{}]+)\}")
ENV = re.compile(r"\\(begin|end)\s*\{([^{}]+)\}")
NUM_TEXT = r"(?:[+\-−][ \t]*)?(?:\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?|\.\d+)"
NUMBER = re.compile(r"(?<![\w.])" + NUM_TEXT + r"(?!\w|[.,]\d)")
CELL = re.compile(r"(?P<paren>\()?\s*(?P<num>" + NUM_TEXT + r")\s*(?P<unit>\\?%|percent(?:age points?)?)?\s*(?P<stars>\*{1,3})?\s*(?P<close>\))?", re.I)
PARSED_TABLE_ENVS = {"tabular", "tabular*", "tabularx", "longtable"}
TABULARRAY_ENVS = {"tblr", "longtblr", "talltblr"}
UNPARSED_TABLE_ENVS = TABULARRAY_ENVS | {"tabulary"}
TABLE_ENVS = {"table", "table*"} | PARSED_TABLE_ENVS | UNPARSED_TABLE_ENVS
MATH_ENVS = {"equation", "align", "gather", "multline", "eqnarray", "displaymath", "math", "alignat", "flalign"}
VERBATIM_BEGIN = re.compile(r"\\begin\{(verbatim\*?|lstlisting|minted|comment)\}")
INLINE_VERB = re.compile(r"\\verb\*?(?![A-Za-z])([^\s])")
LIMITATIONS = [
    "Literal LaTeX only: no macro execution, conditional evaluation, TeX compilation, or bibliography engine.",
    "Numerical candidates are decimals, comma-grouped counts, and explicit percentages in prose with table references. Other claims need manual review.",
    "A candidate cell match does not establish the intended row, column, estimand, unit, source output, or promotion authority.",
    "No automatic sign reversal or scaling. --proportion-table explicitly declares a table's estimate cells to be proportions for percent/percentage-point conversion.",
    "No manuscript edits, automatic fixes, quality score, readiness verdict, or result promotion.",
]


def blank(text: str) -> str:
    return re.sub(r"[^\n]", " ", text)


def lex_tex(text: str, mask_verbatim=False):
    """Mask comments/literal examples in source order, retaining line offsets."""
    chunks, gaps, pos, start = [], [], 0, 0
    while pos < len(text):
        end = None
        if text[pos] == "%":
            end = text.find("\n", pos)
            end = len(text) if end < 0 else end
        elif text[pos] == "\\":
            begin = VERBATIM_BEGIN.match(text, pos) if mask_verbatim else None
            verb = INLINE_VERB.match(text, pos) if mask_verbatim else None
            if begin:
                closing = r"\end{" + begin.group(1) + "}"
                stop = text.find(closing, begin.end())
                end = stop + len(closing) if stop >= 0 else len(text)
                if stop < 0:
                    gaps.append((pos, "unclosed verbatim environment"))
            elif verb:
                stop = text.find(verb.group(1), verb.end())
                newline = text.find("\n", pos)
                if stop < 0 or (newline >= 0 and stop > newline):
                    end = newline if newline >= 0 else len(text)
                    gaps.append((pos, "unclosed inline verbatim command"))
                else:
                    end = stop + 1
            else:
                # Skip the escaped character, including a percent or backslash.
                pos += 2
                continue
        if end is not None:
            chunks.extend((text[start:pos], blank(text[pos:end])))
            start = pos = end
        else:
            pos += 1
    chunks.append(text[start:])
    return "".join(chunks), gaps


def strip_comments(text: str) -> str:
    return lex_tex(text)[0]


def group_end(text: str, start: int) -> Optional[int]:
    if start >= len(text) or text[start] not in "{[":
        return None
    left, right = text[start], "}" if text[start] == "{" else "]"
    depth = 0
    for i in range(start, len(text)):
        if i and text[i - 1] == "\\":
            continue
        if text[i] == left:
            depth += 1
        elif text[i] == right:
            depth -= 1
            if not depth:
                return i + 1
    return None


def source_text(text: str) -> str:
    text = lex_tex(text, mask_verbatim=True)[0]
    # Definitions are not executed prose; mask their bodies and report macro limits separately.
    for match in list(re.finditer(r"\\(?:newcommand|renewcommand|providecommand|DeclareMathOperator)\*?\s*", text)):
        pos = match.end()
        end = group_end(text, pos)
        if end is None:
            name = re.match(r"\\[A-Za-z@]+", text[pos:])
            end = pos + name.end() if name else pos
        pos = end
        while pos < len(text):
            pos += len(text[pos:]) - len(text[pos:].lstrip())
            if pos < len(text) and text[pos] == "[":
                end = group_end(text, pos)
                if end is None:
                    break
                pos = end
            else:
                break
        end = group_end(text, pos)
        if end is not None:
            text = text[:match.start()] + blank(text[match.start():end]) + text[end:]
    return text


def inside(path: Path, root: Path) -> bool:
    return path == root or root in path.parents


def literal(name: str) -> bool:
    return bool(name.strip()) and not re.search(r"[\\#$~{}\n\r]", name)


def value(raw: str) -> Decimal:
    return Decimal(re.sub(r"[ \t]", "", raw.replace(",", "").replace("−", "-")))


def rounded_match(claim: str, actual: str, scale: int = 1) -> bool:
    a, b = value(claim), value(actual) * scale
    if a * b < 0:
        return False
    try:
        return a == b.quantize(Decimal(1).scaleb(a.as_tuple().exponent), rounding=ROUND_HALF_UP)
    except InvalidOperation:
        return False


def keys(match):
    return [s.strip() for s in match.group(1).split(",") if s.strip()]


@dataclass
class Segment:
    start: int
    file: str
    line: int
    text: str


class Document:
    def __init__(self, root: Path, main: Path):
        self.root, self.main = root, main
        self.parts: List[str] = []
        self.segments: List[Segment] = []
        self.length = 0
        self.sources = {}
        self.findings = []
        self.gaps = []
        self._expand(main, [])
        self.text = "".join(self.parts)
        self.starts = [s.start for s in self.segments]

    def add_gap(self, file, line, reason):
        item = {"file": file, "line": line, "reason": reason}
        if item not in self.gaps:
            self.gaps.append(item)

    def finding(self, check, file, line, message, **details):
        self.findings.append(dict(check=check, severity="warning", file=file, line=line, message=message, **details))

    def read(self, path):
        path = path.resolve()
        if not inside(path, self.root):
            raise ValueError("source escapes project root: " + str(path))
        raw = path.read_bytes()
        if len(raw) > 4_000_000:
            raise ValueError("source exceeds 4 MB scan limit: " + str(path))
        text = raw.decode("utf-8")
        name = path.relative_to(self.root).as_posix()
        self.sources[name] = {"sha256": hashlib.sha256(raw).hexdigest(), "bytes": len(raw)}
        if len(self.sources) > 1000 or sum(x["bytes"] for x in self.sources.values()) > 20_000_000:
            raise ValueError("source graph exceeds scan limit (1000 files / 20 MB)")
        return text

    def resolve(self, name, origin, extensions=()):
        if not literal(name):
            return None, "dynamic or unsupported path"
        candidates = []
        names = [name] if Path(name).suffix else [name + e for e in extensions] + [name]
        for base in (self.main.parent, self.root, origin.parent):
            for item in names:
                path = (base / item).resolve()
                if not inside(path, self.root):
                    continue
                if path.is_file() and path not in candidates:
                    candidates.append(path)
        if len(candidates) == 1:
            return candidates[0], None
        return None, "ambiguous path" if candidates else "missing or outside-root file"

    def _append(self, text, file, line):
        if text:
            self.segments.append(Segment(self.length, file, line, text))
            self.parts.append(text)
            self.length += len(text)
            if self.length > 20_000_000:
                raise ValueError("expanded source exceeds 20 MB scan limit")

    def _expand(self, path, stack):
        path = path.resolve()
        file = path.relative_to(self.root).as_posix()
        raw = self.read(path)
        if not raw.strip() and path == self.main:
            raise ValueError("main source is empty")
        text = source_text(raw)
        lexical, lexical_gaps = lex_tex(raw, mask_verbatim=True)
        for offset, reason in lexical_gaps:
            self.add_gap(file, raw.count("\n", 0, offset) + 1, reason)
        if path == self.main:
            end_document = re.search(r"\\end\{document\}", text)
            if end_document:
                text = text[:end_document.end()] + blank(text[end_document.end():])
        for match in re.finditer(r"\\(?:newcommand|renewcommand|providecommand|def\b|if[a-zA-Z]*\b|includeonly|newenvironment|usepackage|documentclass)\b", lexical):
            # Package/class internals are not inspected, a standing limitation rather than a gap per preamble line.
            if match.group(0) not in (r"\usepackage", r"\documentclass"):
                self.add_gap(file, raw.count("\n", 0, match.start()) + 1, "macros/conditionals are not evaluated")
        pos = 0
        for match in INPUT.finditer(text):
            self._append(text[pos:match.start()], file, text.count("\n", 0, pos) + 1)
            line = text.count("\n", 0, match.start()) + 1
            target, error = self.resolve(match.group(1), path, (".tex",))
            if error:
                self.add_gap(file, line, error + ": " + match.group(1))
                self.finding("input", file, line, error + ": " + match.group(1))
                self._append(blank(match.group(0)), file, line)
            elif target in stack + [path] or len(stack) >= 50:
                self.add_gap(file, line, "cyclic or too-deep include: " + match.group(1))
                self._append(blank(match.group(0)), file, line)
            else:
                self._expand(target, stack + [path])
            pos = match.end()
        self._append(text[pos:], file, text.count("\n", 0, pos) + 1)
        handled = {m.start() for m in INPUT.finditer(text)}
        for match in re.finditer(r"\\(?:input|include|subfile)\b", text):
            if match.start() not in handled:
                self.add_gap(file, text.count("\n", 0, match.start()) + 1, "unsupported or malformed include is not followed")

    def location(self, offset):
        index = max(0, bisect_right(self.starts, offset) - 1)
        seg = self.segments[index]
        return seg.file, seg.line + seg.text.count("\n", 0, offset - seg.start)

    def at(self, check, offset, message, **details):
        self.finding(check, *self.location(offset), message, **details)


class Environment(NamedTuple):
    name: str
    start: int
    end: int
    body_start: int
    body_end: Optional[int]


def environment_spans(text):
    """Locate literal environments in a comment- and verbatim-masked source."""
    stack, spans, gaps = [], [], []
    for match in ENV.finditer(text):
        action, name = match.groups()
        if action == "begin":
            stack.append((name, match.start(), match.end()))
        elif stack and stack[-1][0] == name:
            _, start, body = stack.pop()
            spans.append(Environment(name, start, match.end(), body, match.start()))
        else:
            gaps.append((match.start(), "unbalanced environment: " + name))
    for name, start, body in stack:
        gaps.append((start, "unclosed environment: " + name))
        if name in TABLE_ENVS:
            # No reliable closing boundary. Keep the remaining cells out of prose.
            spans.append(Environment(name, start, len(text), body, None))
    return sorted(spans, key=lambda s: s.start), gaps


def tabularray_labels(text, span):
    """Read literal label keys in outer options, skipping commas inside captions and notes."""
    opening = re.compile(r"\s*\[").match(text, span.body_start, span.body_end)
    if not opening:
        return []
    labels, depth, start = [], 0, opening.end()
    for token in re.compile(r"\\.|[{},\]]").finditer(text, start, span.body_end):
        char = token.group()
        if char == "{":
            depth += 1
        elif char == "}":
            depth -= 1
        elif not depth and char in (",", "]"):
            field = text[start:token.start()]
            match = re.fullmatch(r"\s*(label)\s*=\s*(?:\{\s*([\w:./+-]+)\s*\}|([\w:./+-]+))\s*", field)
            if match:
                labels.append((start + match.start(1), match.group(2) or match.group(3)))
            if char == "]":
                return labels
            start = token.end()
    return []


def parse_cells(body):
    """Recognize plain numeric cells only; expose unsupported numeric cells."""
    rows, numbers, unsupported = [], [], 0
    # Skip column specifications / widths at the start of the environment.
    pos = 0
    while pos < len(body):
        pos += len(body[pos:]) - len(body[pos:].lstrip())
        end = group_end(body, pos)
        if end is None:
            break
        pos = end
    body = body[pos:]
    body = re.sub(r"\\(?:toprule|midrule|bottomrule|hline|endhead|endfirsthead|endfoot|endlastfoot)\b", "", body)
    body = re.sub(r"\\(?:cmidrule|cline)(?:\([^)]*\))?\{[^}]*\}|\\addlinespace(?:\[[^\]]*\])?", "", body)
    for row in re.split(r"\\\\(?:\[[^\]]*\])?|\\tabularnewline", body):
        cells = [c.strip() for c in re.split(r"(?<!\\)&", row)]
        if len(cells) < 2:
            if NUMBER.search(row):
                unsupported += 1
            continue
        rows.append(cells)
        label = cells[0]
        for col, cell in enumerate(cells[1:], 1):
            cell = cell.strip().strip("$").strip()
            cell = re.sub(r"\\sym\{(\*+)\}|\^\{(\*+)\}", lambda m: m.group(1) or m.group(2), cell)
            cell = re.sub(r"(?<=\d)\{,\}(?=\d)", ",", cell)
            match = CELL.fullmatch(cell)
            if not match or bool(match["paren"]) != bool(match["close"]):
                if NUMBER.search(cell):
                    unsupported += 1
                continue
            kind = "estimate"
            if match["paren"] or re.search(r"standard error|\bstd\.?\s*err(?:or)?\.?|\bs\.?e\.?\b", label, re.I):
                kind = "se"
            elif re.search(r"observations|sample size|\bN\b|\bobs\.?", label, re.I):
                kind = "count"
            elif re.search(r"p[ -]?value", label, re.I):
                kind = "pvalue"
            elif re.search(r"statistic|\bt[ -]?stat|\bF[ -]?stat|R(?:\^?\{?2\}?|[ -]squared)|standard deviation|\bstd\.?\s*dev", label, re.I):
                kind = "stat"
            numbers.append({"raw": match["num"], "kind": kind, "row": label, "column": col, "unit": "percent" if match["unit"] else "unspecified"})
    return rows, numbers, unsupported


def tables(doc, spans, definitions):
    # A float and its panels count once. A standalone table starts its own group.
    groups = []
    for span in spans:
        if span.name in TABLE_ENVS:
            if not groups or span.start >= groups[-1][0].end:
                groups.append([])
            groups[-1].append(span)
    result = []
    for group in groups:
        outer = group[0]
        labels = [key for pos, key in definitions if outer.start <= pos < outer.end]
        opaque = [s for s in group if s.name in UNPARSED_TABLE_ENVS or s.body_end is None]
        rows, nums, unsupported = [], [], 0
        for panel in group:
            if panel.name not in PARSED_TABLE_ENVS:
                continue
            # Only independent panels are safe to parse next to an unsupported one.
            if any(panel.start < s.end and s.start < panel.end for s in opaque):
                continue
            r, n, u = parse_cells(doc.text[panel.body_start:panel.body_end])
            rows.extend(r)
            nums.extend(n)
            unsupported += u
        file, line = doc.location(outer.start)
        status = "parsed" if nums else "unparsed"
        if nums and (opaque or unsupported):
            status = "partial"
        result.append(dict(labels=labels, file=file, line=line, status=status, numbers=nums, rows=rows,
                           unsupported_numeric_cells=unsupported if not opaque else None))
        for panel in opaque:
            doc.add_gap(*doc.location(panel.start), f"Skipped {panel.name} cells. Numerical coverage for this table is {status}.")
        if not opaque and status != "parsed":
            doc.add_gap(file, line, "table numerical coverage is " + status)
    return result


def mask_spans(text, spans):
    parts, pos = [], 0
    for start, end in sorted(spans):
        start = max(pos, start)
        if end > start:
            parts.extend((text[pos:start], blank(text[start:end])))
            pos = end
    return "".join(parts) + text[pos:]


def mask_nonprose(text, spans):
    excluded = [(s.start, s.end) for s in spans if s.name in TABLE_ENVS
                or s.name.rstrip("*") in MATH_ENVS or s.name.rstrip("*") == "figure"]
    return mask_spans(text, excluded)


def mask_math(text, scalar=False):
    def replace(match):
        inner = match.group(0)
        inner = re.sub(r"^\$\$?|\$\$?$|^\\[\[(]|\\[\])]$", "", inner).strip()
        if scalar and re.fullmatch(NUM_TEXT + r"\s*(?:\\%)?", inner):
            return re.sub(r"[$]|\\[()]", lambda m: " " * len(m.group(0)), match.group(0))
        return blank(match.group(0))
    return re.sub(r"(?<!\\)\$\$.*?(?<!\\)\$\$|\\\[.*?\\\]|\\\(.*?\\\)|(?<!\\)\$[^$]*?(?<!\\)\$", replace, text, flags=re.S)


def prose_view(text):
    begin = re.search(r"\\begin\{document\}", text)
    if begin:
        text = blank(text[:begin.end()]) + text[begin.end():]
    return mask_math(text, scalar=True)


def check_numbers(doc, text, table_docs, scope, proportion_labels):
    label_map = {}
    for table in table_docs:
        for label in table["labels"]:
            label_map.setdefault(label, []).append(table)
    unknown = set(proportion_labels) - set(label_map)
    if unknown:
        raise ValueError("--proportion-table labels not found: " + ", ".join(sorted(unknown)))
    for table in table_docs:
        if set(table["labels"]) & set(proportion_labels) and any(c["unit"] == "percent" for c in table["numbers"] if c["kind"] == "estimate"):
            raise ValueError("--proportion-table contradicts explicit percent cells: " + ", ".join(table["labels"]))
    claims = []
    partial_table_referenced = False
    for paragraph in re.finditer(r"\S[\s\S]*?(?=\n[ \t]*\n|\Z)", text):
        raw = paragraph.group(0)
        refs = [k for m in REF.finditer(raw) for k in keys(m)]
        selected = [t for k in refs for t in label_map.get(k, [])]
        incomplete = sorted({t["status"] for t in selected if t["status"] != "parsed"})
        clean = raw
        for regex in (REF, CITE, LABEL, GRAPHIC, BIB):
            clean = regex.sub(lambda m: blank(m.group(0)), clean)
        clean = re.sub(r"\\(?:section|subsection|subsubsection|chapter)\*?(?:\[[^\]]*\])?\{[^{}]*\}", lambda m: blank(m.group(0)), clean)
        for match in NUMBER.finditer(clean):
            number = match.group(0)
            before, after = clean[max(0, match.start() - 55):match.start()], clean[match.end():match.end() + 70]
            unit = "percent" if re.match(r"[\s~]*(?:\\%|%|percent\b|per[ ~]cent\b|percentage[ ~]+points?\b)", after, re.I) else "unspecified"
            if "." not in number and "," not in number and unit == "unspecified":
                continue
            offset = paragraph.start() + match.start()
            file, line = doc.location(offset)
            if scope and file not in scope:
                continue
            kind = "count" if "," in number and "." not in number else "estimate"
            if re.search(r"(?:standard error|std\.?\s*err(?:or)?\.?|s\.e\.|\bSE)\s*(?:of|is|=|:)?\s*$", before, re.I):
                kind = "se"
            elif re.search(r"\bp[ -]?(?:value)?\s*[=<>]?\s*$", before, re.I):
                kind = "pvalue"
            elif re.search(r"(?:statistic|R(?:\^?\{?2\}?|[ -]squared)|standard deviation|std\.?\s*dev\.?)\s*(?:of|is|=|:)?\s*$", before, re.I):
                kind = "stat"
            claim = dict(raw=number, kind=kind, unit=unit, file=file, line=line, references=refs, context=re.sub(r"\s+", " ", raw[max(0, match.start() - 65):match.end() + 75]), candidates=[])
            reason = None
            source_before = doc.text[max(0, offset - 55):offset]
            if re.search(r"(?:\\text\s*\{[-−+]\}|\$[-−+]\$)[\s$]*$", source_before):
                reason = "unsupported sign markup needs manual interpretation"
            elif re.search(r"(?:\bper|\babove|\bbelow|\bthreshold of|\bcutoff of|[<>=])\s*$", before, re.I):
                reason = "design parameter or threshold"
            elif re.search(r"\b(?:about|around|roughly|approximately|nearly)\s*$", before, re.I) or re.search(r"relative to|of the (?:mean|baseline)|compared (?:to|with)", after, re.I):
                reason = "approximate or derived claim"
            elif re.search(r"not (?:shown|reported|tabulated)|unreported|confidence interval", raw, re.I):
                reason = "unreported value or interval needs manual evidence"
            elif not selected:
                reason = "no explicit reference to an indexed table in this paragraph"
            elif any(len(label_map.get(k, [])) > 1 for k in refs):
                reason = "ambiguous duplicate table label"
            elif incomplete:
                # A match in another panel cannot settle a claim tied to incomplete evidence.
                if "partial" in incomplete:
                    partial_table_referenced = True
                reason = "At least one referenced table is " + " or ".join(incomplete) + ". Check the cited panels manually."
            if reason:
                claim.update(status="not_checked", reason=reason)
            else:
                for table in selected:
                    scale = 100 if unit == "percent" and kind == "estimate" and set(table["labels"]) & set(proportion_labels) else 1
                    for cell in table["numbers"]:
                        if cell["kind"] == kind and rounded_match(number, cell["raw"], scale):
                            claim["candidates"].append(dict(table_labels=table["labels"], table_file=table["file"], row=cell["row"], column=cell["column"], raw=cell["raw"], scale=scale, cell_unit=cell["unit"], unit_status="explicit_proportion_declaration" if scale == 100 else "manual_verification_required"))
                claim["status"] = "candidate_match" if claim["candidates"] else "unmatched"
                if not claim["candidates"]:
                    doc.finding("numbers", file, line, "No matching signed, same-kind cell in the parsed referenced table(s); inspect units, row, column, and source output.", claim=number)
            claims.append(claim)
    checked = sum(c["status"] != "not_checked" for c in claims)
    # Partial cell coverage can coexist with zero eligible claim comparisons.
    status = "checked_candidates_only" if checked else "not_checked"
    if partial_table_referenced or (checked and (doc.gaps or checked < len(claims))):
        status = "partial"
    return {"status": status, "detected_candidates": len(claims), "compared": checked, "candidate_matches": sum(c["status"] == "candidate_match" for c in claims), "unmatched": sum(c["status"] == "unmatched" for c in claims), "not_checked": len(claims) - checked, "claims": claims}


def scan(root, main, scope=None, abstract_limit=150, floats_at_end=False, table1_treated_control=False, proportion_labels=()):
    doc = Document(root, main)
    spans, gaps = environment_spans(doc.text)
    for offset, reason in gaps:
        doc.add_gap(*doc.location(offset), reason)
    definitions = [(m.start(), m.group(1).strip()) for m in LABEL.finditer(doc.text)]
    for span in spans:
        if span.name in TABULARRAY_ENVS and span.body_end is not None:
            definitions.extend(tabularray_labels(doc.text, span))
    definitions.sort()
    table_docs = tables(doc, spans, definitions)
    labels = {}
    for offset, key in definitions:
        labels.setdefault(key, []).append(offset)
        if len(labels[key]) > 1:
            doc.at("labels", offset, "Duplicate label: " + key)
    for match in REF.finditer(doc.text):
        for key in keys(match):
            if key not in labels:
                doc.at("references", match.start(), "Label not found in scanned sources: " + key)
    bibkeys, bibfiles = set(), []
    citations = list(CITE.finditer(doc.text))
    for match in BIB.finditer(doc.text):
        for name in keys(match):
            path, error = doc.resolve(name, root / doc.location(match.start())[0], (".bib",))
            if error:
                doc.add_gap(*doc.location(match.start()), "bibliography " + error + ": " + name)
                doc.at("bibliography", match.start(), "Bibliography " + error + ": " + name)
            else:
                bibfiles.append(path.relative_to(root).as_posix())
                bibkeys.update(re.findall(r"@(?!(?:comment|string|preamble)\b)[A-Za-z]+\s*[{(]\s*([^,\s]+)\s*,", strip_comments(doc.read(path)), re.I))
    # Also support literal thebibliography entries.
    bibkeys.update(re.findall(r"\\bibitem(?:\[[^\]]*\])?\{([^{}]+)\}", doc.text))
    if citations and not bibfiles and not bibkeys:
        doc.add_gap(*doc.location(citations[0].start()), "no readable declared bibliography or literal bibitems")
    for match in citations:
        for key in keys(match):
            if key != "*" and key not in bibkeys:
                doc.at("citations", match.start(), "Citation key not found in parsed declared bibliographies: " + key)
    graphic_paths = [""]
    for match in re.finditer(r"\\graphicspath\s*\{((?:\{[^{}]*\}\s*)+)\}", doc.text):
        graphic_paths.extend(re.findall(r"\{([^{}]*)\}", match.group(1)))
    for match in GRAPHIC.finditer(doc.text):
        found, reasons = set(), []
        for prefix in graphic_paths:
            path, error = doc.resolve(prefix + match.group(1), root / doc.location(match.start())[0], (".pdf", ".png", ".jpg", ".jpeg", ".eps", ".svg"))
            if path:
                found.add(path)
            else:
                reasons.append(error)
        if len(found) != 1:
            doc.at("graphics", match.start(), "Graphic path missing or ambiguous: " + match.group(1))
            doc.add_gap(*doc.location(match.start()), "graphic not resolved: " + match.group(1))
    scope_names = None
    if scope:
        scope_names = set()
        for item in scope:
            target = (root / item).resolve()
            if not inside(target, root):
                raise ValueError("scope escapes project root")
            name = target.relative_to(root).as_posix()
            if name not in doc.sources or target.suffix != ".tex":
                raise ValueError("scope is not a reachable TeX source: " + item)
            scope_names.add(name)
    text = mask_nonprose(doc.text, spans)
    prose = prose_view(text)
    for env, a, b, body_a, body_b in spans:
        if env == "abstract" and abstract_limit:
            words = re.findall(r"\b[\w'-]+\b", mask_math(re.sub(r"\\[A-Za-z]+(?:\{[^{}]*\})?", " ", text[body_a:body_b])))
            if len(words) > abstract_limit:
                doc.at("abstract_length", a, f"Approximate abstract length {len(words)} exceeds configured limit {abstract_limit}.")
        if floats_at_end and env.rstrip("*") in {"figure", "table"}:
            tail = prose[b:]
            tail = re.sub(r"\\[A-Za-z]+(?:\[[^\]]*\])?(?:\{[^{}]*\})?", " ", tail)
            if len(re.findall(r"\b[A-Za-z]{2,}\b", tail)) > 25:
                doc.at("optional_floats_at_end", a, "Prose follows this float; inspect the requested floats-at-end convention.")
    if table1_treated_control and table_docs:
        table = table_docs[0]
        header = " ".join(" ".join(r) for r in table["rows"][:2]).lower()
        if table["status"] != "parsed":
            doc.add_gap(table["file"], table["line"], "optional Table 1 convention not checked: " + table["status"] + " table")
        elif "treated" not in header or "control" not in header or any(len(r) != 3 for r in table["rows"] if len(r) > 1):
            doc.finding("optional_table1", table["file"], table["line"], "Inspect requested treated/control-only Table 1 convention (two data columns).")
    numerical = check_numbers(doc, prose, table_docs, scope_names, proportion_labels)
    findings = [f for f in doc.findings if not scope_names or f["file"] in scope_names]
    gaps = [g for g in doc.gaps if not scope_names or g["file"] in scope_names]
    return dict(schema_version=1, status="completed_advisory", main=main.relative_to(root).as_posix(), scope=sorted(scope_names) if scope_names else "reachable manuscript", sources=doc.sources,
                config=dict(abstract_limit=abstract_limit, floats_at_end=floats_at_end, table1_treated_control=table1_treated_control, proportion_tables=list(proportion_labels)),
                coverage=dict(source_graph="partial" if doc.gaps else "literal_sources_scanned", global_gaps=doc.gaps, scoped_gaps=gaps,
                              tables=dict(total=len(table_docs), parsed=sum(t["status"] == "parsed" for t in table_docs), partial=sum(t["status"] == "partial" for t in table_docs), unparsed=sum(t["status"] == "unparsed" for t in table_docs)),
                              declared_bibliographies=sorted(set(bibfiles)), numerical=numerical),
                tables=[{k: v for k, v in t.items() if k != "rows"} for t in table_docs], findings=findings, limitations=LIMITATIONS)


def markdown(report):
    coverage = report["coverage"]
    nums = coverage["numerical"]
    counts = coverage["tables"]
    lines = ["# Manuscript coherence — advisory", "", f"Scanned `{report['main']}`. No readiness verdict or result authorization.", "",
             f"- Source coverage is `{coverage['source_graph']}`. Files scanned — {len(report['sources'])}.",
             f"- Tables ({counts['total']} total) — {counts['parsed']} parsed, {counts['partial']} partial, {counts['unparsed']} unparsed.",
             f"- Numerical coverage is `{nums['status']}`. Compared {nums['compared']} of {nums['detected_candidates']} detected candidates. "
             f"{nums['unmatched']} unmatched and {nums['not_checked']} unchecked.",
             "", "## Findings", ""]
    lines.extend(f"- `{f['file']}:{f['line']}` [{f['check']}] {f['message']}" for f in report["findings"])
    if not report["findings"]:
        lines.append("No findings from the performed checks. Unchecked material remains unverified.")
    lines.extend(["", "## Coverage gaps", ""])
    lines.extend(f"- `{g['file']}:{g['line']}` {g['reason']}" for g in coverage["global_gaps"])
    lines.extend(f"- `{c['file']}:{c['line']}` `{c['raw']}` [not_checked] {c['reason']}" for c in nums["claims"] if c["status"] == "not_checked")
    if not coverage["global_gaps"] and not nums["not_checked"]:
        lines.append("No additional gaps detected within the literal scanner's limited scope.")
    lines.extend(["", "## Limits", ""] + ["- " + s for s in report["limitations"]])
    return "\n".join(lines) + "\n"


def report_path(root, name, suffix, inputs):
    path = root / name
    resolved = path.resolve()
    reports = root / "quality_reports"
    if reports.is_symlink() or not inside(resolved, reports) or resolved.suffix != suffix:
        raise ValueError("report must be a " + suffix + " file under project quality_reports/")
    for parent in [path] + list(path.parents):
        if parent == root:
            break
        if parent.is_symlink():
            raise ValueError("symlink report paths are not allowed")
    if resolved in inputs or (resolved.exists() and (not resolved.is_file() or resolved.stat().st_nlink != 1)):
        raise ValueError("report would overwrite an input or linked/non-file destination")
    return resolved


def write_report(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temp = tempfile.mkstemp(prefix=".coherence-", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(data)
        os.replace(temp, path)
    finally:
        if os.path.exists(temp):
            os.unlink(temp)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", default=".", help="Project root; all relative paths resolve here")
    parser.add_argument("--paper", help="Manuscript directory under root; defaults to project-layout.json")
    parser.add_argument("--main", help="Main TeX file, relative to --paper; defaults to the configured main")
    parser.add_argument("--scope", action="append", help="Reachable .tex path relative to root; repeatable. Definitions remain global.")
    parser.add_argument("--abstract-limit", type=int, default=150, help="Advisory approximate word limit; 0 disables")
    parser.add_argument("--floats-at-end", action="store_true", help="Opt-in house-style check")
    parser.add_argument("--table1-treated-control", action="store_true", help="Opt-in treated/control-only Table 1 convention")
    parser.add_argument("--proportion-table", action="append", default=[], metavar="LABEL", help="Declare estimate cells of this table as proportions for explicit percent/percentage-point prose conversion")
    parser.add_argument("--json", nargs="?", const="-", metavar="REPORT", help="JSON to stdout or a .json file under quality_reports/")
    parser.add_argument("--markdown", metavar="REPORT", help="Markdown report under quality_reports/")
    args = parser.parse_args(argv)
    try:
        root = Path(args.root).resolve(strict=True)
        layout = load_layout(root)
        main_path = (root / (args.paper or layout.directory) / (args.main or layout.main)).resolve(strict=True)
        if not root.is_dir() or not inside(main_path, root) or main_path.suffix != ".tex":
            raise ValueError("main must be a .tex file inside the project root")
        if args.abstract_limit < 0:
            raise ValueError("abstract limit cannot be negative")
        report = scan(root, main_path, args.scope, args.abstract_limit, args.floats_at_end, args.table1_treated_control, args.proportion_table)
        inputs = {root / name for name in report["sources"]}
        outputs = []
        if args.json and args.json != "-":
            outputs.append((report_path(root, args.json, ".json", inputs), json.dumps(report, indent=2, ensure_ascii=False) + "\n"))
        if args.markdown:
            outputs.append((report_path(root, args.markdown, ".md", inputs), markdown(report)))
        for path, data in outputs:
            write_report(path, data)
        print(json.dumps(report, indent=2, ensure_ascii=False) if args.json == "-" else markdown(report), end="\n" if args.json == "-" else "")
        return 0
    except (OSError, UnicodeError, ValueError, InvalidOperation) as exc:
        print("paper_coherence: " + str(exc), file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
