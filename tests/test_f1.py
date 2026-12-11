import numpy as np
import pandas as pd
import pytest

from spreadgate import (
    Refusal,
    build_f1_report,
    f1_corrected_spread,
    render_markdown,
)


def make_df(n=200, R=5, tau_r=1.0, tau_s=0.8, sig_r=1.0, sig_s=1.0,
            seed=7, paired_units=True):
    rng = np.random.default_rng(seed)
    a_r = rng.normal(0, tau_r, n)
    a_s = rng.normal(0, tau_s, n)
    rows = {"unit_id": [], "source": [], "replicate": [], "value": []}
    for source, a, sig in (("real", a_r, sig_r), ("sim", a_s, sig_s)):
        for i in range(n):
            for k in range(R):
                rows["unit_id"].append(i)
                rows["source"].append(source)
                rows["replicate"].append(k)
                rows["value"].append(a[i] + rng.normal(0, sig))
    return pd.DataFrame(rows)


def test_estimator_recovers_tau2_unbalanced_heteroscedastic():
    # Known truth: tau2_real = 1, tau2_sim = 0.64 -> ratio 0.8.
    rng = np.random.default_rng(11)
    rows = {"unit_id": [], "source": [], "replicate": [], "value": []}
    for source, tau, sig0 in (("real", 1.0, 0.5), ("sim", 0.8, 1.5)):
        for i in range(400):
            a = rng.normal(0, tau)
            sig_i = sig0 * (0.5 + (i % 5) / 4.0)  # heteroscedastic
            for k in range(2 + (i % 7)):           # unbalanced R
                rows["unit_id"].append(i)
                rows["source"].append(source)
                rows["replicate"].append(k)
                rows["value"].append(a + rng.normal(0, sig_i))
    out = f1_corrected_spread(pd.DataFrame(rows),
                              replicate_scope="seed_only", n_boot=400)
    assert out["status"] == "ok"
    assert abs(out["components"]["real"]["tau2"] - 1.0) < 0.25
    assert abs(out["components"]["sim"]["tau2"] - 0.64) < 0.25
    assert abs(out["ratio"] - 0.8) < 0.12
    assert out["ci90_ratio"][0] < 0.8 < out["ci90_ratio"][1]
    # Uncorrected variances are inflated by seed noise; corrected not.
    assert out["components"]["sim"]["uncorrected_variance"] \
        > out["components"]["sim"]["tau2"]


def test_few_units_gate_abstains_A10():
    # n = 20 per side: below the recovery floor, the gate abstains
    # even though a ratio and interval are produced.
    rep = build_f1_report(make_df(n=20, R=5), replicate_scope="seed_only",
                          n_boot=200)
    assert rep["gate"]["verdict"] == "abstain"
    assert rep["gate"]["gating_mode"] == \
        "few_units_below_recovery_floor_A10"
    assert rep["verdict_block"]["verdict"] == "abstain"


def test_heavy_tailed_gate_abstains_A9():
    rng = np.random.default_rng(3)
    rows = {"unit_id": [], "source": [], "replicate": [], "value": []}
    for source, tau in (("real", 1.0), ("sim", 0.85)):
        a = tau * rng.normal(0, 1, 200)
        a[:12] *= 7.0  # heavy tail: excess kurtosis far above 10
        for i in range(200):
            for k in range(5):
                rows["unit_id"].append(i)
                rows["source"].append(source)
                rows["replicate"].append(k)
                rows["value"].append(a[i] + rng.normal(0, 1))
    rep = build_f1_report(pd.DataFrame(rows),
                          replicate_scope="seed_only", n_boot=200)
    assert rep["gate"]["verdict"] == "abstain"
    assert rep["gate"]["gating_mode"] == "heavy_tailed_kurtosis_A9"


def test_replicate_scope_is_required_no_default():
    # A missing scope raises a Refusal (A8) that says what to
    # declare — not a bare Python TypeError.
    df = make_df(n=30, R=3)
    with pytest.raises(Refusal) as ei:
        f1_corrected_spread(df, n_boot=50)
    assert ei.value.code == "A8"
    assert "seed_only" in ei.value.reason
    with pytest.raises(Refusal) as ei2:
        build_f1_report(df, n_boot=50)
    assert ei2.value.code == "A8"


def test_scope_whitelist_rejects_free_text():
    # With a config column present, the old code accepted ANY scope
    # string. Only 'seed_only' and 'seed+<dimension>' are allowed.
    df = make_df(n=30, R=3)
    df["config"] = "a"
    for bad_scope in ("temperature_only", "seeds", "seed + prompt",
                      "seed+", "SEED_ONLY", "seed+Prompt"):
        with pytest.raises(Refusal) as ei:
            f1_corrected_spread(df, replicate_scope=bad_scope,
                                n_boot=50)
        assert ei.value.code == "A8", bad_scope
    # v0.1.1: seed+<dimension> is well-formed but not validated --
    # it refuses A8 (see the dedicated Item 4 tests below).
    with pytest.raises(Refusal) as ei:
        f1_corrected_spread(df, replicate_scope="seed+prompt",
                            n_boot=50)
    assert ei.value.code == "A8"
    assert "not validated in this version" in ei.value.reason


def test_missing_key_rows_refuse_instead_of_silent_loss():
    # Rows with a missing replicate or unit_id used to be dropped
    # by the groupby without a word (a 60-unit input silently
    # became 55 units). F1 now refuses (A5) with the counts.
    df = make_df(n=60, R=3)
    bad = df.copy()
    bad.loc[bad.index[:10], "replicate"] = np.nan
    bad.loc[bad.index[10:15], "unit_id"] = np.nan
    with pytest.raises(Refusal) as ei:
        f1_corrected_spread(bad, replicate_scope="seed_only",
                            n_boot=50)
    assert ei.value.code == "A5"
    assert "replicate: 10 rows" in ei.value.reason
    assert "unit_id: 5 rows" in ei.value.reason


def test_A8_non_seed_scope_without_config():
    df = make_df(n=30, R=3)
    with pytest.raises(Refusal) as ei:
        f1_corrected_spread(df, replicate_scope="seed+temperature",
                            n_boot=50)
    assert ei.value.code == "A8"


def test_config_pooling_runs_and_scope_in_verdict_block():
    # CHANGED in v0.1.1 (Item 4): this test previously asserted the
    # seed+prompt config-pooling path runs and lands in the verdict
    # block. That path is now refused (A8, not validated in this
    # version); the config-pooling code stays in f1.py but is
    # unreachable from the public API. Renamed behaviour is covered
    # by test_seed_plus_dimension_refuses_A8_not_validated below.
    df = make_df(n=60, R=4)
    df["config"] = np.where(df["replicate"] < 2, "promptA", "promptB")
    with pytest.raises(Refusal) as ei:
        build_f1_report(df, replicate_scope="seed+prompt", n_boot=200)
    assert ei.value.code == "A8"
    assert "not validated in this version" in ei.value.reason


def test_A1_truncation_at_zero_reports_components_no_ratio():
    # Sim side: no between-unit variance at all, pure seed noise.
    rng = np.random.default_rng(5)
    rows = {"unit_id": [], "source": [], "replicate": [], "value": []}
    for i in range(120):
        a = rng.normal(0, 1.0)
        for k in range(4):
            rows["unit_id"].append(i)
            rows["source"].append("real")
            rows["replicate"].append(k)
            rows["value"].append(a + rng.normal(0, 0.5))
    for i in range(120):
        # Antithetic draws: every unit mean is exactly 0, so the
        # between-unit variance is 0 while within-unit noise is
        # positive -> tau2 = -noise < 0, truncating by construction.
        x = rng.normal(0, 1.0)
        for k, v in enumerate((x, -x, x, -x)):
            rows["unit_id"].append(i)
            rows["source"].append("sim")
            rows["replicate"].append(k)
            rows["value"].append(v)
    out = f1_corrected_spread(pd.DataFrame(rows),
                              replicate_scope="seed_only", n_boot=200)
    assert out["status"] == "refused"
    assert out["refusal"]["code"] == "A1"
    assert "ratio" not in out
    assert out["components"]["sim"]["tau2_truncated_at_zero"]


def test_one_side_replicates_corrects_that_side_only():
    rng = np.random.default_rng(9)
    rows = {"unit_id": [], "source": [], "replicate": [], "value": []}
    for i in range(150):
        a = rng.normal(0, 1.0)
        rows["unit_id"].append(i)
        rows["source"].append("real")
        rows["replicate"].append(0)
        rows["value"].append(a + rng.normal(0, 0.3))
        b = rng.normal(0, 0.9)
        for k in range(5):
            rows["unit_id"].append(i)
            rows["source"].append("sim")
            rows["replicate"].append(k)
            rows["value"].append(b + rng.normal(0, 1.0))
    rep = build_f1_report(pd.DataFrame(rows),
                          replicate_scope="seed_only", n_boot=300)
    cs = rep["verdict_block"]["correction_status"]
    assert cs == {"real": "uncorrected", "sim": "corrected"}
    assert rep["gate"]["gating_mode"] in (
        "one_side_corrected", "neither_corrected_descriptive_only")
    assert rep["spreads"]["corrected"]["sd_real"] is None
    assert rep["spreads"]["corrected"]["sd_sim"] is not None


def test_no_replicates_anywhere_refuses_to_one_draw_mode():
    df = make_df(n=30, R=1)
    with pytest.raises(Refusal) as ei:
        f1_corrected_spread(df, replicate_scope="seed_only", n_boot=50)
    assert ei.value.code == "A5"


def test_crossed_seed_screen_detects_shared_seed_effects():
    rng = np.random.default_rng(3)
    n, R = 150, 6
    a = rng.normal(0, 1.0, n)
    c = rng.normal(0, 0.9, R)  # strong shared seed effects
    rows = {"unit_id": [], "source": [], "replicate": [], "value": []}
    for source, tau in (("real", 1.0), ("sim", 0.85)):
        aa = rng.normal(0, tau, n)
        for i in range(n):
            for k in range(R):
                rows["unit_id"].append(i)
                rows["source"].append(source)
                rows["replicate"].append(k)
                rows["value"].append(
                    (aa[i] if source == "sim" else a[i])
                    + c[k] + rng.normal(0, 0.5))
    out = f1_corrected_spread(pd.DataFrame(rows),
                              replicate_scope="seed_only", n_boot=200)
    assert out["status"] == "ok"
    assert out["crossed_seed_screen"]["sim"]["material"] is True
    assert out["crossed_seed_material"] is True
    # v0.1 cut: material crossed seeds -> the gate abstains (A4),
    # with the computed abstention material present.
    rep = build_f1_report(pd.DataFrame(rows),
                          replicate_scope="seed_only", n_boot=200)
    assert rep["gate"]["verdict"] == "abstain"
    assert rep["gate"]["gating_mode"] == "crossed_seeds_unresolved_A4"
    assert rep["gate"]["projected_widths"] is not None
    assert rep["verdict_block"]["verdict"] == "abstain"


def test_likert_regime_is_cut():
    rng = np.random.default_rng(13)
    rows = {"unit_id": [], "source": [], "replicate": [], "value": []}
    for source, tau in (("real", 1.0), ("sim", 0.8)):
        for i in range(150):
            a = rng.normal(0, tau)
            for k in range(4):
                v = int(np.clip(round(3 + a + rng.normal(0, 0.8)),
                                1, 5))
                rows["unit_id"].append(i)
                rows["source"].append(source)
                rows["replicate"].append(k)
                rows["value"].append(float(v))
    out = f1_corrected_spread(pd.DataFrame(rows),
                              replicate_scope="seed_only", n_boot=100)
    assert out["status"] == "refused"
    assert out["refusal"]["regime_cut"] == "likert_or_ceiling_piled"
    assert out["refusal"]["code"] == "A7"


def test_boundary_rule_depends_on_precision_not_just_the_floor():
    # n = 1000, R = 3, high noise: both sides' tau2 sit below the
    # seed-noise floor (noise = 2^2/3 = 1.33 > tau2 = 1.0 / 0.72),
    # so the old blanket rule refused every such dataset. The
    # estimate is precise at this n (bootstrap truncation ~ 0), so
    # the precision-based rule ships the interval.
    df = make_df(n=1000, R=3, tau_r=1.0, tau_s=0.85, sig_r=2.0,
                 sig_s=2.0, seed=21)
    out = f1_corrected_spread(df, replicate_scope="seed_only",
                              n_boot=200)
    assert out["status"] == "ok"
    assert out["components"]["sim"]["tau2"] \
        < out["components"]["sim"]["mean_seed_noise"]


def test_boundary_rule_still_refuses_unresolved_boundary():
    # tau2 far below the floor at moderate n: the bootstrap
    # truncation fraction is large, the boundary is unresolved,
    # and F1 refuses (A1, regime tau2_near_zero) with components.
    df = make_df(n=200, R=5, tau_r=1.0, tau_s=float(np.sqrt(0.03)),
                 sig_r=1.0, sig_s=1.0, seed=21)
    out = f1_corrected_spread(df, replicate_scope="seed_only",
                              n_boot=200)
    assert out["status"] == "refused"
    assert out["refusal"]["code"] == "A1"
    assert out["refusal"]["regime_cut"] == "tau2_near_zero"
    assert "ratio" not in out


def test_r2_high_seed_share_regime_is_cut():
    # R=2 and seed noise dominates the unit-mean variance (share ~0.9).
    df = make_df(n=200, R=2, tau_r=0.35, tau_s=0.3, sig_r=2.0,
                 sig_s=2.0, seed=21)
    out = f1_corrected_spread(df, replicate_scope="seed_only",
                              n_boot=100)
    assert out["status"] == "refused"
    assert out["refusal"]["regime_cut"] == "r2_at_high_seed_share"


def test_f1_report_json_rendering_identity():
    import json

    from spreadgate import to_json
    rep = build_f1_report(make_df(n=120, R=4), replicate_scope="seed_only",
                          n_boot=300)
    parsed = json.loads(to_json(rep))
    md = render_markdown(rep)
    vb = parsed["verdict_block"]
    assert f"spread ratio (sim/real): {vb['ratio']}" in md
    assert (f"90% CI: [{vb['ci90_ratio'][0]}, {vb['ci90_ratio'][1]}]"
            in md)
    assert vb["replicate_scope"] == "seed_only"
    verdict_section = md.split("## Spreads")[0]
    for token in ("correction status", "replicate scope",
                  "gate level", "gating mode"):
        assert token in verdict_section
    assert "What this does not check" in md


def test_reference_summary_mode():
    df = make_df(n=150, R=5)
    sim_only = df[df["source"] == "sim"].copy()
    out = f1_corrected_spread(sim_only, replicate_scope="seed_only",
                              n_boot=300, reference_sd=1.05,
                              reference_n=5000)
    assert out["status"] == "ok"
    assert out["components"]["real"]["corrected"] is False
    assert out["components"]["real"]["reference_summary"]["sd"] == 1.05
    assert out["ratio"] > 0
    # The reference-summary percentile interval first measured
    # 87.7% at nominal 90% (M = 1000), outside its band, and was
    # labelled not coverage-validated; the fresh-seed M = 4000
    # label run measured 89.3%, inside the [88%, 92%] band, so
    # the label flipped to validated in the tested regime shape.
    assert out["interval_coverage_validated"] is True
    assert "89.3%" in out["interval_coverage_note"]
    rep = build_f1_report(sim_only, replicate_scope="seed_only",
                          n_boot=300, reference_sd=1.05,
                          reference_n=5000)
    assert rep["f1"]["interval_coverage_validated"] is True
    assert "interval coverage: validated" in render_markdown(rep)


def test_paired_percentile_path_is_coverage_validated():
    # Same unit_ids on both sides with replicates, declared paired:
    # the paired percentile interval measured 89.7% at nominal 90%
    # in the recovery suite (M = 1000), inside its band.
    out = f1_corrected_spread(make_df(n=120, R=4),
                              replicate_scope="seed_only",
                              n_boot=300, paired=True)
    assert out["status"] == "ok"
    assert out["paired_bootstrap"] is True
    assert out["interval_coverage_validated"] is True


def test_single_replicate_imputation_probe_small():
    """Probe design at small scale: 300 units per side, half R=1
    half R=5, true tau2=1.00, 50 runs.

    tolerance: mean tau2-hat must lie in [0.85, 1.15]

    (The band above was fixed in writing BEFORE this test was run.
    The old imputation -- median(within_var / R) over estimable
    cells applied to R=1 cells -- understates a single-draw cell's
    noise by roughly the typical R and biases tau2-hat up to
    ~1.4 on this design, outside the band.)
    """
    estimates = []
    for run in range(50):
        rng = np.random.default_rng(91000 + run)
        rows = {"unit_id": [], "source": [], "replicate": [],
                "value": []}
        for source in ("real", "sim"):
            for i in range(300):
                a = rng.normal(0, 1.0)  # tau2 = 1.00
                r = 1 if i < 150 else 5
                for k in range(r):
                    rows["unit_id"].append(i)
                    rows["source"].append(source)
                    rows["replicate"].append(k)
                    rows["value"].append(a + rng.normal(0, 1.0))
        out = f1_corrected_spread(pd.DataFrame(rows),
                                  replicate_scope="seed_only",
                                  n_boot=50)
        assert out["status"] == "ok"
        for side in ("real", "sim"):
            comp = out["components"][side]
            assert comp["n_imputed_cells"] == 150
            assert abs(comp["imputed_cell_share"] - 0.5) < 1e-9
            estimates.append(comp["tau2"])
    mean_hat = float(np.mean(estimates))
    assert 0.85 <= mean_hat <= 1.15, mean_hat


def test_single_replicate_imputation_unbiased_at_higher_noise():
    """Imputation bias check at a higher per-draw noise: per-draw
    variance 1.44 (sigma = 1.2), 400 units per side, half R=1, half
    R=5, true tau2 = 1.00, 40 runs. tau2-hat is read from the
    components, which are reported whether or not the ratio is
    produced, so a boundary refusal does not hide the estimator.

    tolerance: mean tau2-hat must lie in [0.94, 1.06]

    (Band fixed BEFORE this test was run. With the 0.1.1 MEDIAN
    per-draw variance -- median of chi2_4/4 is about 0.84, so the
    imputed noise is too small -- the mean is about 1.11 on this
    design; the bias is about 0.16 x sigma^2 x imputed share, so
    the sigma = 1 probe above shows less of it.)
    """
    estimates = []
    for run in range(40):
        rng = np.random.default_rng(92000 + run)
        rows = {"unit_id": [], "source": [], "replicate": [],
                "value": []}
        for source in ("real", "sim"):
            for i in range(400):
                a = rng.normal(0, 1.0)  # tau2 = 1.00
                r = 1 if i < 200 else 5
                for k in range(r):
                    rows["unit_id"].append(i)
                    rows["source"].append(source)
                    rows["replicate"].append(k)
                    rows["value"].append(a + rng.normal(0, 1.2))
        out = f1_corrected_spread(pd.DataFrame(rows),
                                  replicate_scope="seed_only",
                                  n_boot=50)
        for side in ("real", "sim"):
            estimates.append(out["components"][side]["tau2"])
    mean_hat = float(np.mean(estimates))
    assert 0.94 <= mean_hat <= 1.06, mean_hat


def test_imputed_cells_in_rendered_verdict_block():
    # Half the units have R=1: the rendered verdict block must
    # print the imputed-cell count and share, not only the JSON.
    rng = np.random.default_rng(4)
    rows = {"unit_id": [], "source": [], "replicate": [], "value": []}
    for source in ("real", "sim"):
        for i in range(120):
            a = rng.normal(0, 1.0)
            r = 1 if i < 60 else 4
            for k in range(r):
                rows["unit_id"].append(i)
                rows["source"].append(source)
                rows["replicate"].append(k)
                rows["value"].append(a + rng.normal(0, 1.0))
    rep = build_f1_report(pd.DataFrame(rows),
                          replicate_scope="seed_only", n_boot=100)
    md = render_markdown(rep)
    verdict_section = md.split("## Spreads")[0]
    assert "imputed cells" in verdict_section
    assert "60" in verdict_section


def test_60_units_gate_abstains_A10_new_floor():
    # Item 3: FEW_UNITS_FLOOR raised 50 -> 100. A 60-unit replicated
    # table (which would have gated under the old floor) now
    # abstains with A10.
    rep = build_f1_report(make_df(n=60, R=5), replicate_scope="seed_only",
                          n_boot=200)
    assert rep["gate"]["verdict"] == "abstain"
    assert rep["gate"]["gating_mode"] == \
        "few_units_below_recovery_floor_A10"


def test_seed_plus_dimension_refuses_A8_not_validated():
    # Item 4(a): seed+prompt WITH a config column refuses A8 with
    # the not-validated message and the seed_only / separate-runs
    # advice.
    df = make_df(n=120, R=4)
    df["config"] = np.where(df["replicate"] < 2, "promptA", "promptB")
    with pytest.raises(Refusal) as ei:
        f1_corrected_spread(df, replicate_scope="seed+prompt",
                            n_boot=50)
    assert ei.value.code == "A8"
    assert "not validated in this version" in ei.value.reason
    assert "seed_only" in ei.value.reason
    assert "run each configuration separately" in ei.value.reason


def test_one_draw_per_prompt_refuses_A8_not_A5():
    # Item 4(b): each draw is its own prompt (one draw per cell,
    # so no cell has replicates). The scope refusal must fire
    # BEFORE the replicate check: same A8 message, not A5.
    rng = np.random.default_rng(8)
    rows = {"unit_id": [], "source": [], "replicate": [], "value": [],
            "config": []}
    for source in ("real", "sim"):
        for i in range(120):
            a = rng.normal(0, 1.0)
            for k in range(4):
                rows["unit_id"].append(i)
                rows["source"].append(source)
                rows["replicate"].append(k)
                rows["value"].append(a + rng.normal(0, 1.0))
                rows["config"].append(f"prompt{k}_{i}")
    # Each (unit, config) cell has exactly one draw.
    with pytest.raises(Refusal) as ei:
        f1_corrected_spread(pd.DataFrame(rows),
                            replicate_scope="seed+prompt", n_boot=50)
    assert ei.value.code == "A8"
    assert "not validated in this version" in ei.value.reason
