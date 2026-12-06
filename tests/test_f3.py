import numpy as np
import pandas as pd
import pytest

from spreadgate import (
    Refusal,
    aggregate,
    paired_frame,
    recalibration_curve,
    rectified_variance,
)


def make_paired(rng, n=600, sim_scale=0.6, noise=0.3):
    """Real Y with variance 1; sim f is a compressed, noisy view of Y."""
    y = rng.normal(0, 1, n)
    f = sim_scale * y + rng.normal(0, noise, n)
    return y, f


def test_rectified_variance_recovers_known_truth():
    rng = np.random.default_rng(7)
    y, f = make_paired(rng)
    rv = rectified_variance(y, f, f)
    # True real variance is 1.0; sim variance is ~0.45.
    assert abs(rv["rectified_variance"] - 1.0) < 0.25
    uncorrected_error = abs(np.var(f, ddof=1) - 1.0)
    rectified_error = abs(rv["rectified_variance"] - 1.0)
    assert rectified_error < uncorrected_error


def test_rectified_variance_can_be_negative_and_is_not_truncated():
    # A small calibration sample whose sim values do not cover the
    # full sim population can rectify below zero; the value must be
    # shown exactly as computed, not clipped at zero.
    found_negative = False
    for s in range(100):
        r = np.random.default_rng(s)
        y = r.normal(0, 0.3, 12)
        f_cal = r.normal(0, 1, 12)
        f_full = r.normal(4, 1, 500)
        rv = rectified_variance(y, f_cal, f_full)
        if rv["rectified_variance"] < 0:
            found_negative = True
            break
    assert found_negative


def test_curve_runs_and_truncates_at_available_n():
    rng = np.random.default_rng(11)
    y, f = make_paired(rng, n=120)
    paired = pd.DataFrame({"unit_id": range(120), "y_real": y, "y_sim": f})
    curve = recalibration_curve(paired, n_grid=[10, 25, 50, 100, 500],
                                n_repeats=8, seed=1)
    ns = [p["n_calibration"] for p in curve["points"]]
    assert max(ns) < 120  # truncated at available paired n
    # Intervals are withheld: no interval construction has passed
    # coverage validation, so every point is point-estimate only.
    for p in curve["points"]:
        assert p["rectified_variance_ci90_pointwise"] is None
        assert "withheld" in p["interval_status"]
        assert "interval_label" not in p


def test_pairing_failures_refuse_A6():
    # zero overlap
    df = pd.DataFrame({"unit_id": [1, 2, 3, 7, 8, 9],
                       "source": ["real"] * 3 + ["sim"] * 3,
                       "value": [1.0, 2.0, 3.0, 1.0, 2.0, 3.0]})
    with pytest.raises(Refusal) as ei:
        paired_frame(aggregate(df))
    assert ei.value.code == "A6"
    # partial overlap
    df2 = pd.DataFrame({"unit_id": [1, 2, 3, 1, 2],
                        "source": ["real"] * 3 + ["sim"] * 2,
                        "value": [1.0, 2.0, 3.0, 1.5, 2.5]})
    with pytest.raises(Refusal) as ei2:
        paired_frame(aggregate(df2))
    assert ei2.value.code == "A6"


def test_affine_rescaling_is_a_separate_estimand():
    from spreadgate import affine_rescaling
    rng = np.random.default_rng(5)
    y, f = make_paired(rng, n=200)
    paired = pd.DataFrame({"unit_id": range(200), "y_real": y, "y_sim": f})
    out = affine_rescaling(paired)
    assert out["estimand"] == "affine_rescaling_transportability"
    assert "points" not in out  # never part of the curve structure
    # The number measures per-unit coupling (slope x raw ratio), and
    # the output must say so — it is not a spread-fidelity verdict.
    assert "not a verdict on spread fidelity" in out["note"]
    assert "coupling" in out["measures"]
    expected = abs(out["slope_full_fit"]) * out["raw_spread_ratio"]
    assert abs(out["crossfitted_rescaled_spread_ratio"] - expected) < 0.1


def test_rectified_variance_bias_correction():
    # The plug-in m2 - mu^2 understates the variance by Var(mu)
    # (~1/n at small calibration sizes); the returned estimate
    # adds the correction back. Across fresh samples at n = 25
    # the corrected mean must sit closer to the truth than the
    # plug-in mean.
    corrected, plugin = [], []
    for m in range(200):
        r = np.random.default_rng(555000 + m)
        y, f = make_paired(r, n=300)
        cal = r.choice(300, size=25, replace=False)
        rv = rectified_variance(y[cal], f[cal], f)
        corrected.append(rv["rectified_variance"])
        plugin.append(rv["rectified_variance_plugin"])
    # make_paired: Var(y) = 1 by construction.
    assert abs(np.mean(corrected) - 1.0) < abs(np.mean(plugin) - 1.0)
    assert abs(np.mean(corrected) - 1.0) < 0.06


def test_curve_reports_precision_across_single_draws():
    # The curve point is the mean over single calibration draws
    # (no bootstrap, no median-of-resamples), and the spread
    # across draws is reported as the precision at n: it must
    # shrink as n grows.
    rng = np.random.default_rng(11)
    y, f = make_paired(rng, n=400)
    paired = pd.DataFrame({"unit_id": range(400), "y_real": y,
                           "y_sim": f})
    curve = recalibration_curve(paired, n_grid=[25, 200],
                                n_repeats=60, seed=1)
    pts = {p["n_calibration"]: p for p in curve["points"]}
    for p in pts.values():
        assert p["rectified_variance_repeat_sd"] > 0
        assert p["rectified_variance_repeat_q25"] \
            <= p["rectified_variance_median"] \
            <= p["rectified_variance_repeat_q75"]
    assert pts[200]["rectified_variance_repeat_sd"] \
        < pts[25]["rectified_variance_repeat_sd"]


def test_wald_interval_components_hand_calculation():
    # Independent hand calculation of the CROSS-FITTED construction
    # (coded here from the pieces, not by calling the package's
    # helpers): split the calibration sample in halves; each fold's
    # estimate uses its reported (lambda1, lambda2) — tuned on the
    # other half — and its own rectified moments / Var(mu)
    # correction on its estimation half; the combined estimate is
    # the fold average. The Wald variance combines the pieces as
    # documented in rectified_variance: calibration part
    # (1/4) * sum_k V_cal,k / n_k, full part Var((psi_full,0 +
    # psi_full,1)/2) / N, cross part 2 * cross_combined / N with
    # cross_combined the average over folds of (cross_k +
    # cross_k,other) / 2.
    rng = np.random.default_rng(23)
    y, f = make_paired(rng, n=300)
    cal = rng.choice(300, size=50, replace=False)
    y_cal, f_cal, f_full = y[cal], f[cal], f
    rv = rectified_variance(y_cal, f_cal, f_full)
    n, N = len(y_cal), len(f_full)
    split = n // 2
    halves = [(y_cal[:split], f_cal[:split]),
              (y_cal[split:], f_cal[split:])]
    folds = rv["crossfit_folds"]
    assert len(folds) == 2
    psi_fulls, fold_vars = [], []
    cal_contrib = 0.0
    cross_sum = 0.0
    for k in (0, 1):
        fd = folds[k]
        assert fd["estimation_fold"] == k
        assert fd["tuning_fold"] == 1 - k
        lam1, lam2 = fd["lambda1"], fd["lambda2"]
        y_est, f_est = halves[k]
        n_k = len(y_est)
        assert fd["n_estimation"] == n_k
        assert fd["n_tuning"] == len(halves[1 - k][0])
        mu = lam1 * f_full.mean() + np.mean(y_est - lam1 * f_est)
        m2 = (lam2 * np.mean(f_full ** 2)
              + np.mean(y_est ** 2 - lam2 * f_est ** 2))
        g = y_est - lam1 * f_est
        var_mu = float(np.var(g, ddof=1) / n_k
                       + lam1 ** 2 * np.var(f_full, ddof=1) / N
                       + 2.0 * lam1 * np.cov(g, f_est)[0, 1] / N)
        plugin = float(m2 - mu ** 2)
        assert abs(fd["rectified_mean"] - mu) < 1e-9
        assert abs(fd["rectified_variance_plugin"] - plugin) < 1e-9
        assert abs(fd["mean_variance_correction"] - var_mu) < 1e-9
        assert abs(fd["rectified_variance"]
                   - (plugin + var_mu)) < 1e-9
        fold_vars.append(plugin + var_mu)
        psi_cal = ((y_est ** 2 - 2.0 * mu * y_est)
                   - lam2 * f_est ** 2 + 2.0 * mu * lam1 * f_est)
        psi_full = lam2 * f_full ** 2 - 2.0 * mu * lam1 * f_full
        psi_fulls.append(psi_full)
        psi_full_cal = lam2 * f_est ** 2 - 2.0 * mu * lam1 * f_est
        v_cal = float(np.var(psi_cal, ddof=1))
        cross = float(np.cov(psi_cal, psi_full_cal)[0, 1])
        assert abs(fd["V_cal"] - v_cal) < 1e-9
        assert abs(fd["V_full"]
                   - float(np.var(psi_full, ddof=1))) < 1e-9
        assert abs(fd["cross"] - cross) < 1e-9
        cal_contrib += v_cal / n_k
        # cross_k,other needs the other fold's psi_full on this half.
        lam_o1, lam_o2 = folds[1 - k]["lambda1"], folds[1 - k]["lambda2"]
        mu_o = folds[1 - k]["rectified_mean"]
        psi_full_other = (lam_o2 * f_est ** 2
                          - 2.0 * mu_o * lam_o1 * f_est)
        cross_other = float(np.cov(psi_cal, psi_full_other)[0, 1])
        assert abs(fd["cross_other_fold"] - cross_other) < 1e-9
        cross_sum += cross + cross_other
    cal_contrib *= 0.25
    v_full_combined = float(np.var((psi_fulls[0] + psi_fulls[1]) / 2,
                                   ddof=1))
    cross_combined = cross_sum / 4.0
    var_total = (cal_contrib + v_full_combined / N
                 + 2.0 * cross_combined / N)
    se = float(np.sqrt(var_total))
    assert abs(rv["rectified_variance"] - np.mean(fold_vars)) < 1e-9
    comp = rv["wald_variance_components"]
    assert comp["crossfitted"] is True
    assert abs(comp["V_cal"] - n * cal_contrib) < 1e-9
    assert abs(comp["V_full"] - v_full_combined) < 1e-9
    assert abs(comp["cross"] - cross_combined) < 1e-9
    assert abs(comp["var_total"] - var_total) < 1e-9
    assert abs(rv["wald_se"] - se) < 1e-9
    lo = rv["rectified_variance"] - 1.645 * se
    hi = rv["rectified_variance"] + 1.645 * se
    assert abs(rv["wald_interval_candidate"][0] - lo) < 1e-9
    assert abs(rv["wald_interval_candidate"][1] - hi) < 1e-9
    # Ships only if validation passes: candidate only for now.
    assert rv["interval_status"] == "candidate_pending_validation"
    assert rv["interval"] is None


def test_crossfitting_actually_engages():
    # Constructed so the two halves have very different sim-real
    # coupling (first half: f tracks y closely; second half: f is
    # independent noise), so tuning on one half and estimating on
    # the other must produce different fold weights — a single-fit
    # construction could not produce this fold structure at all.
    rng = np.random.default_rng(0)
    half = 100
    y1 = rng.normal(0, 1, half)
    f1 = 0.9 * y1 + rng.normal(0, 0.2, half)
    y2 = rng.normal(0, 1, half)
    f2 = rng.normal(0, 1, half)
    y = np.concatenate([y1, y2])
    f = np.concatenate([f1, f2])
    rv = rectified_variance(y, f, f)
    assert rv["estimator_construction"] == "crossfitted_2fold"
    folds = rv["crossfit_folds"]
    assert len(folds) == 2
    assert folds[0]["tuning_fold"] == 1
    assert folds[1]["tuning_fold"] == 0
    assert folds[0]["n_estimation"] == folds[1]["n_estimation"] == half
    pair0 = (folds[0]["lambda1"], folds[0]["lambda2"])
    pair1 = (folds[1]["lambda1"], folds[1]["lambda2"])
    assert pair0 != pair1
    # The shipped estimate is exactly the average of the folds.
    assert abs(rv["rectified_variance"]
               - np.mean([fd["rectified_variance"]
                          for fd in folds])) < 1e-12
    assert abs(rv["lambda1"]
               - np.mean([fd["lambda1"] for fd in folds])) < 1e-12


def test_curve_point_label_and_fpc_repeat_sd():
    rng = np.random.default_rng(11)
    y, f = make_paired(rng, n=200)
    paired = pd.DataFrame({"unit_id": range(200), "y_real": y, "y_sim": f})
    curve = recalibration_curve(paired, n_grid=[50], n_repeats=10, seed=1)
    assert curve["curve_point_label"] == \
        "the average over subsamples of this dataset"
    p = curve["points"][0]
    assert p["curve_point_label"] == \
        "the average over subsamples of this dataset"
    # FPC: repeat_sd_fpc = repeat_sd / sqrt(1 - n/N), N = 200, n = 50.
    expected = p["rectified_variance_repeat_sd"] / np.sqrt(1 - 50 / 200)
    assert abs(p["rectified_variance_repeat_sd_fpc"] - expected) < 1e-12
    assert p["repeat_sd_finite_population_corrected"] is True
    assert "finite-population corrected" in p["repeat_precision_note"]
    # Candidate Wald interval present, public interval still withheld.
    assert p["wald_interval_candidate"] is not None
    assert p["rectified_variance_ci90_pointwise"] is None
    assert "candidate_pending_validation" in p["interval_status"]
