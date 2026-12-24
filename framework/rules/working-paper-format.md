---
paths:
  - "manuscript/**/*.tex"
  - "manuscript/latexmkrc"
---

# Working Paper Format Standard

Use these defaults for a new economics working paper. Preserve explicit project/journal formatting requirements when drafting or reviewing an existing paper. Load this rule for paper formatting and build checks; it does not apply to unrelated code or documentation.

Resolve the active requirements and `python3 scripts/project_layout.py show` before drafting, building or scoring. The project and target venue take precedence over every formatting example below. Where they differ, identify any unresolved submission requirement and preserve the current project configuration. Use the house choices for unspecified details in new papers. A house preference alone carries no deduction. All projects still require accurate claims, verified citations and traceable results.

## Document Class and Layout

- `\documentclass[12pt]{article}`
- Margins: 1 inch all sides
- Body text: `\doublespacing`
- References: `\singlespacing` or `\small`
- Page numbers centered in footer via `fancyhdr`

## Reference Preamble

This example assumes the default manuscript directory and root bibliography. Adjust the resource path relative to the build directory using the configured filename and capitalization.

```latex
\documentclass[12pt]{article}
% ====== Page Layout and Basic Formatting ======
\usepackage[left=1.0in,right=1.0in,top=1.0in,bottom=1.0in]{geometry}
\usepackage{setspace}
\doublespacing
\usepackage{fancyhdr}
\pagestyle{fancy}
\fancyhf{}
\fancyfoot[C]{\thepage}
\renewcommand{\headrulewidth}{0pt}

% ====== Typography and Fonts ======
\usepackage{lmodern}
\usepackage{microtype}
\usepackage[normalem]{ulem}
\usepackage[T1]{fontenc}

% ====== Section Styling ======
\usepackage{titlesec}
\usepackage[title]{appendix}
\usepackage{titling}
\pretitle{\begin{center}\large\bfseries}
\posttitle{\end{center}}
\preauthor{\begin{center}\normalsize}
\postauthor{\end{center}}
\predate{\begin{center}\normalsize}
\postdate{\end{center}}

% ====== Math Packages ======
\usepackage{amssymb, amsmath, amsfonts, mathtools}
\usepackage{dsfont}
\usepackage{amsthm}
\newtheorem{theorem}{Theorem}
\newtheorem{proposition}{Proposition}
\newtheorem{corollary}{Corollary}
\newtheorem{lemma}{Lemma}
\newtheorem{definition}{Definition}
\newtheorem{hyp}{Hypothesis}
\DeclareMathOperator*{\argmax}{arg\,max}
\DeclareMathOperator*{\argmin}{arg\,min}
\newcommand{\norm}[1]{\left\lVert #1 \right\rVert}
\newcommand{\1}[1]{\mathds{1}\left[#1\right]}

% ====== Table Packages ======
\usepackage{array, booktabs, makecell}
\usepackage[column=O]{cellspace} % Leave S to siunitx
\usepackage{siunitx}
\usepackage[flushleft]{threeparttable}
\usepackage{rotating, tabularx}
\usepackage{tabularray}
\UseTblrLibrary{booktabs, siunitx}

% ====== Figure and Caption Packages ======
\usepackage{graphicx, subcaption}
\usepackage{pdflscape, tikz}
\usepackage{caption}
\captionsetup{font=small, labelfont=bf, justification=justified}
\usepackage{float}

% ====== List Formatting ======
\usepackage{enumitem}

% ====== Bibliography and Citation (biblatex + biber) ======
\usepackage{xurl}
\usepackage{xcolor}
\definecolor{citationcolor}{RGB}{0, 127, 255}

\usepackage[backend=biber,
            style=authoryear,
            maxcitenames=3,
            mincitenames=1,
            maxbibnames=99,
            giveninits=true,
            uniquename=false,
            uniquelist=true,
            dashed=false,
            urldate=long,
            url=true,
            natbib=true]{biblatex}
\addbibresource{../Bibliography_base.bib}

% Citation color settings
\renewcommand*{\nameyeardelim}{\addcomma\space}
\DeclareCiteCommand{\cite}
  {\usebibmacro{prenote}}
  {\usebibmacro{citeindex}%
   \printtext[bibhyperref]{\color{citationcolor}\usebibmacro{cite}}}
  {\multicitedelim}
  {\usebibmacro{postnote}}
\DeclareCiteCommand{\parencite}[\mkbibparens]
  {\usebibmacro{prenote}}
  {\usebibmacro{citeindex}%
   \printtext[bibhyperref]{\color{citationcolor}\usebibmacro{cite}}}
  {\multicitedelim}
  {\usebibmacro{postnote}}

% ====== Custom Column Types ======
\newcolumntype{L}[1]{>{\raggedright\arraybackslash\hspace{0pt}}m{#1}}
\newcolumntype{C}[1]{>{\centering\arraybackslash\hspace{0pt}}m{#1}}
\newcolumntype{R}[1]{>{\raggedleft\arraybackslash\hspace{0pt}}m{#1}}

% ====== Footnote Settings ======
\interfootnotelinepenalty=10000
\setlength{\footnotesep}{0.5cm}

% ====== URL Bleeding Fixes ======
\setcounter{biburllcpenalty}{7000}
\setcounter{biburlucpenalty}{8000}
\setcounter{biburlnumpenalty}{9000}

% ====== Hyperref (loaded second-to-last) ======
\usepackage[hidelinks, breaklinks, colorlinks=true,
            linkcolor=citationcolor, citecolor=citationcolor,
            urlcolor=citationcolor]{hyperref}

% ====== Cleveref (loaded after hyperref) ======
\usepackage[nameinlink]{cleveref}
```

## Key Design Decisions

These are house defaults and optional refinements for the example preamble. Load only the table packages the manuscript uses.

| Choice | Standard | Rationale |
|--------|----------|-----------|
| `biblatex` + `biber` | Default | Replaces `natbib` + `bibtex`. More flexible, better Unicode, `natbib=true` preserves `\citet`/`\citep` |
| `fancyhdr` | Default | Clean centered page numbers, no header rule |
| `\doublespacing` | Default | Standard for working paper submissions |
| `booktabs` + `threeparttable` | Default | Professional tables with proper notes — see content-standards.md |
| `tabularray` | Default | Modern table engine with key-value interface. Use `tblr`/`talltblr` for new tables; `tabular` + `threeparttable` still accepted for R-generated output |
| `hyperref` loaded second-to-last | Default | Avoids conflicts with other packages |
| `cleveref` loaded after `hyperref` | Default | Auto-generates "Figure 1", "Table 2" from `\cref{}` — eliminates `Figure~\ref{}` boilerplate |
| `lmodern` | Recommended | Clean Latin Modern font; Computer Modern also acceptable |
| `microtype` | Default | Improved character spacing and margin kerning — standard for modern LaTeX |
| Citation color `(0,127,255)` | Recommended | Azure — visible but professional. Can be customized |
| `captionsetup` | Recommended | Small font, bold labels — improves appearance |
| `hidelinks` in `hyperref` | Recommended | No colored boxes around links; aesthetic preference |

## Title Page Format

```latex
\title{Paper Title\thanks{Acknowledgments footnote.}}

\author{
Author One\thanks{Affiliation and email.} \quad
Author Two\thanks{Affiliation.} \quad
Author Three\thanks{Affiliation.}
}

\date{\today}
```

For this title style, use `\maketitle` with `\pretitle` for weight, `\quad` between authors and `\thanks` for affiliations.
- Suppress page number on title page: `\thispagestyle{empty}`
- Reset page counter after title page: `\newpage \setcounter{page}{1}`

## Abstract and Metadata

```latex
\begin{abstract}
\noindent \singlespacing
Abstract text here.
\end{abstract}

\vspace{1em}
\noindent \textbf{JEL Codes:} X00, Y00

\vspace{0.5em}
\noindent \textbf{Keywords:} keyword one, keyword two
```

- In this layout, use `\noindent` and `\singlespacing`
- Abstract should be 150 words or fewer
- JEL codes and keywords follow the abstract, outside `\begin{abstract}`
- Aim for a single title page

## Section Structure

Standard economics paper order:
1. Introduction
2. Background / Institutional Setting (if needed)
3. Literature Review (or combined with Introduction)
4. Data
5. Empirical Strategy / Methodology
6. Results
7. Discussion (if separate from Results)
8. Robustness (if separate section)
9. Conclusion

Each section uses `\section{}` with `\label{sec:name}`. Subsections use `\subsection{}`.

## Tables and Figures

- Tables and figures placed inline (modern standard)
- **Hand-written tables:** prefer `tblr` / `talltblr` (tabularray) with key-value interface for captions, notes, and rules
- **Generated tables:** continue exporting bare `tabular` (booktabs rules). Wrap with `threeparttable` in `main.tex`
- `\captionsetup` handles caption styling globally — no manual `\small` on captions
- Use `booktabs` rules (`\toprule`, `\midrule`, `\bottomrule`) — never `\hline`
- Generated `.tex` files contain bare `tabular` only — no `\begin{table}`, `\caption`, or notes

## Bibliography

```latex
\clearpage
\small \printbibliography
```

Use `\printbibliography` with this example. For a BibTeX journal style, preserve the journal's `\bibliographystyle` and use the configured stem in `\bibliography{...}` without the `.bib` extension. For example, `sources/journal.bib` at the project root and a build in `draft/` give `\bibliography{../sources/journal}`. Respect project search paths.

## Compilation

Run `python3 scripts/project_layout.py compile` at the project root. The helper runs `latexmk` in the configured manuscript directory. Keep the project engine, bibliography backend and `latexmkrc`. Inspect the exit status, new output and log for missing citations, references and inputs. If a required tool is missing, report that check pending unless a project-supported equivalent build succeeds.

Working-draft synchronization follows `framework/overleaf.md`. Prepare a selected-file preview and obtain explicit PI approval for each exact push. Writing or compiling the paper never authorizes uploading it.

## Review

Use `framework/skills/review/templates/manuscript-review-8-categories.md` and `framework/skills/review/config/scoring-rubrics.md`. Cite the governing project or journal requirement for any format deduction. Report unresolved citations, failed builds and defects in the evidence separately.
