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



def _influence_variance_components(y_cal, f_cal, f_full, lam1, lam2, mu):
    """Influence-function variance pieces for the rectified variance.

    With psi_cal = (y^2 - 2*mu*y) - lam2*f_cal^2 + 2*mu*lam1*f_cal
    and psi_full = lam2*f^2 - 2*mu*lam1*f, returns
    (V_cal, V_full, cross) where V_cal = Var(psi_cal) on the
    calibration sample, V_full = Var(psi_full) on the full sample,
    and cross = Cov(psi_cal, psi_full) estimated on the calibration
    units (the calibration sample is a subset of the full sample,
    so the two terms are not independent). The Wald variance of the
    rectified variance is V_cal/n + V_full/N + 2*cross/N.
    """
    psi_cal = ((y_cal ** 2 - 2.0 * mu * y_cal)
               - lam2 * f_cal ** 2 + 2.0 * mu * lam1 * f_cal)
    psi_full = lam2 * f_full ** 2 - 2.0 * mu * lam1 * f_full
    psi_full_cal = lam2 * f_cal ** 2 - 2.0 * mu * lam1 * f_cal
    v_cal = float(np.var(psi_cal, ddof=1))
    v_full = float(np.var(psi_full, ddof=1))
    cross = float(np.cov(psi_cal, psi_full_cal)[0, 1])
    return v_cal, v_full, cross


def _fold_estimate(y_est, f_est, f_full, lam1, lam2):
    """One fold's rectified-variance estimate at fixed weights.

    Computes, on the estimation sample only (the full-sample pieces
    use the full ``f`` array, exactly as in the single-fit
    construction): the rectified moments, the plug-in variance
    ``m2 - mu^2``, the Var(mu) bias correction for that plug-in
    (same formula as the superseded single fit, with ``n`` replaced
    by the estimation-fold size), the corrected rectified variance
    (plug-in + correction), and the influence-function variance
    pieces (V_cal, V_full, cross) from
    ``_influence_variance_components`` at this fold's weights and
    this fold's rectified mean.
    """
    n_est, N = len(y_est), len(f_full)
    mu, m2 = _rectified_moments(y_est, f_est, f_full, lam1, lam2)
    g = y_est - lam1 * f_est
    var_mu = float(np.var(g, ddof=1) / n_est
                   + lam1 ** 2 * np.var(f_full, ddof=1) / N
                   + 2.0 * lam1 * np.cov(g, f_est)[0, 1] / N)
    plugin = float(m2 - mu ** 2)
    v_cal, v_full, cross = _influence_variance_components(
        y_est, f_est, f_full, lam1, lam2, float(mu))
    return {"rectified_mean": float(mu),
            "rectified_variance_plugin": plugin,
            "mean_variance_correction": var_mu,
            "rectified_variance": float(plugin + var_mu),
            "V_cal": v_cal, "V_full": v_full, "cross": cross,
            "n_estimation": int(n_est)}


def _psi_cal(y, f, lam1, lam2, mu):
    return ((y ** 2 - 2.0 * mu * y)
            - lam2 * f ** 2 + 2.0 * mu * lam1 * f)


def _psi_full(f, lam1, lam2, mu):
    return lam2 * f ** 2 - 2.0 * mu * lam1 * f


def _rectified_variance_single_fit_superseded(y_cal, f_cal, f_full):
    """SUPERSEDED single-fit construction (pre-cross-fitting).

    Tunes (lambda1, lambda2) on the whole calibration sample and
    estimates on that same sample. Kept only as a reference for the
    original phase-1 candidate; ``rectified_variance`` no longer
    uses it — the shipped candidate is the cross-fitted version.
    """
    lam1, lam2 = _tune_lambdas(y_cal, f_cal, f_full)
    est = _fold_estimate(y_cal, f_cal, f_full, lam1, lam2)
    n, N = len(y_cal), len(f_full)
    var_total = (est["V_cal"] / n + est["V_full"] / N
                 + 2.0 * est["cross"] / N)
    wald_se = float(np.sqrt(var_total)) if var_total > 0 else 0.0
    rect_var = est["rectified_variance"]
    wald_candidate = [float(rect_var - 1.645 * wald_se),
                      float(rect_var + 1.645 * wald_se)]
    return {"rectified_variance": rect_var,
            "rectified_variance_plugin":
                est["rectified_variance_plugin"],
            "mean_variance_correction":
                est["mean_variance_correction"],
            "rectified_mean": est["rectified_mean"],
            "lambda1": lam1, "lambda2": lam2,
            "estimator_construction": "single_fit_superseded",
            "wald_interval_candidate": wald_candidate,
            "candidate_interval": wald_candidate,
            "wald_se": wald_se,
            "wald_variance_components": {
                "V_cal": est["V_cal"], "V_full": est["V_full"],
                "cross": est["cross"],
                "var_total": float(var_total),
                "n_calibration": int(n), "N_full": int(N)},
            "interval": (wald_candidate if F3_INTERVAL_VALIDATED
                         else None),
            "interval_status": (
                "validated" if F3_INTERVAL_VALIDATED else
                "candidate_pending_validation")}


def rectified_variance(y_cal: np.ndarray, f_cal: np.ndarray,
                       f_full: np.ndarray) -> dict:
    """Rectified real variance from a paired calibration sample.

    A prediction-powered (PPI++-style) estimate of the real
    variance: the sim values on the full sample carry the shape,
    and a small paired calibration sample (real and sim values for
    the same units) rectifies the bias. The real mean and second
    moment are rectified jointly — each with its own weight
    (lambda1, lambda2), power-tuned jointly on the influence
    function of the variance itself. Returns the (possibly
    negative) variance, the rectified mean, and the tuned
    weights. Never truncated.

    Parameters
    ----------
    y_cal : numpy.ndarray
        Real values for the calibration units.
    f_cal : numpy.ndarray
        Sim values for the same calibration units (paired with
        ``y_cal``).
    f_full : numpy.ndarray
        Sim values for the full simulated sample (the calibration
        units are a subset of it).

    Returns
    -------
    dict
        ``rectified_variance`` (the headline estimate),
        ``rectified_variance_plugin``, ``rectified_mean``, the
        tuned ``lambda1`` / ``lambda2``, the cross-fit folds, the
        Wald variance components, and the candidate interval with
        its ``interval_status`` — ``"candidate_pending_validation"``
        in this version: no F3 interval construction has passed
        coverage validation, so ``interval`` is None and the
        candidate is reported for diagnosis only.

    Raises
    ------
    Refusal
        A5 if the calibration sample is too small to cross-fit
        (fewer than 6 units) or to tune weights (a tuning half
        under 3 units).

    Examples
    --------
    >>> import numpy as np
    >>> from spreadgate import rectified_variance
    >>> rng = np.random.default_rng(0)
    >>> f_full = rng.normal(0, 0.8, 2000)
    >>> y_cal = f_full[:100] / 0.8 + rng.normal(0, 0.1, 100)
    >>> out = rectified_variance(y_cal, f_full[:100], f_full)
    >>> round(out["rectified_variance"], 1)  # true Var(y) = 1.01
    1.0

    Construction: 2-fold CROSS-FITTING (v0.1.1 phase 2, the remedy
    prescribed when the single-fit Wald candidate under-covered at
    small n). The calibration sample is split by position into two
    halves (first half / second half; sizes differ by at most one).
    For each estimation half, (lambda1, lambda2) are tuned by
    ``_tune_lambdas`` on the OTHER half only, and the fold's
    rectified-variance estimate — rectified moments, plug-in
    ``m2 - mu^2``, and its Var(mu) bias correction, all exactly as
    in ``_fold_estimate`` — is computed on the estimation half,
    with the full-sample pieces taken from the full ``f`` array.
    The shipped estimate is the plain average of the two fold
    estimates; ``rectified_variance_plugin``,
    ``mean_variance_correction`` and ``rectified_mean`` are the
    corresponding averages of the fold pieces, and the top-level
    ``lambda1`` / ``lambda2`` are the averages of the two folds'
    weights (the per-fold weights are in ``crossfit_folds``).

    The plug-in form m2 - mu^2 is biased low: E[mu^2] = mu^2 +
    Var(mu), so the raw form understates the variance by Var(mu) —
    about 1/n of the variance at small calibration sizes (the
    labelled-only special case is the familiar ddof=0 bias). Each
    fold's returned estimate adds back its own Var(mu) correction
    (with n = the estimation-fold size), so the average of the
    fold estimates is corrected for the average fold bias, which
    is exactly the bias of the averaged plug-in. The raw plug-in
    average is returned alongside as ``rectified_variance_plugin``.

    Wald variance of the averaged estimator — derivation. Write
    each fold estimate, linearised, as a calibration mean of
    psi_cal,k over its estimation half plus a full-sample mean of
    psi_full,k (k = 0, 1), with fold-specific weights and fold
    rectified means in the psi's. The averaged estimator is
    theta_bar = (theta_0 + theta_1) / 2, i.e. its calibration part
    is the average of the two fold calibration means and its
    full-sample part is the full-sample mean of the AVERAGED full
    influence function psi_full_bar = (psi_full,0 + psi_full,1)/2.
    The two estimation halves are disjoint, so — given the full
    sample — the two calibration means are independent and their
    contributions enter with the 1/2 averaging factor squared:

        Var_cal part = (1/4) * (V_cal,0 / n_0 + V_cal,1 / n_1),

    with each fold's V_cal divided by ITS OWN estimation-fold
    size n_k (not the full n). The full sample is SHARED by both
    folds, so its contribution is NOT averaged away; keeping the
    current construction's form ``V_full / N`` with the fold
    pieces combined first gives

        V_full,combined = Var(psi_full_bar)
                        = (V_full,0 + V_full,1
                           + 2 * Cov(psi_full,0, psi_full,1)) / 4,
        Var_full part   = V_full,combined / N,

    where the covariance is on the full sample. Likewise the
    cross term keeps the current form ``2 * cross / N``, with

        cross_combined = (cross_0 + cross_0,other
                          + cross_1 + cross_1,other) / 4,

    where cross_k = Cov(psi_cal,k, psi_full,k) on estimation
    half k (the ``cross`` of ``_influence_variance_components``)
    and cross_k,other = Cov(psi_cal,k, psi_full,other) on
    estimation half k — needed because half k's calibration units
    also enter the OTHER fold's full-sample mean. Sanity check:
    when both folds use identical weights and means, these
    formulas collapse exactly to the single-fit
    V_cal/n + V_full/N + 2*cross/N. In
    ``wald_variance_components``, ``V_cal`` is the effective
    value n * (Var_cal part) so that ``V_cal / n`` reproduces
    the calibration contribution, ``V_full`` is
    V_full,combined, ``cross`` is cross_combined, and the three
    contributions are also reported separately.
    """
    y_cal = np.asarray(y_cal, float)
    f_cal = np.asarray(f_cal, float)
    f_full = np.asarray(f_full, float)
    n, N = len(y_cal), len(f_full)
    if n < 6:
        raise Refusal(
            "A5", "calibration sample too small to cross-fit: "
                  "each tuning half needs at least 3 units.")
    split = n // 2
    halves = [(y_cal[:split], f_cal[:split]),
              (y_cal[split:], f_cal[split:])]
    folds = []
    for est_idx in (0, 1):
        tune_idx = 1 - est_idx
        y_tune, f_tune = halves[tune_idx]
        y_est, f_est = halves[est_idx]
        lam1, lam2 = _tune_lambdas(y_tune, f_tune, f_full)
        est = _fold_estimate(y_est, f_est, f_full, lam1, lam2)
        folds.append({"estimation_fold": est_idx,
                      "tuning_fold": tune_idx,
                      "n_tuning": int(len(y_tune)),
                      "lambda1": lam1, "lambda2": lam2, **est})
    rect_var = float(np.mean([fd["rectified_variance"]
                              for fd in folds]))
    plugin = float(np.mean([fd["rectified_variance_plugin"]
                            for fd in folds]))
    var_mu = float(np.mean([fd["mean_variance_correction"]
                            for fd in folds]))
    mu = float(np.mean([fd["rectified_mean"] for fd in folds]))
    lam1 = float(np.mean([fd["lambda1"] for fd in folds]))
    lam2 = float(np.mean([fd["lambda2"] for fd in folds]))
    # Combined influence-function variance (see docstring).
    psi_full_folds = [
        _psi_full(f_full, fd["lambda1"], fd["lambda2"],
                  fd["rectified_mean"]) for fd in folds]
    cov_full_01 = float(np.cov(psi_full_folds[0],
                               psi_full_folds[1])[0, 1])
    cal_contrib = 0.25 * sum(fd["V_cal"] / fd["n_estimation"]
                             for fd in folds)
    v_full_combined = 0.25 * (folds[0]["V_full"] + folds[1]["V_full"]
                              + 2.0 * cov_full_01)
    full_contrib = v_full_combined / N
    cross_terms = []
    for k in (0, 1):
        other = 1 - k
        y_est, f_est = halves[k]
        psi_cal_k = _psi_cal(y_est, f_est, folds[k]["lambda1"],
                             folds[k]["lambda2"],
                             folds[k]["rectified_mean"])
        psi_full_other_on_est = _psi_full(
            f_est, folds[other]["lambda1"], folds[other]["lambda2"],
            folds[other]["rectified_mean"])
        cross_other = float(np.cov(psi_cal_k,
                                   psi_full_other_on_est)[0, 1])
        folds[k]["cross_other_fold"] = cross_other
        cross_terms.append(folds[k]["cross"] + cross_other)
    cross_combined = 0.25 * sum(cross_terms)
    cross_contrib = 2.0 * cross_combined / N
    var_total = cal_contrib + full_contrib + cross_contrib
    wald_se = float(np.sqrt(var_total)) if var_total > 0 else 0.0
    wald_candidate = [float(rect_var - 1.645 * wald_se),
                      float(rect_var + 1.645 * wald_se)]
    return {"rectified_variance": rect_var,
            "rectified_variance_plugin": plugin,
            "mean_variance_correction": var_mu,
            "rectified_mean": mu, "lambda1": lam1, "lambda2": lam2,
            "estimator_construction": "crossfitted_2fold",
            "crossfit_folds": folds,
            "wald_interval_candidate": wald_candidate,
            "candidate_interval": wald_candidate,
            "wald_se": wald_se,
            "wald_variance_components": {
                "V_cal": float(n * cal_contrib),
                "V_full": float(v_full_combined),
                "cross": float(cross_combined),
                "cal_contribution": float(cal_contrib),
                "full_contribution": float(full_contrib),
                "cross_contribution": float(cross_contrib),
                "cov_full_folds": cov_full_01,
                "var_total": float(var_total),
                "n_calibration": int(n), "N_full": int(N),
                "crossfitted": True},
            "interval": (wald_candidate if F3_INTERVAL_VALIDATED
                         else None),
            "interval_status": (
                "validated" if F3_INTERVAL_VALIDATED else
                "candidate_pending_validation")}


def _curve_repeats(y, f, n, n_repeats, rng):
    """Per-repeat rectified variances at calibration size n.

    Each repeat is ONE calibration draw: a subsample of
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
    wald_candidates = []
    all_idx = np.arange(n_paired)
    for _ in range(n_repeats):
        cal = rng.choice(n_paired, size=n, replace=False)
        held = np.setdiff1d(all_idx, cal)
        rv = rectified_variance(y[cal], f[cal], f)
        rect_vars.append(rv["rectified_variance"])
        wald_candidates.append(rv["wald_interval_candidate"])
        if len(held) >= 5:
            held_var = float(np.var(y[held], ddof=1))
            if rv["rectified_variance"] > 0 and held_var > 0:
                gaps.append(abs(np.log(
                    np.sqrt(rv["rectified_variance"])
                    / np.sqrt(held_var))))
    return rect_vars, gaps, wald_candidates


def _curve_point(y, f, n, n_repeats, rng):
    """The curve point at n: mean over single calibration draws."""
    rect_vars, _, _wald = _curve_repeats(y, f, n, n_repeats, rng)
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

#: Whether the PPI-style Wald interval (see ``rectified_variance``)
#: has passed coverage validation. It has NOT been validated yet:
#: the candidate interval is exposed in the output as a candidate
#: only (``interval_status: 'candidate_pending_validation'``) and
#: the public interval field stays null/withheld until the
#: coordinator flips this flag after the F3 validation run in
#: tests/recovery/run_f3_validation.py passes (see VALIDATION.md).
F3_INTERVAL_VALIDATED = False


def recalibration_curve(paired: pd.DataFrame,
                        n_grid: list | None = None,
                        n_repeats: int = 200, n_boot: int = 200,
                        n_inner_repeats: int = 20,
                        seed: int = 20261205) -> dict:
    """Recalibration curve over calibration sizes.

    At each calibration size n the point estimate is the mean,
    over ``n_repeats`` single calibration draws (subsamples
    without replacement; no bootstrap), of the bias-corrected
    rectified variance. Each curve point is labelled plainly as
    what it is: the average over subsamples of this dataset. It
    is NOT what one calibration sample of size n delivers on a
    fresh population: the curve averages subsamples of one fixed
    sample and converges to the full-sample estimate as n grows.
    The spread across those draws (SD and IQR) is reported as
    the precision at n; the repeat SD is also reported
    finite-population corrected (divided by sqrt(1 - n/N),
    where N is the full paired sample size), in the field
    ``rectified_variance_repeat_sd_fpc``.

    Intervals: the percentile interval of an outer unit bootstrap
    of the curve point itself (weights re-tuned inside every
    draw), reported only when that construction has passed
    coverage validation in the recovery suite
    (F3_INTERVALS_VALIDATED); otherwise the interval field is
    null and the curve is point estimates + precision only.
    No monotonicity is asserted.

    Parameters
    ----------
    paired : pandas.DataFrame
        The paired unit frame from :func:`spreadgate.paired_frame`
        (columns ``y_real``, ``y_sim``), one row per unit.
    n_grid : list of int, optional
        Calibration sizes to evaluate (default
        ``[10, 25, 50, 100, 200, 400]``, truncated to sizes below
        the paired sample size).
    n_repeats : int
        Single calibration draws per size (default 200).
    n_boot, n_inner_repeats : int
        Outer-bootstrap settings, used only if intervals are ever
        validated on.
    seed : int
        Random seed.

    Returns
    -------
    dict
        ``points`` (one per calibration size: the rectified
        variance point estimate, repeat SD — also
        finite-population corrected — IQR, the corrected spread
        ratio, and the interval field with its status),
        ``headline`` (the full-sample rectified variance),
        ``n_paired`` and both sides' uncorrected SDs.

    Raises
    ------
    Refusal
        A6 if fewer than 10 paired units are available.

    Examples
    --------
    >>> import numpy as np
    >>> import pandas as pd
    >>> from spreadgate import recalibration_curve
    >>> rng = np.random.default_rng(0)
    >>> y = rng.normal(0, 1.0, 300)
    >>> paired = pd.DataFrame({"y_real": y,
    ...                        "y_sim": 0.8 * y + rng.normal(0, 0.1, 300)})
    >>> curve = recalibration_curve(paired, n_grid=[25, 50],
    ...                             n_repeats=20)
    >>> [p["n_calibration"] for p in curve["points"]]
    [25, 50]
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
        rect_vars, gaps, wald_cands = _curve_repeats(
            y, f, n, n_repeats, rng)
        rect_vars = np.array(rect_vars)
        wald_cands = np.array(wald_cands)
        point = float(np.mean(rect_vars))
        repeat_sd = float(np.std(rect_vars, ddof=1))
        fpc_factor = float(np.sqrt(1.0 - n / n_paired)) \
            if n < n_paired else 0.0
        repeat_sd_fpc = (float(repeat_sd / fpc_factor)
                         if fpc_factor > 0 else None)
        wald_candidate_point = [float(np.mean(wald_cands[:, 0])),
                                float(np.mean(wald_cands[:, 1]))]
        corrected_ratio = (sd_sim_full / np.sqrt(point)
                           if point > 0 else None)
        ci = None
        if F3_INTERVALS_VALIDATED:
            ci = [float(x) for x in outer_bootstrap_interval(
                y, f, n, rng, n_boot=n_boot,
                n_inner_repeats=n_inner_repeats)]
        points.append({
            "n_calibration": int(n),
            "curve_point_label": "the average over subsamples of "
                                 "this dataset",
            "rectified_variance": point,
            "rectified_variance_median": float(np.median(rect_vars)),
            "rectified_variance_repeat_sd": repeat_sd,
            "rectified_variance_repeat_sd_fpc": repeat_sd_fpc,
            "repeat_sd_finite_population_corrected": True,
            "repeat_precision_note": (
                "finite-population corrected repeat SD: "
                "rectified_variance_repeat_sd_fpc = "
                "rectified_variance_repeat_sd / sqrt(1 - n/N), "
                "where N is the full paired sample size"),
            "wald_interval_candidate": wald_candidate_point,
            "candidate_interval": wald_candidate_point,
            "rectified_variance_repeat_q25": float(np.percentile(
                rect_vars, 25)),
            "rectified_variance_repeat_q75": float(np.percentile(
                rect_vars, 75)),
            "rectified_variance_ci90_pointwise": ci,
            "interval_status": (
                "outer unit bootstrap of the curve point; "
                "coverage-validated in the recovery suite"
                if ci is not None else
                "withheld — the Wald candidate interval is "
                "candidate_pending_validation and no interval "
                "construction has passed coverage validation; "
                "point estimates and repeat precision only"),
            "heldout_abs_log_spread_gap_median":
                float(np.median(gaps)) if gaps else None,
            "corrected_spread_ratio": (float(corrected_ratio)
                                       if corrected_ratio else None),
            "negative_rectified_variance_share":
                float(np.mean(rect_vars < 0)),
        })
    headline = rectified_variance(y, f, f)
    return {"points": points, "headline": headline,
            "curve_point_label": "the average over subsamples of "
                                 "this dataset",
            "curve_point_definition": (
                "each curve point is the average over subsamples "
                "of this dataset; the curve averages subsamples of "
                "one fixed sample and converges to the full-sample "
                "estimate as n grows — it is not what one "
                "calibration sample of size n delivers on a fresh "
                "population"),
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

    Parameters
    ----------
    paired : pandas.DataFrame
        The paired unit frame from :func:`spreadgate.paired_frame`
        (columns ``y_real``, ``y_sim``).
    seed : int
        Random seed for the cross-fit split.

    Returns
    -------
    dict
        ``crossfitted_rescaled_spread_ratio``, the full-fit
        ``slope_full_fit``, ``correlation_sim_real``, the
        ``raw_spread_ratio``, and a ``measures`` / ``note`` pair
        stating what the estimand is and is not.

    Examples
    --------
    >>> import numpy as np
    >>> import pandas as pd
    >>> from spreadgate import affine_rescaling
    >>> rng = np.random.default_rng(0)
    >>> y = rng.normal(0, 1.0, 200)
    >>> paired = pd.DataFrame({"y_real": y,
    ...                        "y_sim": 0.9 * y + rng.normal(0, 0.4, 200)})
    >>> out = affine_rescaling(paired)
    >>> out["estimand"]
    'affine_rescaling_transportability'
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
