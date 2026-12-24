# Talk Skill -- Gotchas

Known failure points and edge cases for presentation creation.

- Follow INV-20 and INV-21 for notation and claims. For an approved outline before a manuscript exists, verify claims against the outline and supporting evidence. Identify any pending paper comparison.
- Beamer `\pause` within `itemize` can cause spacing issues -- use `\onslide` for complex reveals.
- The job market talk is the most important format. Allocate time for iteration.
- Talk scoring is advisory to the paper aggregate. Required talk checks and critical fixes still govern whether the talk is complete.
- The Beamer scaffold does not define project-specific environments. Inspect the project's preamble and build configuration. Resolve asset paths from the actual deck directory.
- `aspectratio=169` is standard for modern projectors. Only use 4:3 if specifically requested.
