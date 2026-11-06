#!/usr/bin/env python3
"""Advisory English prose counts from LaTeX, using canonical framework resources.

Adapted from hugosantanna/clo-author (MIT), commit 142c9f7.
See framework/third_party/clo-author/. No source writes or automatic deductions.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import re
import statistics
import sys

from paper_coherence import inside, lex_tex, mask_math, source_text

PATTERNS = "framework/skills/write/templates/cleanup-patterns.md"
STYLE_GUIDE = "framework/references/personal-style-guide.md"
WORDS_PER_PAGE = 300
WORD = re.compile(r"[A-Za-z]+(?:['’][A-Za-z]+)*|\d+(?:[.,]\d+)*")


def read(root, path):
    path = path.resolve()
    if not inside(path, root):
        raise ValueError("source escapes project root: " + str(path))
    if path.stat().st_size > 4_000_000:
        raise ValueError("source exceeds 4 MB scan limit: " + str(path))
    return path.read_text(encoding="utf-8")


def load_resources(root):
    lists = {"ai_vocabulary": None, "stacked_hedging": None, "filler": None}
    resources, gaps = {}, []
    target = None
    for name in (PATTERNS, STYLE_GUIDE):
        path = root / name
        if not path.is_file():
            resources[name] = {"status": "missing"}
            gaps.append("Missing canonical resource: " + name)
            continue
        text = read(root, path)
        resources[name] = {"status": "read", "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}
        if name == STYLE_GUIDE:
            match = re.search(r"Median sentence length \(words\)\s*\|\s*(\d+(?:\.\d+)?)\s*\|", text)
            target = float(match.group(1)) if match else None
            resources[name]["calibration"] = "set" if target is not None else "not_set"
            continue
        match = re.search(r"\*\*AI vocabulary\*\*\s*--\s*([^\n]+)", text)
        if match:
            lists["ai_vocabulary"] = [term.strip().lower() for term in match.group(1).split(",") if term.strip()]
        else:
            gaps.append("AI vocabulary list was not recognized in " + name)
        filler = []
        section = re.search(r"(?im)^## Filler Phrases\s*\n([\s\S]*?)(?=^## |\Z)", text)
        if section:
            filler.extend(re.findall(r'"([^"\n]+)"', section.group(1)))
        for match in re.finditer(r"\*\*(?:Filler phrases|Meta-commentary)\*\*\s*--\s*([^\n]+)", text):
            filler.extend(re.findall(r'"([^"\n]+)"', match.group(1)))
        if filler:
            lists["filler"] = sorted({s.rstrip(". …").lower() for s in filler if s.rstrip(". …")})
        else:
            gaps.append("Filler phrase list was not recognized in " + name)
        match = re.search(r"\*\*Excessive hedging\*\*\s*--\s*([^\n]+)", text)
        if match:
            lists["stacked_hedging"] = [s.rstrip(". …").lower() for s in re.findall(r'"([^"\n]+)"', match.group(1))]
        if not lists["stacked_hedging"]:
            lists["stacked_hedging"] = None
            gaps.append("Stacked-hedging phrases were not recognized in " + name)
    return lists, target, resources, gaps


def prose_from_tex(text):
    text = source_text(text)
    begin = re.search(r"\\begin\{document\}", text)
    if begin:
        text = text[begin.end():]
    text = text.split(r"\end{document}", 1)[0]
    text = re.sub(r"\\begin\{(table\*?|figure\*?|tabular\*?|tabularx|longtable|tblr|longtblr|equation\*?|align\*?|alignat\*?|gather\*?|multline\*?)\}.*?\\end\{\1\}", " ", text, flags=re.S)
    text = mask_math(text)
    text = re.sub(r"\\(?:cite[a-zA-Z]*|textcite|parencite|autocite|cref|Cref|ref|eqref|pageref|label|input|include|subfile|includegraphics|bibliography|addbibresource)\*?(?:\s*\[[^\]]*\])*\s*\{[^{}]*\}", " ", text)
    text = re.sub(r"\\(?:begin|end)\{[^{}]*\}", " ", text)
    text = re.sub(r"\\(?:section|subsection|subsubsection|chapter|title|author|date)\*?(?:\[[^\]]*\])?\s*\{[^{}]*\}", " ", text)
    text = text.replace("---", " — ").replace(r"\textemdash", " — ")
    text = re.sub(r"\\[A-Za-z@]+\*?", " ", text)
    return re.sub(r"[ \t]+", " ", re.sub(r"[{}~]", " ", text)).strip()


def sentences(prose):
    text = re.sub(r"\s+", " ", prose)
    text = re.sub(r"\b(?:e\.g\.|i\.e\.|et al\.|cf\.|vs\.|Fig\.|Eq\.|Sec\.|No\.)", lambda m: m.group(0).replace(".", "<dot>"), text)
    return [s.replace("<dot>", ".").strip() for s in re.split(r"(?<=[.!?])\s+(?=[A-Za-z\"'(])", text) if WORD.search(s)]


def measure(files, root, language="auto"):
    lists, target, resources, gaps = load_resources(root)
    texts = [read(root, f) for f in files]
    prose = "\n".join(prose_from_tex(text) for text in texts)
    unsupported = language == "other" or bool(re.search(r"[\u3400-\u9fff\u3040-\u30ff\uac00-\ud7af]", prose))
    report = dict(schema_version=1, status="completed_advisory", language="unsupported_or_mixed" if unsupported else "english_declared" if language == "en" else "english_heuristic",
                  files=[f.relative_to(root).as_posix() for f in files],
                  source_hashes={f.relative_to(root).as_posix(): hashlib.sha256(f.read_bytes()).hexdigest() for f in files},
                  resources=resources, gaps=gaps, metrics=None,
                  limitations=["Approximate source-text counts, not rendered PDF measurements or an authorship detector.",
                               "Directory input scans selected .tex files individually; it does not expand includes. Listed files define coverage.",
                               "English tokenization and sentence splitting are heuristic. Use --language other for unsupported languages; automatic detection is limited.",
                               "Phrase hits require editorial context. Preserve meaningful uncertainty; do not deduct a score or remove hedging automatically."])
    if any(re.search(r"\\(?:newcommand|renewcommand|providecommand|def\b|if[a-zA-Z]*\b)", text) for text in texts):
        gaps.append("Macros and conditionals are not evaluated; extracted prose may be incomplete.")
    for file, text in zip(files, texts):
        for offset, reason in lex_tex(text, mask_verbatim=True)[1]:
            gaps.append(f"{file.relative_to(root).as_posix()}:{text.count(chr(10), 0, offset) + 1}: {reason}")
    if unsupported:
        gaps.append("English metrics not calculated for unsupported/mixed-language prose.")
        return report
    lengths = [len(WORD.findall(s)) for s in sentences(prose)]
    words = len(WORD.findall(prose))
    lower = prose.lower().replace("’", "'")
    hits = {}
    for group, terms in lists.items():
        if terms is None:
            hits[group] = None
            continue
        counts = {}
        for term in terms:
            pattern = r"(?<!\w)" + re.escape(term.replace("’", "'")).replace(r"\ ", r"\s+") + r"(?!\w)"
            count = len(re.findall(pattern, lower))
            if count:
                counts[term] = count
        hits[group] = counts
    mid = statistics.median(lengths) if lengths else None
    report["metrics"] = dict(words=words, sentences=len(lengths), sentence_length=dict(median=mid,
                             p10=sorted(lengths)[len(lengths) // 10] if lengths else None,
                             p90=sorted(lengths)[min(len(lengths) - 1, len(lengths) * 9 // 10)] if lengths else None,
                             sd=round(statistics.pstdev(lengths), 2) if lengths else None,
                             style_guide_median=target, off_by=round(mid - target, 2) if mid is not None and target is not None else None),
                             em_dashes=dict(count=prose.count("—"), per_300_words=round(prose.count("—") * WORDS_PER_PAGE / words, 2) if words else None), hits=hits)
    if not words:
        gaps.append("No English prose tokens extracted; sentence/style metrics are not informative.")
    return report


def render(report):
    lines = ["# Style metrics — advisory", "", f"Language: {report['language']}; {len(report['files'])} selected file(s).", ""]
    metrics = report["metrics"]
    if metrics is None:
        lines.append("English metrics not calculated.")
    else:
        lines.extend([f"- Words: {metrics['words']}; sentences: {metrics['sentences']}.",
                      f"- Sentence length: {json.dumps(metrics['sentence_length'])}",
                      f"- Em dashes: {metrics['em_dashes']['count']}; per 300 words: {metrics['em_dashes']['per_300_words']}."])
        for group, hits in metrics["hits"].items():
            lines.append(f"- {group}: " + ("not checked (resource missing/unrecognized)" if hits is None else json.dumps(hits, ensure_ascii=False)))
    lines.extend(["", "Coverage: " + ", ".join(report["files"]), ""])
    lines.extend("- " + g for g in report["gaps"])
    lines.extend(["", "No automatic deductions. Interpret phrase hits in context and preserve meaningful uncertainty."])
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
