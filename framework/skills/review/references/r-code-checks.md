# R Review Checks

Load only when the reviewed artifact uses R. These checks supplement the language-neutral 16-category checklist; `framework/rules/language-policy.md` determines R's role in the project.

- Use informative conditions or `message()` for status, without decorative console output. Do not require a seed for deterministic code.
- For stochastic code, declare reproducible RNG state and parallel streams (`future.seed` or a suitable stream scheme such as L'Ecuyer-CMRG).
- Load dependencies explicitly, use portable project-relative paths, and create required output directories. Avoid global `setwd()` or `rm(list = ls())` as a substitute for an isolated session.
- Use a tolerance such as `all.equal()` for approximate numeric comparison. Check probability/log/inverse-link domains and unexpected `NA`/`NaN`/`Inf` results.
- Check `1:n` when `n` can be zero; use `seq_len(n)` where appropriate. Preallocate or use list accumulation when repeated concatenation would copy growing objects.
- Document nontrivial function inputs and returns, validate consequential preconditions, and avoid hidden `<<-` mutations. Apply Roxygen documentation where the project uses it.
- Check `sapply()` simplification when return shape is assumed; use stable return types. Avoid `attach()` namespace ambiguity and mutable `T`/`F` aliases.
- For ggplot figures, use a consistent theme, readable labels, explicit export dimensions, and manuscript captions rather than duplicated internal titles.
- Save RDS objects when a downstream R renderer or reproducibility requirement consumes them. Do not demand RDS for unused transient objects or another language's pipeline.
- Verify optimizer/simulation failures, report failed replications, and clean up parallel backends and resources on exit.

Report the observed consequence and severity. A stylistic preference is not automatically a numerical defect.
