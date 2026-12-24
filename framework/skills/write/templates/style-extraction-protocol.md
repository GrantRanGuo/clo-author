# Style Extraction Protocol

How to extract a personal writing voice from a corpus of the user's prior papers and produce `framework/references/personal-style-guide.md`.

This protocol is activated by `/write style-guide [paper-dir]`.

---

## Protocol

### 1. Discover Corpus

List `.tex` and `.pdf` files in the authorized target directory. With one paper, produce a provisional profile and disclose that the sample cannot establish stable author-wide patterns. With no readable paper, report the missing corpus and leave extraction pending; do not block unrelated drafting. Honor an explicit user requirement for a larger calibration corpus.

### 2. Sample Strategically

For each paper:
- Full introduction
- First two paragraphs of each major section (Strategy, Data, Results, Conclusion)
- Abstract and conclusion
- Up to 5--10 results-section paragraphs, recording the selected locations and sampling method so the profile can be checked

This keeps context usage bounded while capturing voice variation across sections.

### 3. Extract Patterns

Compute or observe:

- **Sentence length:** median, 10th percentile, 90th percentile (in words)
- **Voice:** passive-voice frequency, first-person-plural frequency
- **Punctuation signatures:** em dash rate per paragraph, semicolon usage, parenthetical frequency
- **Paragraph openings:** the 3--5 most common opening patterns, with quoted examples
- **Paragraph closings:** same
- **Section openings:** how introductions open, how strategy sections open, how results sections open
- **Lexicon used:** recurring content words and phrases (not function words) -- quote examples
- **Lexicon absent from the sample:** record tested terms and sample coverage; absence alone does not establish that the author deliberately avoids a word
- **Hedging patterns:** what hedges appear and in what contexts
- **Comparison patterns:** how the author compares their estimate to prior estimates
- **Citation split:** textual vs. parenthetical ratio, papers-per-claim
- **Tone markers:** self-deprecating? bold? dry? confident? -- with quoted evidence

### 4. Write to `framework/references/personal-style-guide.md`

Fill every section of the template. For each pattern, include at least one quoted example from the corpus. If a section has no evidence, write `[insufficient corpus evidence]`.

### 5. Self-Citation Check

Scan the sampled papers for `\cite{}`, `\citet{}`, `\citep{}` commands referencing the author's own prior work. List any citation keys found. Cross-check each against the project bibliography from `python3 scripts/project_layout.py show`. If any self-citation keys are missing from the bib, include a `## Self-Citation Gaps` appendix in the style guide output listing them -- so future `/write` calls don't invent or drop those references.

### 6. Present Summary

Present the extracted voice, corpus coverage, and any self-citation gaps. A requested extraction authorizes the profile within that scope; add an activation pause only when the user requested one. Do not silently replace an unrelated existing customization.

---

## Rules for Style Extraction

- **Ground every claim in the corpus.** No invented patterns.
- **Quote, don't paraphrase.** Examples are verbatim excerpts with paper filename.
- **Extract, don't prescribe.** Record what the author does, not what you think is good style.
- **Don't duplicate `domain-profile.md`.** Voice, not field conventions.
- **Keep sampling auditable.** For a large corpus, select a representative sample and record coverage; honor an explicit request for exhaustive analysis rather than silently truncating it.

---

## What Extraction Mode Does NOT Do

- Does NOT draft any paper content
- Does NOT edit any paper files
- Does NOT invent style rules the corpus does not support
- Does NOT apply the guide -- that happens on the next `/write` call in drafting mode
