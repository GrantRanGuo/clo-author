#!/usr/bin/env python3
"""Advisory English prose counts from LaTeX, using canonical framework resources.

Adapted from hugosantanna/clo-author (MIT), commit 142c9f7.
See framework/third_party/clo-author/. No source writes or automatic deductions.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
from pathlib import Path
import re
import statistics
import sys

from paper_coherence import (UNPARSED_TABLE_ENVS, blank, environment_spans, inside,
                             lex_tex, mask_math, mask_nonprose, source_text)

PATTERNS = "framework/skills/write/templates/cleanup-patterns.md"
STYLE_GUIDE = "framework/references/personal-style-guide.md"
WORDS_PER_PAGE = 300
WORD = re.compile(r"[A-Za-z]+(?:['’][A-Za-z]+)*|\d+(?:[.,]\d+)*")
HIT_LABELS = {"ai_vocabulary": "Vocabulary matches", "stacked_hedging": "Qualifier sequences",
              "filler": "Possible filler phrases"}


def read(root, path):
    path = path.resolve()
    if not inside(path, root):
        raise ValueError("source escapes project root: " + str(path))
    if path.stat().st_size > 4_000_000:
        raise ValueError("source exceeds 4 MB scan limit: " + str(path))
    return path.read_text(encoding="utf-8")


def guide_median(text, gaps):
    rows = re.findall(r"(?m)^[ \t]*\|?[ \t]*Median sentence length \(words\)[ \t]*\|"
                      r"[ \t]*([-+]?\d+(?:\.\d+)?)[ \t]*(?:\||$)", text)
    values = {float(value) for value in rows}
    if len(values) == 1:
        value = next(iter(values))
        if math.isfinite(value) and value > 0:
            return value
    if rows:
        gaps.append("Invalid or conflicting guide medians. Sentence length comparison unavailable.")
    return None


def phrase_lists(text):
    def prompt(label):
        # A blank entry must not consume the next prompt or heading.
        match = re.search(r"\*\*" + re.escape(label) + r"\*\*[ \t]*--[ \t]*([^\n]*)", text)
        return match.group(1) if match else ""

    def quoted(block):
        phrases = {s.strip().rstrip(". …").lower() for s in re.findall(r'"([^"\n]+)"', block)}
        return phrases - {""}

    terms = {s.strip().lower() for s in prompt("AI vocabulary").split(",") if s.strip()}
    section = re.search(r"(?ims)^## Filler Phrases[ \t]*\n(.*?)(?=^## |\Z)", text)
    filler = quoted(section.group(1)) if section else set()
    if filler:
        # Inline examples supplement the main list and cannot establish coverage on their own.
        filler.update(quoted(prompt("Filler phrases")))
        filler.update(quoted(prompt("Meta-commentary")))
    return {"ai_vocabulary": sorted(terms) or None,
            "stacked_hedging": sorted(quoted(prompt("Excessive hedging"))) or None,
            "filler": sorted(filler) or None}


def load_resources(root):
    lists = dict.fromkeys(HIT_LABELS)
    resources, gaps = {}, []
    median = None
    for name in (PATTERNS, STYLE_GUIDE):
        path = root / name
        if not path.is_file():
            resources[name] = {"status": "missing"}
            gaps.append("Missing canonical resource: " + name)
            continue
        text = read(root, path)
        resources[name] = {"status": "read", "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}
        # Ignore HTML comments and fenced examples in the two Markdown resources.
        text = re.sub(r"(?ms)<!--.*?(?:-->|\Z)|^ {0,3}(`{3,}|~{3,})[^\n]*\n.*?(?:^ {0,3}\1[ \t]*$|\Z)", "", text)
        if name == STYLE_GUIDE:
            median = guide_median(text, gaps)
            resources[name]["calibration"] = "set" if median is not None else "not_set"
            continue
        lists = phrase_lists(text)
        for group, terms in lists.items():
            if terms is None:
                gaps.append(f"{HIT_LABELS[group]} not checked. Missing or empty list in {name}")
    return lists, median, resources, gaps


def prose_from_tex(text, gaps=None):
    text = source_text(text)
    begin = re.search(r"\\begin\{document\}", text)
    if begin:
        text = blank(text[:begin.end()]) + text[begin.end():]
    text = text.split(r"\end{document}", 1)[0]
    spans, issues = environment_spans(text)
    if gaps is not None:
        gaps.extend(issues)
        gaps.extend((s.start, f"{s.name} cells excluded from prose. Table syntax unparsed.")
                    for s in spans if s.name in UNPARSED_TABLE_ENVS)
    text = mask_math(mask_nonprose(text, spans))
    text = re.sub(r"\\(?:cite[a-zA-Z]*|textcite|parencite|autocite|cref|Cref|ref|eqref|pageref|label|input|include|subfile|includegraphics|bibliography|addbibresource)\*?(?:\s*\[[^\]]*\])*\s*\{[^{}]*\}", " ", text)
    text = re.sub(r"\\(?:begin|end)\{[^{}]*\}", " ", text)
    text = re.sub(r"\\(?:section|subsection|subsubsection|chapter|title|author|date)\*?(?:\[[^\]]*\])?\s*\{[^{}]*\}", " ", text)
    text = text.replace("---", " — ").replace(r"\textemdash", " — ")
    text = re.sub(r"\\par\b", "\n\n", text)
    text = re.sub(r"\\[A-Za-z@]+\*?", " ", text)
    return re.sub(r"[ \t]+", " ", re.sub(r"[{}~]", " ", text)).strip()


def sentences(prose):
    text = re.sub(r"\s+", " ", prose)
    text = re.sub(r"\b(?:e\.g\.|i\.e\.|et al\.|cf\.|vs\.|Fig\.|Eq\.|Sec\.|No\.)", lambda m: m.group(0).replace(".", "<dot>"), text)
    return [s.replace("<dot>", ".").strip() for s in re.split(r"(?<=[.!?])\s+(?=[A-Za-z\"'(])", text) if WORD.search(s)]


def measure(files, root, language="auto"):
    lists, median, resources, gaps = load_resources(root)
    texts = [read(root, f) for f in files]
    passages = []
    for file, text in zip(files, texts):
        issues = lex_tex(text, mask_verbatim=True)[1]
        passages.append(prose_from_tex(text, issues))
        for offset, reason in issues:
            gaps.append(f"{file.relative_to(root).as_posix()}:{text.count(chr(10), 0, offset) + 1}: {reason}")
    prose = "\n".join(passages)
    unsupported = language == "other" or bool(re.search(r"[\u3400-\u9fff\u3040-\u30ff\uac00-\ud7af]", prose))
    report = dict(schema_version=1, status="completed_advisory", language="unsupported_or_mixed" if unsupported else "english_declared" if language == "en" else "english_heuristic",
                  files=[f.relative_to(root).as_posix() for f in files],
                  source_hashes={f.relative_to(root).as_posix(): hashlib.sha256(f.read_bytes()).hexdigest() for f in files},
                  resources=resources, gaps=gaps, metrics=None,
                  limitations=["Counts estimate source text. They cannot measure rendered pages or establish authorship.",
                               "Selected files are scanned individually without expanding includes. Phrases and sentences stop at file and paragraph boundaries.",
                               "English tokenization, sentence splitting and language detection are heuristic. Use --language other for unsupported languages.",
                               "hits.ai_vocabulary is a legacy name for vocabulary matches. off_by is the observed median minus the guide median.",
                               "No automatic deductions. Check the passage in context and preserve technical terms and meaningful uncertainty."])
    if any(re.search(r"\\(?:newcommand|renewcommand|providecommand|def\b|if[a-zA-Z]*\b)", text) for text in texts):
        gaps.append("Macros and conditionals are not evaluated; extracted prose may be incomplete.")
    if unsupported:
        gaps.append("English metrics not calculated for unsupported/mixed-language prose.")
        return report
    paragraphs = [p for passage in passages for p in re.split(r"\n[ \t]*\n", passage) if p.strip()]
    lengths = [len(WORD.findall(s)) for p in paragraphs for s in sentences(p)]
    words = len(WORD.findall(prose))
    lower = [p.lower().replace("’", "'") for p in paragraphs]
    hits = {}
    for group, terms in lists.items():
        if terms is None:
            hits[group] = None
            continue
        counts = {}
        for term in terms:
            pattern = r"(?<!\w)" + re.escape(term.replace("’", "'")).replace(r"\ ", r"\s+") + r"(?!\w)"
            match = re.compile(pattern)
            count = sum(len(match.findall(p)) for p in lower)
            if count:
                counts[term] = count
        hits[group] = counts
    mid = statistics.median(lengths) if lengths else None
    report["metrics"] = dict(words=words, sentences=len(lengths), sentence_length=dict(median=mid,
                             p10=sorted(lengths)[len(lengths) // 10] if lengths else None,
                             p90=sorted(lengths)[min(len(lengths) - 1, len(lengths) * 9 // 10)] if lengths else None,
                             sd=round(statistics.pstdev(lengths), 2) if lengths else None,
                             style_guide_median=median, off_by=round(mid - median, 2) if mid is not None and median is not None else None),
                             em_dashes=dict(count=prose.count("—"), per_300_words=round(prose.count("—") * WORDS_PER_PAGE / words, 2) if words else None), hits=hits)
    if not words:
        gaps.append("No English prose tokens extracted; sentence/style metrics are not informative.")
    return report


def render(report):
    lines = ["# Style metrics — advisory", "", f"Language: {report['language']}. Selected files: {len(report['files'])}.", ""]
    metrics = report["metrics"]
    if metrics is None:
        lines.append("English metrics not calculated.")
    else:
        lengths = metrics["sentence_length"]
        lines.append(f"- Words: {metrics['words']}. Sentences: {metrics['sentences']}.")
        if lengths["median"] is not None:
            lines.append(f"- Sentence length in words (median {lengths['median']}, 10th–90th percentiles "
                         f"{lengths['p10']}–{lengths['p90']}, standard deviation {lengths['sd']}).")
            if lengths["off_by"] is not None:
                lines.append(f"- Guide median: {lengths['style_guide_median']:g} words. "
                             f"Observed minus guide: {lengths['off_by']:+g} words. This comparison is descriptive.")
            else:
                lines.append("- No single guide median available for comparison.")
        dashes = metrics["em_dashes"]
        rate = f" ({dashes['per_300_words']} per 300 words)" if dashes["per_300_words"] is not None else ""
        lines.append(f"- Em dashes: {dashes['count']}{rate}.")
        for group, hits in metrics["hits"].items():
            if hits is None:
                counts = "not checked (list unavailable)"
            else:
                counts = ", ".join(f"{term} ({count})" for term, count in hits.items()) or "no matches"
            lines.append(f"- {HIT_LABELS[group]}: {counts}.")
    lines.extend(["", "Coverage: " + ", ".join(report["files"]), ""])
    lines.extend("- " + g for g in report["gaps"])
    lines.extend(["", "No automatic deductions. Counts cannot establish authorship. Check the passage in context "
                  "and preserve technical terms and meaningful uncertainty."])
    return "\n".join(lines)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("target", help=".tex file or directory, relative to --root; directories use sections/ when present")
    parser.add_argument("--root", default=".")
    parser.add_argument("--json", action="store_true", help="Print JSON to stdout")
    parser.add_argument("--language", choices=("auto", "en", "other"), default="auto")
    args = parser.parse_args(argv)
    try:
        root = Path(args.root).resolve(strict=True)
        target = (root / args.target).resolve(strict=True)
        if not root.is_dir() or not inside(target, root):
            raise ValueError("target must be inside the project root")
        if target.is_dir():
            selected = target / "sections" if (target / "sections").is_dir() else target
            files = sorted(set(p.resolve() for p in selected.rglob("*.tex")))
        else:
            files = [target] if target.suffix == ".tex" else []
        if not files:
            raise ValueError("no .tex sources at target")
        if len(files) > 1000 or sum(f.stat().st_size for f in files) > 20_000_000:
            raise ValueError("selected sources exceed scan limit (1000 files / 20 MB)")
        report = measure(files, root, args.language)
        print(json.dumps(report, indent=2, ensure_ascii=False) if args.json else render(report))
        return 0
    except (OSError, UnicodeError, ValueError) as exc:
        print("style_metrics: " + str(exc), file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
