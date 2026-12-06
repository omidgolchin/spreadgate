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
