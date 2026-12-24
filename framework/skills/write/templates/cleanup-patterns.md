# Editing for clarity and precision

Read the passage in context. What should the reader learn, and which words carry the argument? Edit within the user's scope when you can identify a gain in clarity, precision or fidelity to the author's voice. A passage can need no changes.

Follow the user's instructions and applicable project and venue requirements. Preserve the draft's established voice and use a populated personal guide where it applies. A preference such as “use we for the authors' own choices” can guide an edit. A corpus median describes the sample. For unspecified prose, use the Journal of Finance default in `framework/rules/content-standards.md`.

## What would the change accomplish?

| Passage or observation | Editorial decision |
|---|---|
| “Book leverage is debt divided by assets.” | Keep the defined term. Repeating “book leverage” can prevent confusion with market leverage. |
| “We leverage the filings.” | If the reader needs to know what the authors did, name the operation supported by the methods. Check whether they linked records, extracted a measure or did something else. |
| “The decline may reflect weaker demand.” | Keep “may” when other explanations remain plausible. Changing it to “reflects” would strengthen the claim. |
| “This remarkable result proves the mechanism.” | Check the design and evidence. If several mechanisms fit, explain what the comparison establishes and what remains unresolved. |
| The abstract exceeds a suggested word count. | Check for a binding project or venue limit and its counting convention before calling this a violation. |

Preserve mathematical definitions, estimator names, citations, formal register and meaningful uncertainty. After an edit, reread the surrounding text and check that the claim, its scope and its support still agree.

## Filler Phrases

Try reading the sentence without the phrase. Keep any qualification that changes what the reader can infer.

- "interestingly"
- "it is worth noting"
- "arguably"
- "it is important to note"
- "it should be noted"
- "needless to say"

---

## Editing prompts

- **Contribution and scope.** Does the sentence explain why the result matters? Check promotional claims, broad generalizations and causal verbs against the design, sample and supporting evidence.
- **Attribution.** Can the reader tell whose finding supports the claim? For “research suggests,” check the actual sources and preserve the contribution each citation makes.
- **Precision.** Prefer a direct verb when a string of nouns obscures who did what. Keep technical nouns and parallel phrasing when they help the reader compare specifications.
- **Excessive hedging** -- "it may potentially be the case that..." can often become “may.” Keep distinct qualifications about the estimate and its interpretation.
- **Pacing.** If an aside separates the subject from the central result, try moving it. Sentence length, opening words and em dashes alone give no reason to rewrite.
- **Filler phrases** -- "It's important to note that...", "It bears mentioning that..." can delay the main point. Check whether the phrase signals an important exception.
- **Meta-commentary** -- "This section discusses...", "We now turn to..." may orient readers after a long derivation. Shorten a transition or summary when it merely repeats the adjacent sentence.

## Advisory counts

`scripts/style_metrics.py` reads the legacy label below. Each match is a prompt to read the sentence. Counts cannot establish authorship or warrant a deduction.

**AI vocabulary** -- additionally, delve, foster, garner, interplay, tapestry, underscore, landscape, nuanced, leverage, multifaceted, holistic
