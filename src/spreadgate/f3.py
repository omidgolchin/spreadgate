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
    var_est = var_cal / n + var_full / N
    i, j = np.unravel_index(int(np.argmin(var_est)), var_est.shape)
    return float(_LAM_GRID[i]), float(_LAM_GRID[j])


def rectified_variance(y_cal, f_cal, f_full):
    """Rectified real variance from a paired calibration sample.

    Returns dict with the (possibly negative) variance, the rectified
    mean, and the tuned weights. Never truncated.
    """
    y_cal = np.asarray(y_cal, float)
    f_cal = np.asarray(f_cal, float)
    f_full = np.asarray(f_full, float)
    lam1, lam2 = _tune_lambdas(y_cal, f_cal, f_full)
    mu, m2 = _rectified_moments(y_cal, f_cal, f_full, lam1, lam2)
    return {"rectified_variance": float(m2 - mu ** 2),
            "rectified_mean": float(mu), "lambda1": lam1, "lambda2": lam2}


def _curve_statistic(y, f, n, n_repeats, rng):
    """The curve statistic at calibration size n for one paired sample.

    The median, over ``n_repeats`` repeats, of the rectified variance
    from: a unit bootstrap of the paired sample (paired rows travel
    together), a calibration subsample of size n drawn from the
    resample (weights re-tuned inside the repeat), and the resample's
    full sim moments. Also returns the per-repeat rectified variances
    and held-out gaps (each repeat's rectified variance evaluated
    against the real variance of the resample units not drawn into
    its calibration subsample).
    """
    n_paired = len(y)
    rect_vars, gaps = [], []
    for _ in range(n_repeats):
        idx = rng.integers(0, n_paired, size=n_paired)  # unit bootstrap
        yb, fb = y[idx], f[idx]
        cal = rng.choice(n_paired, size=n, replace=False)
        held = np.setdiff1d(np.arange(n_paired), cal)
        rv = rectified_variance(yb[cal], fb[cal], fb)
        rect_vars.append(rv["rectified_variance"])
        if len(held) >= 5:
            held_var = float(np.var(yb[held], ddof=1))
            if rv["rectified_variance"] > 0 and held_var > 0:
                gaps.append(abs(np.log(np.sqrt(rv["rectified_variance"])
                                       / np.sqrt(held_var))))
    return float(np.median(rect_vars)), rect_vars, gaps


def recalibration_curve(paired, n_grid=None, n_repeats=40, n_boot=None,
                        n_inner_repeats=None, seed=20261205):
    """Recalibration curve over calibration sizes — POINT ESTIMATES ONLY.

    Point estimate at each calibration size n: the curve statistic
    (see ``_curve_statistic``) — the median rectified variance over
    repeats that each resample units, draw a calibration subsample
    of size n, and re-tune the weights inside the repeat.

    Intervals are WITHHELD. Two interval constructions have failed
    coverage validation at nominal 90% in the recovery suite
    (M = 500 unless noted): the originally shipped interval (a
    bootstrap interval for the median across curve repeats) covered
    43.5% (M = 200), and a redesigned nested unit bootstrap — an
    outer unit bootstrap of the curve statistic itself, weights
    re-tuned inside every repeat, per the design record's spec —
    covered 86.0% (paired n = 300, calibration n = 100) and 86.2%
    (calibration n = 50), still below the [88%, 92%] band. No
    interval is shipped until a construction passes validation;
    the point estimates are unaffected. ``n_boot`` and
    ``n_inner_repeats`` are accepted for call compatibility and
    ignored. No monotonicity is asserted.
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
        point, rect_vars, gaps = _curve_statistic(y, f, n, n_repeats, rng)
        corrected_ratio = (sd_sim_full / np.sqrt(point)
                           if point > 0 else None)
        points.append({
            "n_calibration": int(n),
            "rectified_variance_median": float(point),
            "rectified_variance_ci90_pointwise": None,
            "interval_status": "withheld — no interval construction "
                               "has passed coverage validation; "
                               "point estimates only",
            "heldout_abs_log_spread_gap_median":
                float(np.median(gaps)) if gaps else None,
            "corrected_spread_ratio": (float(corrected_ratio)
                                       if corrected_ratio else None),
            "negative_rectified_variance_share":
                float(np.mean(np.array(rect_vars) < 0)),
        })
    headline = rectified_variance(y, f, f)
    return {"points": points, "headline": headline,
            "n_paired": int(n_paired), "sd_sim_full": sd_sim_full,
            "sd_real_uncorrected": float(np.std(y, ddof=1))}


def affine_rescaling(paired, seed=20261205):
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
