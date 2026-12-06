"""F3: PPI-style rectified variance and the recalibration curve.

The rectified variance is ONE functional. The real mean and the real
second moment are estimated jointly: each has its own rectifier weight
(lambda1 for the mean, lambda2 for the second moment) and the pair is
power-tuned jointly on the influence function of the variance itself,
Var = E[Y^2] - E[Y]^2 (delta method). Rectified variances are reported
as computed, including when they are negative; they are never truncated.

The affine rescaling reported alongside is a DIFFERENT estimand (the
transportability of an affine map). It lives in its own fields and is
never plotted or tabulated as a competitor on the recalibration curve's
axis. What its ratio measures is the strength of the per-unit coupling
between sim and real: a regression-fitted map rescales by its slope,
so the rescaled spread ratio equals |slope| x the raw spread ratio —
when the raw ratio is near 1 it is essentially the sim-real
correlation. A small value is regression shrinkage by construction
(regression to the mean), not a verdict on spread fidelity.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from .contract import Refusal

_LAM_GRID = np.round(np.arange(0.0, 1.501, 0.05), 2)


def _rectified_moments(y_cal, f_cal, f_full, lam1, lam2):
    """Rectified (mean, second moment) for given weights."""
    mu = lam1 * f_full.mean() + np.mean(y_cal - lam1 * f_cal)
    m2 = lam2 * np.mean(f_full ** 2) + np.mean(y_cal ** 2 - lam2 * f_cal ** 2)
    return mu, m2


def _tune_lambdas(y_cal, f_cal, f_full):
    """Jointly tune (lambda1, lambda2) on the variance influence function."""
    n, N = len(y_cal), len(f_full)
    if n < 3:
        raise Refusal("A5", "calibration sample too small to tune weights.")
    # Reference point at lam = 1 for the influence-function centre.
    mu_ref, _ = _rectified_moments(y_cal, f_cal, f_full, 1.0, 1.0)
    # psi_cal  = base - lam2 * f^2 + (2 mu lam1) * f,  base = y^2 - 2 mu y
    # psi_full = lam2 * f^2 - (2 mu lam1) * f
    # Both are linear combinations, so their variances are quadratic forms
    # in (lam1, lam2) with coefficients from one covariance pass each.
    # The estimated variance is therefore a quadratic form in
    # (lam1, lam2) and the whole grid is evaluated in one vectorised
    # pass; the argmin (first minimum in lam1-major order, as in a
    # scalar loop with strict improvement) gives the tuned pair.
    base = y_cal ** 2 - 2.0 * mu_ref * y_cal
    cov_cal = np.cov(np.vstack([base, f_cal ** 2, f_cal]))
    cov_full = np.cov(np.vstack([f_full ** 2, f_full]))
    lam1_g, lam2_g = np.meshgrid(_LAM_GRID, _LAM_GRID, indexing="ij")
    a = -lam2_g
    b = 2.0 * mu_ref * lam1_g
    var_cal = (cov_cal[0, 0] + a * a * cov_cal[1, 1]
               + b * b * cov_cal[2, 2] + 2 * a * cov_cal[0, 1]
               + 2 * b * cov_cal[0, 2] + 2 * a * b * cov_cal[1, 2])
    var_full = (lam2_g * lam2_g * cov_full[0, 0]
                + b * b * cov_full[1, 1]
                - 2 * lam2_g * b * cov_full[0, 1])
    # The calibration sample is a subset of the full sample, so the
    # calibration and full influence-function terms are NOT
    # independent: they share the calibration units' f values. The
    # cross term is 2 * Cov(psi_cal, psi_full) / N, with
    # psi_full = -a * f^2 - b * f for the same unit; the covariance
    # is estimated on the calibration units (a random subset).
    cov_cross = (-a * cov_cal[0, 1] - b * cov_cal[0, 2]
                 - a * a * cov_cal[1, 1] - 2 * a * b * cov_cal[1, 2]
                 - b * b * cov_cal[2, 2])
    var_est = var_cal / n + var_full / N + 2.0 * cov_cross / N
    i, j = np.unravel_index(int(np.argmin(var_est)), var_est.shape)
    return float(_LAM_GRID[i]), float(_LAM_GRID[j])


def rectified_variance(y_cal: np.ndarray, f_cal: np.ndarray,
                       f_full: np.ndarray) -> dict:
    """Rectified real variance from a paired calibration sample.

    Returns dict with the (possibly negative) variance, the rectified
    mean, and the tuned weights. Never truncated.

    The plug-in form m2 - mu^2 is biased low: E[mu^2] = mu^2 +
    Var(mu), so the raw form understates the variance by Var(mu) —
    about 1/n of the variance at small calibration sizes (the
    labelled-only special case is the familiar ddof=0 bias). The
    returned ``rectified_variance`` adds back an influence-function
    estimate of Var(mu), accounting for the calibration sample
    being a subset of the full sample (the cross term). The raw
    plug-in value is returned alongside as
    ``rectified_variance_plugin``.
    """
    y_cal = np.asarray(y_cal, float)
    f_cal = np.asarray(f_cal, float)
    f_full = np.asarray(f_full, float)
    lam1, lam2 = _tune_lambdas(y_cal, f_cal, f_full)
    mu, m2 = _rectified_moments(y_cal, f_cal, f_full, lam1, lam2)
    n, N = len(y_cal), len(f_full)
    g = y_cal - lam1 * f_cal
    var_mu = float(np.var(g, ddof=1) / n
                   + lam1 ** 2 * np.var(f_full, ddof=1) / N
                   + 2.0 * lam1 * np.cov(g, f_cal)[0, 1] / N)
    plugin = float(m2 - mu ** 2)
    return {"rectified_variance": plugin + var_mu,
            "rectified_variance_plugin": plugin,
            "mean_variance_correction": var_mu,
            "rectified_mean": float(mu), "lambda1": lam1, "lambda2": lam2}


def _curve_repeats(y, f, n, n_repeats, rng):
    """Per-repeat rectified variances at calibration size n.

    Each repeat is ONE calibration draw, the thing a user who
    collects n paired units will actually compute: a subsample of
    size n drawn without replacement from the paired sample,
    weights re-tuned inside the repeat, the full paired sim
    sample as the full side. There is no bootstrap resample of
    the units, so no unit can leak between a repeat's calibration
    set and its held-out set (the complement of the draw).
    Also returns the held-out gaps: each repeat's rectified
    variance against the real variance of its disjoint held-out
    units.
    """
    n_paired = len(y)
    rect_vars, gaps = [], []
    all_idx = np.arange(n_paired)
    for _ in range(n_repeats):
        cal = rng.choice(n_paired, size=n, replace=False)
        held = np.setdiff1d(all_idx, cal)
        rv = rectified_variance(y[cal], f[cal], f)
        rect_vars.append(rv["rectified_variance"])
        if len(held) >= 5:
            held_var = float(np.var(y[held], ddof=1))
            if rv["rectified_variance"] > 0 and held_var > 0:
                gaps.append(abs(np.log(
                    np.sqrt(rv["rectified_variance"])
                    / np.sqrt(held_var))))
    return rect_vars, gaps


def _curve_point(y, f, n, n_repeats, rng):
    """The curve point at n: mean over single calibration draws."""
    rect_vars, _ = _curve_repeats(y, f, n, n_repeats, rng)
    return float(np.mean(rect_vars))


def outer_bootstrap_interval(y: np.ndarray, f: np.ndarray,
                             n: int, rng: np.random.Generator,
                             n_boot: int = 200,
                             n_inner_repeats: int = 20) -> tuple:
    """Interval candidate: outer unit bootstrap of the curve point.

    Paired units are resampled with replacement; the curve point
    (mean over inner calibration draws, weights re-tuned inside
    every draw) is recomputed on each resample; the interval is
    the percentile spread of that bootstrap distribution. This is
    the construction whose coverage the recovery suite validates;
    the shipped curve reports its interval only when validation
    has passed (see F3_INTERVALS_VALIDATED).
    """
    y = np.asarray(y, float)
    f = np.asarray(f, float)
    n_paired = len(y)
    stats_b = []
    for _ in range(n_boot):
        idx = rng.integers(0, n_paired, size=n_paired)
        stats_b.append(_curve_point(y[idx], f[idx], n,
                                    n_inner_repeats, rng))
    lo, hi = (float(x) for x in np.percentile(stats_b, [5, 95]))
    return lo, hi


#: Whether the outer-bootstrap interval construction has passed
#: coverage validation in the recovery suite (nominal 90%, band
#: [88%, 92%], both regimes). It has not: at M = 500 it measured
#: 87.8% at calibration n = 100 (just below the band) and 89.8%
#: at n = 50. Until a construction passes in both regimes, the
#: curve ships point estimates and repeat precision only, with
#: the interval field null. The measured coverage for every
#: construction tried is recorded in VALIDATION.md.
F3_INTERVALS_VALIDATED = False


def recalibration_curve(paired: pd.DataFrame,
                        n_grid: list | None = None,
                        n_repeats: int = 200, n_boot: int = 200,
                        n_inner_repeats: int = 20,
                        seed: int = 20261205) -> dict:
    """Recalibration curve over calibration sizes.

    At each calibration size n the point estimate is the mean,
    over ``n_repeats`` single calibration draws (subsamples
    without replacement; no bootstrap), of the bias-corrected
    rectified variance — an estimate of what one calibration
    sample of size n delivers. The spread across those draws
    (SD and IQR) is reported as the precision at n: it is the
    draw-to-draw variability of the corrected estimate, which is
    what "how much paired data do I need" turns on.

    Intervals: the percentile interval of an outer unit bootstrap
    of the curve point itself (weights re-tuned inside every
    draw), reported only when that construction has passed
    coverage validation in the recovery suite
    (F3_INTERVALS_VALIDATED); otherwise the interval field is
    null and the curve is point estimates + precision only.
    No monotonicity is asserted.
    """
    y = paired["y_real"].to_numpy(float)
    f = paired["y_sim"].to_numpy(float)
    n_paired = len(y)
    if n_paired < 10:
        raise Refusal("A6", f"only {n_paired} paired units; the curve "
                            "needs at least 10.")
    if n_grid is None:
        n_grid = [10, 25, 50, 100, 200, 400]
    grid = [n for n in n_grid if n < n_paired]
    if not grid:
        grid = [max(5, n_paired // 2)]
    rng = np.random.default_rng(seed)
    sd_sim_full = float(np.std(f, ddof=1))
    points = []
    for n in grid:
        rect_vars, gaps = _curve_repeats(y, f, n, n_repeats, rng)
        rect_vars = np.array(rect_vars)
        point = float(np.mean(rect_vars))
        corrected_ratio = (sd_sim_full / np.sqrt(point)
                           if point > 0 else None)
        ci = None
        if F3_INTERVALS_VALIDATED:
            ci = [float(x) for x in outer_bootstrap_interval(
                y, f, n, rng, n_boot=n_boot,
                n_inner_repeats=n_inner_repeats)]
        points.append({
            "n_calibration": int(n),
            "rectified_variance": point,
            "rectified_variance_median": float(np.median(rect_vars)),
            "rectified_variance_repeat_sd": float(np.std(
                rect_vars, ddof=1)),
            "rectified_variance_repeat_q25": float(np.percentile(
                rect_vars, 25)),
            "rectified_variance_repeat_q75": float(np.percentile(
                rect_vars, 75)),
            "rectified_variance_ci90_pointwise": ci,
            "interval_status": (
                "outer unit bootstrap of the curve point; "
                "coverage-validated in the recovery suite"
                if ci is not None else
                "withheld — no interval construction has passed "
                "coverage validation; point estimates and repeat "
                "precision only"),
            "heldout_abs_log_spread_gap_median":
                float(np.median(gaps)) if gaps else None,
            "corrected_spread_ratio": (float(corrected_ratio)
                                       if corrected_ratio else None),
            "negative_rectified_variance_share":
                float(np.mean(rect_vars < 0)),
        })
    headline = rectified_variance(y, f, f)
    return {"points": points, "headline": headline,
            "n_paired": int(n_paired), "sd_sim_full": sd_sim_full,
            "sd_real_uncorrected": float(np.std(y, ddof=1))}


def affine_rescaling(paired: pd.DataFrame,
                     seed: int = 20261205) -> dict:
    """Affine rescaling: a separate estimand, cross-fitted (2-fold).

    Fits Y ~ a + b*f on one fold, rescales the other fold's sim values,
    and reports the rescaled sim spread against the held-out real
    spread. Reported separately from the recalibration curve by design.

    What the reported ratio measures: SD(a + b*f) / SD(Y) on held-out
    units, which equals |b| x SD(f)/SD(Y) — the fitted slope times the
    raw spread ratio. It therefore measures the transportability of an
    affine map, i.e. the strength of the per-unit coupling between sim
    and real (when the raw spread ratio is near 1, it is essentially
    the sim-real correlation). A regression-fitted map shrinks spread
    by its slope by construction (regression to the mean), so a ratio
    well below 1 is expected whenever the per-unit coupling is
    imperfect. It is NOT a verdict on spread fidelity and must not be
    read as one.
    """
    y = paired["y_real"].to_numpy(float)
    f = paired["y_sim"].to_numpy(float)
    rng = np.random.default_rng(seed)
    perm = rng.permutation(len(y))
    ratios = []
    for fold in (perm[: len(y) // 2], perm[len(y) // 2:]):
        train = np.setdiff1d(np.arange(len(y)), fold)
        b, a = np.polyfit(f[train], y[train], 1)
        rescaled = a + b * f[fold]
        if np.std(y[fold], ddof=1) > 0:
            ratios.append(float(np.std(rescaled, ddof=1)
                                / np.std(y[fold], ddof=1)))
    slope_full, _ = np.polyfit(f, y, 1)
    raw_ratio = (float(np.std(f, ddof=1) / np.std(y, ddof=1))
                 if np.std(y, ddof=1) > 0 else None)
    corr = float(np.corrcoef(f, y)[0, 1]) if len(y) > 1 else None
    return {"estimand": "affine_rescaling_transportability",
            "crossfitted_rescaled_spread_ratio":
                float(np.mean(ratios)) if ratios else None,
            "measures": "strength of the per-unit sim-real coupling "
                        "(transportability of an affine map): the ratio "
                        "equals |slope| x the raw spread ratio, so with "
                        "a raw ratio near 1 it is essentially the "
                        "sim-real correlation",
            "slope_full_fit": float(slope_full),
            "correlation_sim_real": corr,
            "raw_spread_ratio": raw_ratio,
            "note": "Different estimand from the rectified variance; "
                    "not part of the recalibration curve. It is not a "
                    "verdict on spread fidelity: a regression-fitted "
                    "map shrinks spread by its slope by construction "
                    "(regression to the mean)."}
