"""F1: seed-corrected spread from replicates.

Estimator (per source): unit-specific
subtraction. For unit i with replicate values, let m_i be the unit's
mean and s_i^2 its within-unit variance across R_i replicates. Then

    tau2 = Var_i(m_i) - (1/n) * sum_i s_i^2 / R_i

which is unbiased for the between-unit variance of the unit-level
expected values under heteroscedasticity and unbalanced replicate
counts (a pooled subtraction is not). When a `config` column is
present, replicates are pooled within (unit x config) cells first
(config pooling is unreachable from the public API in v0.1.1 —
every non-seed_only scope refuses A8; see contract.py):
the unit value is the mean of its cell means and its noise term is
(1/C_i^2) * sum_c s_ic^2 / R_ic over its C_i cells.

The corrected spread ratio is sqrt(tau2_sim / tau2_real). A side
without replicates is not corrected: its unit-mean variance is used
as-is and it is marked uncorrected, and the directional gating table
decides what verdict that supports.

Interval: bootstrap over units on the log scale; each unit's
replicates travel together, and the two sides (two populations)
are resampled independently unless the caller declares
``paired=True`` for the same physical units on both sides. Regime
rule: a studentized (bootstrap-t) interval in the interior regime
(bootstrap truncation fraction <= 2% per side, and the smaller
side has n >= 100 units), with influence-function standard errors;
a labelled percentile interval in the boundary/small regime. The
original BCa default for the interior regime was
tried first and failed its coverage band in the recovery suite's
balanced regime (86.1% at nominal 90%, M = 1000), so — under the
rule that an interval failing its regime's band does
not ship — the bootstrap-t replaces it and is itself suite-gated.
When a corrected side's tau2 estimate truncates at 0, the result
is a refusal (A1): components are reported and no ratio is
produced.

Crossed seeds: when replicate labels align across units, a mandatory
screen fits the two-way (unit + seed + residual) decomposition. If
the seed component is material (share of the non-unit variance
above 5%), the noise term is adjusted by the screen's seed
component and a correlation-preserving two-way bootstrap interval
(units and seed labels resampled jointly) is computed and reported
for diagnosis — but the gate abstains (A4) in v0.1: in the recovery
suite the two-way interval over-covered (95.0% at nominal 90%,
M = 1000), outside its coverage band, so the crossed-seeds regime
is cut as a gating regime. The point ratio, components, and the
diagnostic interval are still reported; the abstention is computed
(interval, bias directions, projected widths travel with it).

Cut regimes (named, from the recovery suite — see
tests/recovery/RESULTS.md): in these regimes v0.1 does not produce a
gate verdict at all; the detection is encoded here and the suite
verifies it.
- "likert_or_ceiling_piled": a side's replicate-level values are
  discrete with <= 7 distinct values, or >= 50% of values pile on
  one boundary value. The gate refuses (A7) in this regime. A
  bounded continuous outcome with a moderate boundary pile is a
  warning (A7), not a cut — its coverage is suite-verified.
- "r2_at_high_seed_share": the median replicate count is 2 and a
  corrected side's seed share of its unit-mean variance is >= 0.5.
  The gate refuses (A1-family: the correction is not decidable at
  this design) — components are reported.
- "tau2_near_zero" (boundary): a corrected side's tau2 is at or
  below its own seed-noise floor (tau2 <= mean seed noise) AND
  the estimate's precision does not resolve the boundary
  (bootstrap truncation fraction > 2% or relative SE of tau2
  > 0.20). The gate refuses (A1) — components are reported. A
  precise boundary estimate (typically large n) ships, flagged
  in ``boundary_zone_sides``. In the suite this regime's
  interval fell outside its coverage band in both directions
  depending on the truncation fraction.
Cluster-correlated units cannot be detected from the input schema
(no cluster column exists); coverage is not claimed for them and
the README says so.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from scipy import stats

from .contract import Refusal, validate_replicate_scope
from .gate import DEFAULT_BOUNDS

SEED_SHARE_MATERIAL = 0.05
TRUNC_INTERIOR = 0.02
MIN_N_INTERIOR = 100
#: Boundary rule (named regime "tau2_near_zero"): a corrected side
#: whose tau2 sits at or below its seed-noise floor is refused only
#: when the estimate's own precision cannot resolve the boundary —
#: measured by the bootstrap truncation fraction (share of
#: replicates whose tau2 truncates at 0) and by the relative
#: influence-function standard error of tau2. When both are small
#: (a precise estimate, typically at large n) the boundary is
#: resolved and the interval ships; the blanket rule it replaces
#: refused every boundary dataset at every n.
BOUNDARY_TRUNC_MAX = 0.02
BOUNDARY_REL_SE_MAX = 0.20


# ------------------------------------------------------------------
# Aggregation to replicate-level sufficient statistics
# ------------------------------------------------------------------

def _replicate_scores(df: pd.DataFrame) -> tuple[pd.DataFrame, int | None]:
    """Average items within (unit, source, replicate) -> replicate scores.

    Returns (scores, n_items): scores has one row per
    (unit_id, source, replicate) with the replicate-level score (the
    mean over items when an item column is present, else the value).
    """
    for col in ("unit_id", "source", "value", "replicate"):
        if col not in df.columns:
            raise Refusal("A5", f"F1 requires a {col!r} column; got "
                                f"columns {list(df.columns)}")
    work = df.copy()
    work["value"] = pd.to_numeric(work["value"], errors="coerce")
    if work["value"].isna().any():
        raise Refusal("A5", "value column contains missing or "
                            "non-numeric entries.")
    # No silent row loss: rows whose unit_id / replicate (or config,
    # when present) is missing would be dropped by the groupby below
    # without a trace. Refuse, with the dropped counts per column.
    key_cols = ["unit_id", "replicate"] + (
        ["config"] if "config" in work.columns else [])
    missing_counts = {c: int(work[c].isna().sum()) for c in key_cols}
    missing_counts = {c: k for c, k in missing_counts.items() if k}
    if missing_counts:
        detail = ", ".join(f"{c}: {k} rows"
                           for c, k in missing_counts.items())
        raise Refusal("A5", "rows with missing key values would be "
                            f"dropped silently ({detail}); F1 refuses "
                            "rather than lose rows — remove or "
                            "repair those rows and rerun.")
    bad = set(work["source"].unique()) - {"real", "sim"}
    if bad:
        raise Refusal("A5", f"source values must be 'real'/'sim'; "
                            f"got {bad}")
    n_items = int(work["item"].nunique()) if "item" in work.columns \
        else None
    keys = ["unit_id", "source", "replicate"]
    if "config" in work.columns:
        keys.append("config")
    scores = (work.groupby(keys, sort=True)["value"].mean()
              .rename("score").reset_index())
    return scores, n_items


def _side_unit_stats(scores: pd.DataFrame, source: str,
                     has_config: bool) -> dict | None:
    """Per-unit sufficient statistics for one source.

    Returns None when the side has no usable replicates at all (every
    unit has a single replicate). Otherwise a dict with per-unit
    arrays: means m_i, noise terms q_i = (noise variance of m_i),
    replicate counts, and summary fields.
    """
    side = scores[scores["source"] == source]
    if side.empty:
        return None
    keys = ["unit_id"] + (["config"] if has_config else [])
    cells = []
    for key, grp in side.groupby(keys, sort=True):
        vals = grp["score"].to_numpy(float)
        r = len(vals)
        cells.append({
            "unit_id": key[0] if has_config else key,
            "mean": float(np.mean(vals)),
            "within_var": float(np.var(vals, ddof=1)) if r >= 2
                          else np.nan,
            "R": int(r)})
    cells = pd.DataFrame(cells)
    if not (cells["R"] >= 2).any():
        # No replicates anywhere on this side: unit values only.
        unit_means = cells.groupby("unit_id")["mean"].mean()
        return {"correctable": False,
                "unit_ids": list(unit_means.index),
                "means": unit_means.to_numpy(float),
                "noise": np.zeros(len(unit_means)),
                "R": np.ones(len(unit_means), dtype=int),
                "n_imputed_cells": 0,
                "n_cells": int(len(cells))}
    # Pooled per-draw (within) variance among estimable cells, for a
    # cell with R == 1 inside an otherwise replicated side
    # (documented imputation; counted in the output). The pool is the
    # degrees-of-freedom weighted mean sum((R-1) s^2) / sum(R-1),
    # which is unbiased for the average per-draw variance. The
    # imputed noise for such a cell is that pooled variance divided
    # by the cell's own R (which is 1), NOT the pool of within_var / R
    # over estimable cells (that understates a single-draw cell's
    # noise by roughly the typical replicate count). A median was
    # used in 0.1.1; it is biased low (median of chi2_{R-1}/(R-1) is
    # about 0.84 at R = 5), which biased tau2 up by about
    # 0.16 x sigma^2 x (imputed share).
    estimable = cells[cells["R"] >= 2]
    dof = estimable["R"].to_numpy(float) - 1.0
    pooled_within = float(
        np.sum(dof * estimable["within_var"].to_numpy(float))
        / np.sum(dof))
    rows, n_imputed = [], 0
    for unit, grp in cells.groupby("unit_id", sort=True):
        c = len(grp)
        q_sum = 0.0
        for _, cell in grp.iterrows():
            if cell["R"] >= 2:
                q_sum += cell["within_var"] / cell["R"]
            else:
                q_sum += pooled_within / cell["R"]
                n_imputed += 1
        rows.append({"unit_id": unit,
                     "mean": float(grp["mean"].mean()),
                     "noise": float(q_sum / c ** 2),
                     "R": int(grp["R"].sum()),
                     "R_min": int(grp["R"].min())})
    out = pd.DataFrame(rows)
    return {"correctable": True,
            "unit_ids": list(out["unit_id"]),
            "means": out["mean"].to_numpy(float),
            "noise": out["noise"].to_numpy(float),
            "R": out["R"].to_numpy(int),
            "R_min": int(out["R_min"].min()),
            "n_imputed_cells": int(n_imputed),
            "n_cells": int(len(cells))}


def _components(side: dict) -> dict:
    """Variance components for one side from its sufficient statistics."""
    m, q = side["means"], side["noise"]
    uncorr = float(np.var(m, ddof=1)) if len(m) >= 2 else float("nan")
    mean_noise = float(np.mean(q)) if side["correctable"] else 0.0
    tau2 = uncorr - mean_noise if side["correctable"] else uncorr
    return {
        "n_units": int(len(m)),
        "uncorrected_variance": uncorr,
        "mean_seed_noise": mean_noise,
        "tau2": float(tau2),
        "tau2_truncated_at_zero": bool(side["correctable"]
                                       and tau2 <= 0),
        "seed_share": (float(mean_noise / uncorr)
                       if side["correctable"] and uncorr > 0 else 0.0),
        "n_imputed_cells": int(side.get("n_imputed_cells", 0)),
        "n_cells": int(side.get("n_cells", len(m))),
        "imputed_cell_share": float(
            side.get("n_imputed_cells", 0) / side["n_cells"]
            if side.get("n_cells") else 0.0),
        "corrected": bool(side["correctable"]),
        "R_median": float(np.median(side["R"])),
        "R_min": int(np.min(side["R"])),
        "R_max": int(np.max(side["R"])),
    }


# ------------------------------------------------------------------
# Crossed-seed screen (R3)
# ------------------------------------------------------------------

def crossed_seed_screen(scores: pd.DataFrame, source: str) -> dict:
    """Two-way (unit + seed + residual) screen for one source.

    Runs when replicate labels are shared across units: if the
    same seed label produces correlated draws across units, the
    within-unit variance contains a shared seed component and the
    plain F1 subtraction is not the whole story. A material
    screen (seed share of the non-unit variance above 5%) makes
    the F1 gate abstain (A4) in this version — in the recovery
    suite the correlation-preserving two-way interval
    over-covered, outside its band, so the crossed-seeds regime
    is cut as a gating regime; the point ratio, components and a
    diagnostic interval are still reported.

    Parameters
    ----------
    scores : pandas.DataFrame
        Replicate-level scores (one row per unit × source ×
        replicate), as built internally from the long table.
    source : str
        ``"real"`` or ``"sim"`` — the side to screen.

    Returns
    -------
    dict
        ``status`` (``"screened"``, ``"labels_do_not_align"``,
        ``"aligned_but_grid_too_small"`` or ``"no_data"``),
        ``aligned_share``, ``n_distinct_labels``; when screened,
        also ``sigma2_seed``, ``sigma2_resid``,
        ``seed_share_of_nonunit``, ``material`` and
        ``grid_complete``.

    Examples
    --------
    >>> import numpy as np
    >>> import pandas as pd
    >>> from spreadgate import crossed_seed_screen
    >>> rng = np.random.default_rng(0)
    >>> rows = [(u, "sim", r, rng.normal(0, 1))
    ...         for u in range(30) for r in range(4)]
    >>> scores = pd.DataFrame(
    ...     rows, columns=["unit_id", "source", "replicate",
    ...                    "score"])
    >>> crossed_seed_screen(scores, "sim")["status"]
    'screened'
    """
    side = scores[scores["source"] == source]
    labels_per_unit = side.groupby("unit_id")["replicate"].agg(
        lambda s: tuple(sorted(s.astype(str))))
    if len(labels_per_unit) == 0:
        return {"status": "no_data"}
    modal = labels_per_unit.mode()
    modal_set = set(modal.iloc[0]) if len(modal) else set()
    aligned_share = float(np.mean([set(x) == modal_set
                                   for x in labels_per_unit]))
    out = {"aligned_share": aligned_share,
           "n_distinct_labels": int(side["replicate"].nunique())}
    if aligned_share < 0.9 or len(modal_set) < 2:
        out.update(status="labels_do_not_align",
                   material=False)
        return out
    pivot = side.pivot_table(index="unit_id", columns="replicate",
                             values="score", aggfunc="mean")
    complete = pivot.notna().all(axis=1)
    out["complete_units_share"] = float(np.mean(complete))
    mat = pivot[complete].to_numpy(float)
    if mat.shape[0] < 10 or mat.shape[1] < 2:
        out.update(status="aligned_but_grid_too_small",
                   material=None)
        return out
    n, r = mat.shape
    grand = mat.mean()
    ss_unit = r * np.sum((mat.mean(axis=1) - grand) ** 2)
    ss_seed = n * np.sum((mat.mean(axis=0) - grand) ** 2)
    ss_tot = np.sum((mat - grand) ** 2)
    ss_resid = max(ss_tot - ss_unit - ss_seed, 0.0)
    ms_seed = ss_seed / (r - 1)
    ms_resid = ss_resid / ((n - 1) * (r - 1)) if ss_resid > 0 else 0.0
    sigma2_seed = max(0.0, (ms_seed - ms_resid) / n)
    share = (sigma2_seed / (sigma2_seed + ms_resid)
             if (sigma2_seed + ms_resid) > 0 else 0.0)
    out.update(status="screened",
               sigma2_seed=float(sigma2_seed),
               sigma2_resid=float(ms_resid),
               seed_share_of_nonunit=float(share),
               material=bool(share > SEED_SHARE_MATERIAL),
               grid_complete=bool(np.mean(complete) >= 0.99),
               matrix_shape=[int(n), int(r)])
    return out


# ------------------------------------------------------------------
# Bootstrap machinery (operates on sufficient statistics only)
# ------------------------------------------------------------------

def _tau2_from_stats(means, noise):
    if len(means) < 2:
        return np.nan
    return float(np.var(means, ddof=1) - np.mean(noise))


def _if_se_tau2(means_b, noise_b, tau2_b):
    """Influence-function SE of tau2 for each row of a resample batch.

    IF_i(tau2) = (m_i - mean)^2 - Var(m) - (q_i - mean q); the
    variance of tau2-hat is sum(IF^2) / n^2. Works for a single
    sample (1 x n) or a bootstrap batch (B x n).
    """
    n = means_b.shape[1]
    centred = means_b - means_b.mean(axis=1, keepdims=True)
    var_b = np.var(means_b, axis=1, ddof=1)
    IF = centred ** 2 - var_b[:, None] \
        - (noise_b - noise_b.mean(axis=1, keepdims=True))
    return np.sqrt(np.sum(IF ** 2, axis=1)) / n


def _point_se_log_tau2(side):
    """Delta-method SE of log tau2 from the side's influence function."""
    m = side["means"][None, :]
    q = side["noise"][None, :]
    tau2 = _tau2_from_stats(side["means"], side["noise"])
    if tau2 <= 0:
        return np.nan
    return float(_if_se_tau2(m, q, tau2)[0] / tau2)


def _bootstrap_tau2(side, n_boot, rng, chunk=200):
    """Bootstrap tau2 replicates for one side (unit resampling)."""
    m, q = side["means"], side["noise"]
    n = len(m)
    out = np.empty(n_boot)
    done = 0
    while done < n_boot:
        b = min(chunk, n_boot - done)
        idx = rng.integers(0, n, size=(b, n))
        mb = m[idx]
        var_b = np.var(mb, axis=1, ddof=1)
        out[done:done + b] = var_b - q[idx].mean(axis=1)
        done += b
    return out


def _bootstrap_tau2_with_se(side, idx):
    """Tau2 and its IF-SE for a given bootstrap index matrix."""
    mb = side["means"][idx]
    qb = side["noise"][idx]
    tau2_b = np.var(mb, axis=1, ddof=1) - qb.mean(axis=1)
    se_b = _if_se_tau2(mb, qb, tau2_b)
    return tau2_b, se_b


def _bootstrap_tau2_twoway(matrix, n_boot, rng, sigma2_seed=0.0):
    """Correlation-preserving two-way bootstrap of tau2.

    Units (rows) and seed labels (columns) are resampled jointly, so
    a seed effect shared across units stays shared in the resample.
    The within-unit variance across seeds contains the seed-effect
    variance, so the noise term subtracts the screen's seed
    component (plug-in, held fixed across resamples) before the
    usual s^2/R term — the same adjustment the point estimator
    receives under a material crossed-seed screen.
    """
    n, r = matrix.shape
    out = np.empty(n_boot)
    for b in range(n_boot):
        uidx = rng.integers(0, n, size=n)
        sidx = rng.integers(0, r, size=r)
        mb = matrix[np.ix_(uidx, sidx)]
        means = mb.mean(axis=1)
        if r >= 2:
            noise = np.maximum(np.var(mb, axis=1, ddof=1)
                               - sigma2_seed, 0.0) / r
        else:
            noise = np.zeros(n)
        out[b] = np.var(means, ddof=1) - np.mean(noise)
    return out


def _loo_tau2(means, noise):
    """Leave-one-out tau2 values (for the BCa acceleration)."""
    n = len(means)
    s1 = means.sum()
    s2 = (means ** 2).sum()
    q = noise.sum()
    m_loo_sum = s1 - means
    var_loo = ((s2 - means ** 2) - m_loo_sum ** 2 / (n - 1)) / (n - 2)
    return var_loo - (q - noise) / (n - 1)


def _bca_ci(boot_log, point_log, jack_theta, level=0.90):
    """BCa interval on the log scale; None when not computable."""
    valid = np.isfinite(boot_log)
    if valid.sum() < 100 or not np.isfinite(point_log):
        return None
    b = boot_log[valid]
    prop = float(np.mean(b < point_log))
    if prop <= 0.0 or prop >= 1.0:
        return None
    z0 = stats.norm.ppf(prop)
    jack = jack_theta[np.isfinite(jack_theta)]
    if len(jack) < 10:
        return None
    d = jack.mean() - jack
    denom = np.sum(d ** 2)
    if denom <= 0:
        return None
    a = float(np.sum(d ** 3) / (6.0 * denom ** 1.5))
    alpha = 1.0 - level
    out = []
    for z in (stats.norm.ppf(alpha / 2), stats.norm.ppf(1 - alpha / 2)):
        adj = z0 + (z0 + z) / (1.0 - a * (z0 + z))
        p = stats.norm.cdf(adj)
        if not (0.0 < p < 1.0):
            return None
        out.append(float(np.percentile(b, 100 * p)))
    return out


# ------------------------------------------------------------------
# Regime detection for the named cut regimes
# ------------------------------------------------------------------

def _bounded_detection(scores: pd.DataFrame, source: str) -> dict:
    """A7 bounded/discrete detection.

    ``discrete_or_piled`` (the cut-regime trigger) is a discrete
    scale (<= 7 distinct values, e.g. a Likert item) or an extreme
    boundary pile (>= 50% of values at one bound). A merely bounded
    continuous outcome with a moderate pile is reported as a
    ``bounded_warning`` instead — the recovery suite's bounded
    regime carries a warning, not a cut.
    """
    vals = scores.loc[scores["source"] == source, "score"].to_numpy(float)
    if len(vals) == 0:
        return {"discrete_or_piled": False, "bounded_warning": False}
    n_unique = int(len(np.unique(vals)))
    pile = max(float(np.mean(vals == vals.min())),
               float(np.mean(vals == vals.max())))
    return {"n_unique_values": n_unique,
            "boundary_pile_share": pile,
            "bounded_warning": bool(pile >= 0.10 or n_unique <= 50),
            "discrete_or_piled": bool(n_unique <= 7 or pile >= 0.50)}


def _cut_regime(comp_real, comp_sim, det_real, det_sim):
    """Return the named cut regime the data fall in, or None."""
    if det_real.get("discrete_or_piled") or det_sim.get("discrete_or_piled"):
        return "likert_or_ceiling_piled"
    for comp in (comp_real, comp_sim):
        if comp is not None and comp["corrected"] \
                and comp["R_median"] <= 2 and comp["seed_share"] >= 0.5:
            return "r2_at_high_seed_share"
    return None


# ------------------------------------------------------------------
# Main entry point
# ------------------------------------------------------------------

def f1_corrected_spread(df: pd.DataFrame, *,
                        replicate_scope: str | None = None,
                        bounds=DEFAULT_BOUNDS, seed: int = 20261205,
                        n_boot: int = 1000,
                        reference_sd: float | None = None,
                        reference_n: int | None = None,
                        apply_cuts: bool = True, paired: bool = False,
                        boundary_rule: bool = True) -> dict:
    """Seed-corrected spread ratio (F1) with its gate read.

    ``replicate_scope`` must be declared explicitly: the enforced
    contract has no default, and omitting it raises a Refusal (A8)
    that says what to declare. In v0.1.1 every scope other than
    ``seed_only`` refuses (A8): the seed+<dimension> path is not
    validated in this version; declare seed_only within a single
    configuration, or run each configuration separately. The
    config-pooling code below remains but is unreachable from the
    public API in this version.

    ``reference_sd`` / ``reference_n``: when the real side exists
    only as a published summary (a spread and its sample size), pass
    them instead of real rows; the real side is then uncorrected by
    construction and its sampling jitter (normal approximation,
    Var(log SD) = 1/(2(n-1))) is included in the interval.

    Parameters
    ----------
    df : pandas.DataFrame
        Long table: ``unit_id``, ``source``, ``replicate``,
        ``value`` (optional ``item``, ``config``).
    replicate_scope : str
        The enforced declaration — ``"seed_only"`` is the only
        scope that runs in this version (see Raises).
    bounds : tuple of float
        Equivalence bounds on the ratio scale (default
        ``(0.80, 1.25)``).
    seed, n_boot : int
        Bootstrap seed and replicate count.
    reference_sd, reference_n : float, int
        Published real-side summary, instead of real rows.
    apply_cuts, boundary_rule : bool
        Internal switches for the named cut regimes and the
        precision-based boundary rule; leave at their defaults.
    paired : bool
        Declare the same physical units on both sides (the two
        sides are then resampled together).

    Returns
    -------
    dict
        The F1 document: per-side variance ``components``
        (uncorrected variance, mean seed noise, tau2, seed share,
        R median, imputed-cell counts), the corrected ``ratio``
        with its interval when produced, the crossed-seed
        screens, bounded-scale detection, and either
        ``status: "ok"`` material for the gate or a ``refusal``
        with its code and components. Most callers want
        :func:`spreadgate.build_f1_report`, which wraps this in
        the verdict block.

    Raises
    ------
    Refusal
        A8 — scope missing, off the whitelist, or any
        non-``seed_only`` scope. A5 — a side is empty, the data
        carry no replicates, no side carries replicates, or
        reference mode lacks ``reference_n >= 10``. (A1/A7
        outcomes are returned in the document as a refusal
        block, not raised.)

    Examples
    --------
    >>> import numpy as np
    >>> import pandas as pd
    >>> from spreadgate import f1_corrected_spread
    >>> rng = np.random.default_rng(1)
    >>> rows = []
    >>> for u in range(150):
    ...     for s, sd in (("real", 1.0), ("sim", 0.8)):
    ...         eff = rng.normal(0, sd)
    ...         for r in range(4):
    ...             rows.append((u, s, r, eff + rng.normal(0, 0.5)))
    >>> df = pd.DataFrame(rows, columns=["unit_id", "source",
    ...                                  "replicate", "value"])
    >>> out = f1_corrected_spread(df, replicate_scope="seed_only")
    >>> out["status"]
    'ok'
    """
    has_config = "config" in df.columns
    has_replicates = "replicate" in df.columns
    validate_replicate_scope(replicate_scope, has_config=has_config,
                             has_replicates=has_replicates)
    scores, n_items = _replicate_scores(df)
    sides, comps = {}, {}
    for source in ("real", "sim"):
        if source == "real" and reference_sd is not None:
            continue
        st = _side_unit_stats(scores, source, has_config)
        if st is None:
            raise Refusal("A5", f"the {source} side is empty.")
        sides[source] = st
        comps[source] = _components(st)
    if reference_sd is not None:
        if reference_n is None or reference_n < 10:
            raise Refusal("A5", "reference mode requires reference_n "
                                ">= 10.")
        comps["real"] = {
            "n_units": int(reference_n),
            "uncorrected_variance": float(reference_sd) ** 2,
            "mean_seed_noise": 0.0,
            "tau2": float(reference_sd) ** 2,
            "tau2_truncated_at_zero": False,
            "seed_share": 0.0,
            "corrected": False,
            "R_median": 1.0, "R_min": 1, "R_max": 1,
            "reference_summary": {"sd": float(reference_sd),
                                  "n": int(reference_n)}}
    if not any(c["corrected"] for c in comps.values()):
        raise Refusal("A5", "no side carries replicates; there is "
                            "nothing to correct. Use the one-draw "
                            "mode (build_report) instead.")
    result = {
        "replicate_scope": str(replicate_scope),
        "has_config": bool(has_config),
        "n_items": n_items,
        "components": comps,
        "bounds": [float(bounds[0]), float(bounds[1])],
    }

    # Crossed-seed screens (data sides only).
    screens = {}
    for source in ("real", "sim"):
        if source in sides:
            screens[source] = crossed_seed_screen(scores, source)
    result["crossed_seed_screen"] = screens
    crossed_material = any(s.get("material") for s in screens.values())
    # v0.1 cut (recovery suite): a material crossed-seed screen
    # makes the gate abstain (A4) — see the module docstring.
    crossed_unresolved = bool(crossed_material)

    # Crossed-seed adjustment of the noise term: when the screen is
    # material and the label grid is complete, the within-unit
    # variance across replicates contains the shared seed-effect
    # variance; leaving it in the subtraction would bias tau2 down
    # by sigma2_seed / R. Subtract the screen's component (no-config
    # case; with a config column the cells already stratify the
    # design and no adjustment is applied).
    adjustments = {}
    if not has_config:
        for source, scr in screens.items():
            if scr.get("material") and scr.get("grid_complete") \
                    and scr.get("sigma2_seed"):
                side = sides[source]
                side["noise"] = np.maximum(
                    side["noise"] - scr["sigma2_seed"] / side["R"],
                    0.0)
                comps[source] = _components(side)
                adjustments[source] = scr["sigma2_seed"]
    if adjustments:
        result["components"] = comps
        result["crossed_seed_noise_adjustment"] = adjustments

    # Bounded/discrete detection (A7) and the named cut regimes.
    # Cut-regime detection runs before the A1 truncation check: in a
    # cut regime the named regime, not the truncation, is the reason.
    det = {s: _bounded_detection(scores, s) for s in sides}
    result["bounded_detection"] = det
    cut = _cut_regime(comps.get("real"), comps.get("sim"),
                      det.get("real", {}), det.get("sim", {}))
    result["detected_cut_regime"] = cut
    if cut is not None and not apply_cuts:
        result["cut_audit_mode"] = True
    if cut is not None and apply_cuts:
        code = "A7" if cut == "likert_or_ceiling_piled" else "A1"
        result.update(status="refused", refusal={
            "code": code,
            "regime_cut": cut,
            "reason": f"the data fall in the named cut regime "
                      f"{cut!r} (recovery suite: the interval does "
                      f"not meet its coverage band there); v0.1 "
                      f"reports components and does not gate."},
            crossed_seed_material=bool(crossed_material))
        return result

    # A1: a corrected side truncating at 0 -> components, no ratio.
    truncating = [s for s, c in comps.items()
                  if c["corrected"] and c["tau2_truncated_at_zero"]]
    if truncating:
        result.update(status="refused", refusal={
            "code": "A1",
            "reason": f"tau2 truncates at 0 on the {truncating} "
                      "side(s); components are reported and no "
                      "ratio is produced."})
        return result

    # The boundary rule (named regime "tau2_near_zero") is applied
    # after the bootstrap, below: it depends on the estimate's own
    # precision (the bootstrap truncation fraction), not on the
    # point estimate alone. A blanket rule — refuse whenever tau2
    # is at or below the seed-noise floor — over-refuses at large
    # n: in the recovery suite's large-n boundary regime it refused
    # every dataset although the interval covered at its nominal
    # rate with the rule off, while at moderate n the same rule is
    # what keeps the boundary regime's coverage honest.

    # Point ratio (log scale).
    tau_r, tau_s = comps["real"]["tau2"], comps["sim"]["tau2"]
    point_log = 0.5 * (np.log(tau_s) - np.log(tau_r))
    ratio = float(np.exp(point_log))

    # Bootstrap over units within each side (each unit's replicates
    # travel together). Sides are resampled independently — they are
    # two populations — unless the caller declares paired=True (the
    # same physical units on both sides, with aligned unit_ids), in
    # which case one shared unit draw is used and the interval is
    # percentile (the studentized interval is not defined for the
    # paired path in v0.1).
    rng = np.random.default_rng(seed)
    paired = bool(paired and "real" in sides and "sim" in sides
                  and sides["real"]["unit_ids"]
                  == sides["sim"]["unit_ids"]
                  and reference_sd is None)
    boot, boot_se = {}, {}
    twoway = {}
    for source in ("real", "sim"):
        if source not in sides:
            continue
        scr = screens.get(source, {})
        twoway[source] = bool(scr.get("material")
                              and scr.get("grid_complete"))
        if twoway[source]:
            pivot = scores[scores["source"] == source].pivot_table(
                index="unit_id", columns="replicate", values="score",
                aggfunc="mean").dropna()
            boot[source] = _bootstrap_tau2_twoway(
                pivot.to_numpy(float), n_boot, rng,
                sigma2_seed=float(scr.get("sigma2_seed") or 0.0))
            boot[source + "_method"] = "two_way_bootstrap"
    if paired and not any(twoway.values()):
        n = len(sides["real"]["means"])
        idx = rng.integers(0, n, size=(n_boot, n))
        for source in ("real", "sim"):
            side = sides[source]
            mb = side["means"][idx]
            boot[source] = (np.var(mb, axis=1, ddof=1)
                            - side["noise"][idx].mean(axis=1))
            boot[source + "_method"] = "unit_bootstrap_paired"
    else:
        paired = False
        for source in ("real", "sim"):
            if source in sides and source not in boot:
                side = sides[source]
                idx = rng.integers(0, len(side["means"]),
                                   size=(n_boot, len(side["means"])))
                boot[source], boot_se[source] = \
                    _bootstrap_tau2_with_se(side, idx)
                boot[source + "_method"] = "unit_bootstrap"
    if reference_sd is not None:
        jitter = rng.normal(0.0, 1.0 / np.sqrt(2 * (reference_n - 1)),
                            size=n_boot)
        boot_real_tau2 = (reference_sd ** 2) * np.exp(2 * jitter)
        boot["real"] = boot_real_tau2
        boot["real_method"] = "reference_jitter"
    trunc_frac = {s: float(np.mean(boot[s] <= 0))
                  for s in ("real", "sim")}
    valid = (boot["real"] > 0) & (boot["sim"] > 0)
    if valid.sum() < 50:
        result.update(status="refused", refusal={
            "code": "A1",
            "reason": "more than 95% of bootstrap replicates "
                      "truncate at 0 on a side; no honest interval "
                      "exists. Components are reported."},
            bootstrap_truncation_fraction=trunc_frac)
        return result
    # Boundary rule (named regime "tau2_near_zero", recovery
    # suite): a corrected side whose tau2 is at or below its own
    # seed-noise floor is in the boundary regime, where the
    # interval's coverage depends on how precisely tau2 is
    # resolved. Refuse (A1) only when the boundary is unresolved:
    # the side's bootstrap truncation fraction exceeds
    # BOUNDARY_TRUNC_MAX or its relative IF standard error
    # exceeds BOUNDARY_REL_SE_MAX. When the estimate is precise
    # (typically large n), the boundary is resolved and the
    # interval ships; the side is then flagged in
    # ``boundary_zone_sides`` so the read is labelled.
    rel_se = {}
    for s, c in comps.items():
        if c["corrected"] and c["tau2"] > 0 and s in sides:
            se = float(_if_se_tau2(sides[s]["means"][None, :],
                                   sides[s]["noise"][None, :],
                                   c["tau2"])[0])
            rel_se[s] = se / c["tau2"]
    result["tau2_relative_se"] = rel_se
    boundary_zone = [s for s, c in comps.items()
                     if c["corrected"] and c["mean_seed_noise"] > 0
                     and c["tau2"] <= c["mean_seed_noise"]]
    result["boundary_zone_sides"] = boundary_zone
    if boundary_rule:
        boundary = [s for s in boundary_zone
                    if trunc_frac[s] > BOUNDARY_TRUNC_MAX
                    or rel_se.get(s, np.inf) > BOUNDARY_REL_SE_MAX]
        if boundary:
            worst_trunc = max(trunc_frac[s] for s in boundary)
            worst_rel = max(rel_se.get(s, float("nan"))
                            for s in boundary)
            result.update(status="refused", refusal={
                "code": "A1",
                "regime_cut": "tau2_near_zero",
                "reason": f"tau2 is at or below the seed-noise "
                          f"floor on the {boundary} side(s) and "
                          "the estimate's precision does not "
                          "resolve the boundary (bootstrap "
                          f"truncation fraction {worst_trunc:.3f}, "
                          f"relative SE of tau2 {worst_rel:.3f}); "
                          "components are reported and no ratio "
                          "is produced."},
                bootstrap_truncation_fraction=trunc_frac)
            return result
    boot_log_all = 0.5 * (np.log(np.where(boot["sim"] > 0,
                                           boot["sim"], np.nan))
                          - np.log(np.where(boot["real"] > 0,
                                            boot["real"], np.nan)))
    boot_log = boot_log_all[valid]

    # Regime rule: studentized (bootstrap-t) interval in the
    # interior regime; labelled percentile otherwise. (The BCa
    # default was tried first and failed its coverage band in the
    # balanced regime of the recovery suite — 86.1% at nominal
    # 90%, M = 1000 — so under the suite-gating rule it does not
    # ship; the bootstrap-t replaces it and is itself
    # suite-gated.)
    min_n = min(comps["real"]["n_units"], comps["sim"]["n_units"])
    uses_twoway = any(boot.get(s + "_method") == "two_way_bootstrap"
                      for s in ("real", "sim"))
    interior = (max(trunc_frac.values()) <= TRUNC_INTERIOR
                and min_n >= MIN_N_INTERIOR and not uses_twoway
                and reference_sd is None and not paired
                and "sim" in boot_se and "real" in boot_se)
    ci_log = None
    method = None
    if interior:
        se_point = 0.5 * float(np.sqrt(
            _point_se_log_tau2(sides["real"]) ** 2
            + _point_se_log_tau2(sides["sim"]) ** 2))
        with np.errstate(divide="ignore", invalid="ignore"):
            se_star = 0.5 * np.sqrt(
                (boot_se["sim"] / boot["sim"]) ** 2
                + (boot_se["real"] / boot["real"]) ** 2)
            t_star = (boot_log_all - point_log) / se_star
        t_valid = np.isfinite(t_star) & valid
        if t_valid.sum() >= 100 and se_point > 0 \
                and np.isfinite(se_point):
            q_lo, q_hi = (float(x) for x in
                          np.percentile(t_star[t_valid], [5, 95]))
            ci_log = [point_log - q_hi * se_point,
                      point_log - q_lo * se_point]
            method = "bootstrap-t (interior regime)"
    if ci_log is None:
        lo, hi = (float(x) for x in np.percentile(boot_log, [5, 95]))
        ci_log = [lo, hi]
        if uses_twoway:
            method = ("percentile (crossed-seed two-way bootstrap)")
        elif reference_sd is not None:
            method = ("percentile (reference-summary mode: real side "
                      "enters as a published SD with sampling jitter)")
        elif paired:
            method = "percentile (paired unit resampling)"
        else:
            method = "percentile (boundary/small regime)"
    # Computed-abstention material: projected interval widths under
    # +units and +replicates scenarios (approximations, labelled).
    width = float(ci_log[1] - ci_log[0])
    kurt_max = 0.0
    for source in ("real", "sim"):
        if source in sides:
            kurt_max = max(kurt_max, float(
                stats.kurtosis(sides[source]["means"])))
    proj = {"width_now_log": width}
    if kurt_max > 10.0:
        proj["projection_abstained"] = True
        proj["reason"] = (f"excess kurtosis {kurt_max:.2f} > 10; "
                          "width projection would not be honest")
    else:
        proj["projection_abstained"] = False
        for mult in (2, 4):
            proj[f"width_at_{mult}x_units"] = width / np.sqrt(mult)
        factors = []
        for source in ("real", "sim"):
            c = comps[source]
            if c["corrected"] and c["tau2"] > 0:
                v_now = c["tau2"] + c["mean_seed_noise"]
                v_2x = c["tau2"] + c["mean_seed_noise"] / 2.0
                factors.append(np.sqrt(v_2x / v_now))
        if factors:
            proj["width_at_2x_replicates"] = float(
                width * np.exp(np.mean(np.log(factors))))
            proj["replicates_projection_note"] = (
                "approximate: seed-noise component of the unit-mean "
                "variance halves; between-unit component unchanged")
    # Coverage-validation status of the shipped interval, by path
    # (see tests/recovery/RESULTS.md). The paired percentile path
    # covered 89.7% at nominal 90% (M = 1000) — inside its band.
    # The reference-summary percentile path first measured 87.7%
    # (M = 1000), just outside the [88%, 92%] band, and carried a
    # "not coverage-validated" label; a fresh-seed M = 4000 run
    # under a rule frozen before the run measured 89.3%
    # (MC SE 0.5pp), inside the band, with no refusals and no
    # wrong decisive verdicts, so the label flipped to validated
    # for the tested regime shape.
    if reference_sd is not None:
        coverage_fields = {
            "interval_coverage_validated": True,
            "interval_coverage_note":
                "reference-summary percentile interval measured "
                "89.3% coverage at nominal 90% in the recovery "
                "suite (M = 4000, fresh seeds; reference n = 400, "
                "sim 200 units x R = 5), inside the [88%, 92%] "
                "band. Validated in that regime shape; small "
                "reference samples are not covered by the "
                "measurement."}
    elif paired:
        coverage_fields = {
            "interval_coverage_validated": True,
            "interval_coverage_note":
                "paired percentile interval measured 89.7% "
                "coverage at nominal 90% in the recovery suite "
                "(M = 1000), inside the [88%, 92%] band."}
    else:
        coverage_fields = {
            "interval_coverage_validated": None,
            "interval_coverage_note":
                "coverage status by regime is in the recovery "
                "suite table (tests/recovery/RESULTS.md); cut "
                "regimes refuse or abstain instead of shipping an "
                "unvalidated interval."}
    result.update(
        status="ok",
        **coverage_fields,
        projected_widths=proj,
        unit_mean_excess_kurtosis={
            s: (float(stats.kurtosis(sides[s]["means"]))
                if s in sides else None)
            for s in ("real", "sim")},
        ratio=ratio,
        log_ratio=float(point_log),
        ci90_log=[float(ci_log[0]), float(ci_log[1])],
        ci90_ratio=[float(np.exp(ci_log[0])), float(np.exp(ci_log[1]))],
        interval_method=method,
        bootstrap_truncation_fraction=trunc_frac,
        paired_bootstrap=bool(paired),
        crossed_seed_material=bool(crossed_material),
        crossed_unresolved=bool(crossed_unresolved),
        n_boot=int(n_boot))
    return result
