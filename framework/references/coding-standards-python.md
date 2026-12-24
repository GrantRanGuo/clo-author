# Coding Standards: Python

These standards apply to all Python code produced by the Coder agent. Derived from C++ Core Guidelines engineering discipline, adapted for Python in empirical economics. The coder-critic enforces these rules.

---

## 1. Runtime and Dependencies

- **Python >= 3.11** (`tomllib`, improved error messages, `ExceptionGroup`)
- **`conda`** (preferred) or **`venv`** for environments
- `environment.yml` or `requirements.txt` committed, versions pinned
- No `pip install` inside scripts

### Core Stack

| Package | Purpose |
|---------|---------|
| `numpy` | Array operations, linear algebra |
| `scipy` | Statistical distributions, optimization |
| `pandas` | Panel data manipulation |
| `matplotlib` | All figures |
| `joblib` | Parallel bootstrap/simulation |
| `statsmodels` | Auxiliary regression tools |
| `linearmodels` | Panel models, IV, fixed effects |

### Prohibited

| Package | Reason | Replacement |
|---------|--------|-------------|
| `sklearn` for inference | Not designed for causal inference | Custom or `statsmodels` |
| `plotly` / `seaborn` for paper figures | PDF output issues, non-standard for econ | `matplotlib` |

---

## 2. Naming Conventions

| Element | Convention | Example |
|---------|-----------|---------|
| Files / modules | `snake_case.py` | `estimation.py` |
| Functions | `snake_case` | `estimate_att()` |
| Variables | `snake_case` | `n_obs`, `y_grid` |
| Constants | `UPPER_SNAKE_CASE` | `N_BOOT`, `ALPHA` |
| Classes | `PascalCase` | `EstimationResult` |
| Type aliases | `PascalCase` | `LinkFunction` |
| Booleans | `is_`, `has_` prefix | `is_treated`, `has_converged` |
| Private helpers | `_leading_underscore` | `_validate_index()` |

---

## 3. Code Style

- **Formatter:** `black` (mandatory, run before commit)
- **Linter:** `ruff` (mandatory, zero warnings)
- **Import order:** `isort` (stdlib → third-party → local)
- **Line width:** 88 characters (Black default)
- **Docstrings:** NumPy style
- **Type hints:** required on all function signatures

```python
from typing import Callable
import numpy as np
import pandas as pd
from numpy.typing import NDArray

FloatArray = NDArray[np.float64]
LinkFunction = Callable[[FloatArray], FloatArray]

def estimate_att(
    data: pd.DataFrame,
    g: int,
    t: int,
    *,
    weights: FloatArray | None = None,
) -> dict[str, FloatArray | int]:
    ...
```

---

## 4. Numerical Discipline

### NumPy Discipline
- Use NumPy arrays for vectorized work. Ordinary list append is appropriate for variable-length collection.
- Use `np.float64` explicitly
- `np.sum()`, `np.min()`, `np.max()` — never Python builtins on arrays

### Probability and quantile checks

A CDF on an increasing grid may reach 0 or 1. A finite normal quantile requires an interior probability. These examples reject invalid values. If a method permits correcting roundoff, define a tolerance justified by its numerical error before the run, record the count and largest correction, and reject larger errors. Preserve original diagnostics. For approximate comparisons choose absolute tolerance near zero and relative tolerance at scale.

```python
def checked_cdf(f: FloatArray) -> FloatArray:
    if f.ndim != 1 or f.size == 0 or not np.isfinite(f).all():
        raise ValueError("Expected a finite, nonempty CDF vector")
    if np.any((f < 0) | (f > 1)) or np.any(np.diff(f) < 0):
        raise ValueError("Invalid CDF range or ordering")
    return f


def finite_quantiles(p: FloatArray, quantile: LinkFunction) -> FloatArray:
    if p.size == 0 or not np.all((p > 0) & (p < 1)):
        raise ValueError("Expected probabilities strictly between 0 and 1")
    values = quantile(p)
    if not np.isfinite(values).all():
        raise ValueError("Non-finite quantile")
    return values
```

### Reproducibility
```python
# RIGHT: explicit RNG object
rng = np.random.default_rng(seed=SEED)
weights = rng.exponential(scale=1.0, size=(N, N_BOOT))

# WRONG: global state
np.random.seed(42)
weights = np.random.exponential(1.0, size=(N, N_BOOT))
```

### Pre-allocation
```python
# RIGHT
boot_results = np.empty((n_grid, N_BOOT), dtype=np.float64)
for b in range(N_BOOT):
    boot_results[:, b] = estimate_weighted(...)

# Variable-length results may use ordinary append
results = []
for b in range(N_BOOT):
    results.append(estimate_weighted(...))
```

---

## 5. Function Design

### Consistent API
```python
def estimate_att(
    data: pd.DataFrame,
    g: int,
    t: int,
    *,
    link_fn: LinkFunction = scipy.stats.norm.cdf,
    link_inv: LinkFunction = scipy.stats.norm.ppf,
    y_grid: FloatArray,
    weights: FloatArray | None = None,
) -> dict[str, FloatArray | int]:
    """Estimate ATT for group g at time t.

    Parameters
    ----------
    data : pd.DataFrame
        Panel data with columns: unit_id, group, time, outcome.
    ...

    Returns
    -------
    dict
        Keys: 'estimate', 'se', 'n_obs'.
    """
```

### Fail Fast

This observed-case example treats recorded missing values as excluded and reports them separately. Validate the source types and precision before importing the panel. Keep large integer values in their exact representation when a floating-point conversion would change a comparison.

```python
def ecdf_panel(
    data: pd.DataFrame, g: int, t: int, y_grid: FloatArray
) -> tuple[FloatArray, int, int]:
    """Observed-case CDF, observed count and missing count for a panel cell."""
    if data[["group", "time"]].isna().any().any():
        raise ValueError("Resolve missing panel keys before grouping")
    mask = (data["group"] == g) & (data["time"] == t)
    cell = data.loc[mask, "outcome"]
    values = cell.dropna()
    if pd.api.types.is_integer_dtype(values.dtype):
        if any(abs(int(x)) > 2**53 for x in values):
            raise ValueError("Use exact integer comparisons for large outcomes")
    elif str(values.dtype) not in {"float64", "Float64"}:
        raise TypeError("Expected integer or float64 outcomes")
    if y_grid.dtype != np.float64:
        raise TypeError("Expected a float64 grid")
    observed = values.to_numpy(dtype=np.float64)
    if not observed.size or not np.isfinite(observed).all():
        raise ValueError(f"No observations or infinite value for group {g}, time {t}")
    if y_grid.ndim != 1 or not y_grid.size or not np.isfinite(y_grid).all():
        raise ValueError("Expected a nonempty finite evaluation grid")
    if np.any(np.diff(y_grid) < 0):
        raise ValueError("Expected a sorted evaluation grid")
    values = np.array([np.mean(observed <= y) for y in y_grid])
    return checked_cdf(values), observed.size, len(cell) - observed.size
```

---

## 6. Parallelism

```python
from joblib import Parallel, delayed

results = Parallel(n_jobs=-1)(
    delayed(estimate_weighted)(data, weights=boot_weights[:, b], ...)
    for b in range(N_BOOT)
)
```

Pass `rng` objects or pre-generated seeds — never rely on global state for parallel work.

---

## 7. Error Handling

- Raise `ValueError` for bad inputs, `RuntimeError` for computation failures
- Never return `None` silently on failure
- Check for `np.nan` / `np.inf` after numerical operations:
```python
if np.any(np.isnan(estimates)) or np.any(np.isinf(estimates)):
    raise RuntimeError(f"NaN/Inf in estimates for group {g}, time {t}")
```

---

## 8. Prohibited Patterns

| Pattern | Reason | Replacement |
|---------|--------|-------------|
| `os.chdir()` | Breaks portability | `pathlib.Path` relative to project root |
| Hardcoded paths | Breaks portability | `pathlib.Path` or config module |
| `from module import *` | Namespace pollution | Explicit imports |
| Python `sum/min/max` on arrays | Slow, wrong semantics | `np.sum`, `np.min`, `np.max` |
| `np.random.seed()` global state | Not thread-safe, not parallel-safe | `np.random.default_rng(seed)` |
| Repeatedly copying growing numerical arrays | Reallocates prior results | Preallocate for known shapes or collect and concatenate once |
| `except:` bare | Swallows all errors | `except SpecificError:` |
| Mutable default arguments | Shared state bug | `None` default + create inside |
