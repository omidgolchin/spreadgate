import json

import numpy as np
import pandas as pd
import pytest

from spreadgate import (
    Refusal,
    build_report,
    render_markdown,
    to_json,
    validate_replicate_scope,
)


def test_no_default_replicate_scope():
    # Missing the declaration entirely is a TypeError by construction:
    # validate_replicate_scope has no default for its first argument.
    with pytest.raises(TypeError):
        validate_replicate_scope(has_config=True, has_replicates=True)


def test_A8_non_seed_scope_requires_config():
    # CHANGED in v0.1.1 (Item 4): previously a non-seed scope with a
    # config column validated successfully (config_required=True).
    # Now EVERY non-seed_only scope refuses A8 with the
    # not-validated message, with or without a config column.
    with pytest.raises(Refusal) as ei:
        validate_replicate_scope("seed+temperature", has_config=False,
                                 has_replicates=True)
    assert ei.value.code == "A8"
    assert "not validated in this version" in ei.value.reason
    with pytest.raises(Refusal) as ei2:
        validate_replicate_scope("seed+temperature", has_config=True,
                                 has_replicates=True)
    assert ei2.value.code == "A8"
    assert "not validated in this version" in ei2.value.reason
    out2 = validate_replicate_scope("seed_only", has_config=False,
                                    has_replicates=True)
    assert out2["config_required"] is False


def _demo_df(n=300, seed=2):
    r = np.random.default_rng(seed)
    y = r.normal(0, 1, n)
    f = 0.7 * y + r.normal(0, 0.4, n)
    return pd.DataFrame({
        "unit_id": list(range(n)) * 2,
        "source": ["real"] * n + ["sim"] * n,
        "value": list(y) + list(f)})


def test_report_json_rendering_identity():
    report = build_report(_demo_df(), run_curve=False, n_boot=300)
    js = to_json(report)
    parsed = json.loads(js)
    md = render_markdown(report)
    vb = parsed["verdict_block"]
    # Every verdict-block number in the rendering matches the JSON.
    assert f"spread ratio (sim/real): {vb['ratio']}" in md
    assert (f"90% CI: [{vb['ci90_ratio'][0]}, {vb['ci90_ratio'][1]}]"
            in md)
    assert vb["verdict"] in md
    assert vb["replicate_scope"] == "none / one draw"
    assert "conditional on the declared unit and replicate definitions" in md
    assert "What this does not check" in md
    # Inseparable: all fields appear inside the verdict section.
    verdict_section = md.split("## Spreads")[0]
    for token in (str(vb["bounds"][0]), "correction status",
                  "replicate scope", "gating mode"):
        assert token in verdict_section


def test_per_item_and_composite_levels_both_reported():
    # Sim preserves each unit's trait but shrinks the item-specific
    # deviations: per-item ratios are ~0.72 while the unit-level
    # composite (mean over 20 items, where the deviations cancel)
    # ratio is ~0.98. The two levels disagree materially, and both
    # must be reported, with the gate level stated in the verdict
    # block.
    rng = np.random.default_rng(3)
    n, n_items = 300, 20
    u = rng.normal(0, 1, n)
    e = rng.normal(0, 1, (n, n_items))
    y = u[:, None] + e
    f = u[:, None] + 0.2 * e
    rows = {"unit_id": [], "source": [], "item": [], "value": []}
    for source, arr in (("real", y), ("sim", f)):
        for j in range(n_items):
            rows["unit_id"] += list(range(n))
            rows["source"] += [source] * n
            rows["item"] += [f"item{j}"] * n
            rows["value"] += list(arr[:, j])
    report = build_report(pd.DataFrame(rows), run_curve=False,
                          n_boot=300)
    pi = report["per_item_spread"]
    assert pi["n_items"] == n_items
    assert pi["median_ratio"] < 0.85
    assert report["gate"]["ratio"] > 0.90
    assert report["gate"]["ratio"] - pi["median_ratio"] > 0.1
    vb = report["verdict_block"]
    assert "unit-level" in vb["gate_level"]
    assert "mean across its rows/items" in vb["gate_level"]
    md = render_markdown(report)
    verdict_section = md.split("## Spreads")[0]
    assert f"gate level: {vb['gate_level']}" in verdict_section
    assert "## Per-item spread" in md
    assert str(pi["median_ratio"]) in md
    assert str(pi["q25_ratio"]) in md
    assert str(pi["q75_ratio"]) in md


def test_no_per_item_section_without_item_column():
    report = build_report(_demo_df(), run_curve=False, n_boot=300)
    assert "per_item_spread" not in report
    assert "unit-level" in report["verdict_block"]["gate_level"]


def test_f3_caveat_travels_with_the_curve():
    report = build_report(_demo_df(n=120), run_curve=True, n_boot=100)
    assert "intervals are withheld" in report["f3_validation_caveat"]
    assert "87.8%" in report["f3_validation_caveat"]
    assert "point estimates" in report["f3_validation_caveat"]
    md = render_markdown(report)
    assert report["f3_validation_caveat"] in md
    # No F3 interval numbers are quotable: every curve point in the
    # JSON and the rendering is point-estimate only.
    for p in report["f3_recalibration_curve"]["points"]:
        assert p["rectified_variance_ci90_pointwise"] is None
    assert "CI [" not in md.split("## Recalibration curve")[1] \
        .split("## Affine")[0]


def test_one_draw_mode_is_flagged_uncorrected():
    report = build_report(_demo_df(), run_curve=False, n_boot=300)
    cs = report["verdict_block"]["correction_status"]
    assert cs == {"real": "uncorrected", "sim": "uncorrected"}
    assert report["gate"]["verdict"] == "descriptive_only"
    assert report["spreads"]["corrected"] is None


def _probe_df(n=300, seed=2, sd_sim=0.95):
    r = np.random.default_rng(seed)
    y = r.normal(0, 1, n)
    f = r.normal(0, sd_sim, n)
    return pd.DataFrame({"unit_id": list(range(n)) * 2,
                         "source": ["real"] * n + ["sim"] * n,
                         "value": list(y) + list(f)})


def test_caller_asserted_correction_cannot_reach_accept():
    # The probe: one-draw data, both correction flags set by the
    # caller, ratio near 1 with a CI inside the bounds. The old
    # code returned "accept" on the caller's word alone.
    report = build_report(_probe_df(), run_curve=False,
                          n_boot=400, real_corrected=True,
                          sim_corrected=True)
    assert report["verdict_block"]["verdict"] != "accept"
    assert report["gate"]["verdict"] == "abstain"
    assert report["gate"]["accept_withheld"] == \
        "caller_asserted_correction"


def test_caller_asserted_correction_is_labelled():
    report = build_report(_probe_df(), run_curve=False,
                          n_boot=300, real_corrected=True,
                          sim_corrected=True)
    vb = report["verdict_block"]
    assert vb["correction_status"] == {"real": "corrected",
                                       "sim": "corrected"}
    assert "caller-asserted" in vb["correction_basis"]
    assert "caller-asserted" in report["gate"]["correction_basis"]
    md = render_markdown(report)
    assert "correction basis: caller-asserted" in \
        md.split("## Spreads")[0]


def test_caller_asserted_correction_small_n_abstains_A10():
    # Same guards as build_f1_report: below 100 units the gate does
    # not decide, asserted correction or not.
    report = build_report(_demo_df(n=40, seed=2), run_curve=False,
                          n_boot=300, real_corrected=True,
                          sim_corrected=True)
    assert report["gate"]["verdict"] == "abstain"
    assert report["gate"]["gating_mode"] == \
        "few_units_below_recovery_floor_A10"


def test_caller_asserted_correction_heavy_tail_abstains_A9():
    rng = np.random.default_rng(3)
    n = 200
    y = rng.normal(0, 1, n)
    y[:12] *= 7.0  # excess kurtosis far above the A9 screen
    f = 0.9 * rng.normal(0, 1, n)
    df = pd.DataFrame({"unit_id": list(range(n)) * 2,
                       "source": ["real"] * n + ["sim"] * n,
                       "value": list(y) + list(f)})
    report = build_report(df, run_curve=False, n_boot=300,
                          real_corrected=True, sim_corrected=True)
    assert report["gate"]["verdict"] == "abstain"
    assert report["gate"]["gating_mode"] == "heavy_tailed_kurtosis_A9"


def test_unpaired_data_skips_curve_with_note():
    # Disjoint unit_ids: the old code refused the whole report
    # (A6) unless the caller knew to pass run_curve=False. Now the
    # curve is skipped with a note and the gate still reports.
    n = 120
    rng = np.random.default_rng(4)
    df = pd.DataFrame({
        "unit_id": list(range(n)) + list(range(1000, 1000 + n)),
        "source": ["real"] * n + ["sim"] * n,
        "value": list(rng.normal(0, 1, n)) + list(rng.normal(0, 0.9, n))})
    report = build_report(df, n_boot=300)  # run_curve defaults True
    assert report["f3_recalibration_curve"] is None
    assert "skipped" in report["f3_status"]
    assert report["verdict_block"]["verdict"] == "descriptive_only"
    md = render_markdown(report)
    assert "skipped" in md


def test_single_entry_point_report_dispatches_by_mode():
    from spreadgate import report
    rep = report(_demo_df(n=120), mode="one_draw", run_curve=False,
                 n_boot=200)
    assert rep["stage"] == "one_draw"
    assert rep["verdict_block"]["verdict"] == "descriptive_only"
    with pytest.raises(Refusal) as ei:
        report(_demo_df(n=120), mode="bogus")
    assert ei.value.code == "A5"
