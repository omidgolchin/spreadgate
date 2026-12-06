import json
import re

import numpy as np
import pandas as pd
import pytest

from spreadgate import (Refusal, build_report, render_markdown, to_json,
                        validate_replicate_scope)


def test_no_default_replicate_scope():
    # Missing the declaration entirely is a TypeError by construction:
    # validate_replicate_scope has no default for its first argument.
    with pytest.raises(TypeError):
        validate_replicate_scope(has_config=True, has_replicates=True)


def test_A8_non_seed_scope_requires_config():
    with pytest.raises(Refusal) as ei:
        validate_replicate_scope("seed+temperature", has_config=False,
                                 has_replicates=True)
    assert ei.value.code == "A8"
    out = validate_replicate_scope("seed+temperature", has_config=True,
                                   has_replicates=True)
    assert out["config_required"] is True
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
    assert "withheld pending redesign and re-validation" \
        in report["f3_validation_caveat"]
    assert "point estimates only" in report["f3_validation_caveat"]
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
