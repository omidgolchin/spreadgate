"""Manufacturing layer: contract, panel, integration, plots.

Capability known values are hand-computed from the NIST
formulas Cp=(USL-LSL)/(6 sigma), Cpk=min(USL-mean, mean-LSL)/
(3 sigma) (NIST/SEMATECH e-Handbook 6.1.6); no GPL qcc code or
data is used.
"""
import json

import numpy as np
import pandas as pd
import pytest

from spreadgate.integration import (
    SCHEMA_VERSION,
    attach_provenance,
    deterministic_json,
    input_hash,
    plot_data,
    provenance,
    validate_document,
    verdict_schema,
)
from spreadgate.manufacturing import (
    apply_sentinels,
    complete_picture_panel,
    render_panel_markdown,
    validate_manufacturing_contract,
)


def messy_frame():
    rng = np.random.default_rng(7)
    rows = []
    for source, mean, sd, machines in (
            ("real", 10.0, 1.0, ["A"] * 60 + ["B"] * 40),
            ("sim", 10.1, 0.8, ["A"] * 50 + ["B"] * 50)):
        for i, machine in enumerate(machines):
            rows.append({"unit_id": f"{source}-{i}",
                         "source": source,
                         "value": rng.normal(mean, sd),
                         "machine": machine,
                         "quality": "good"})
    df = pd.DataFrame(rows)
    df.loc[0, "value"] = -999.0          # sentinel
    df.loc[1, "value"] = np.nan          # missing
    df.loc[2, "quality"] = "bad"
    return df


def test_contract_counts_mess_and_case_mix():
    doc = validate_manufacturing_contract(
        messy_frame(), unit_kind="part",
        replicate_meaning="measurement_repeat",
        group_columns=["machine"], sentinels=[-999],
        quality_column="quality", bad_quality_values=["bad"],
        unit="mm", canonical_unit="m",
        alignment="batch population, no timestamp alignment",
        compression="raw historian export")
    assert doc["counts"]["real"]["sentinel_value"] == 1
    assert doc["counts"]["real"]["missing_value"] == 1
    assert doc["counts"]["real"]["bad_quality"] == 1
    assert doc["dropped_rows"] == 0
    mix = doc["case_mix"]["machine"]
    assert mix["shares_real"]["A"] == pytest.approx(0.6)
    assert mix["max_abs_share_diff"] == pytest.approx(0.1)
    conv = doc["contract"]["unit_conversion"]
    assert conv["factor"] == pytest.approx(0.001)
    assert conv["applied"] is False
    assert "part-to-part" in \
        doc["contract"]["replicate_noise_role"]
    json.dumps(doc)  # JSON-ready


def test_contract_field_local_errors():
    df = messy_frame()
    with pytest.raises(ValueError, match="unit_kind"):
        validate_manufacturing_contract(df, unit_kind="widget")
    with pytest.raises(ValueError, match="replicate_meaning"):
        validate_manufacturing_contract(
            df, unit_kind="part", replicate_meaning="seed")
    with pytest.raises(ValueError, match="group_columns"):
        validate_manufacturing_contract(
            df, unit_kind="part", group_columns=["shift"])
    with pytest.raises(ValueError, match="unit"):
        validate_manufacturing_contract(
            df, unit_kind="part", unit="mm",
            canonical_unit="kg")
    df["unit_col"] = "cm"
    with pytest.raises(ValueError, match="unit_column"):
        validate_manufacturing_contract(
            df, unit_kind="part", unit="mm",
            canonical_unit="m", unit_column="unit_col")


def test_apply_sentinels_is_explicit_and_counted():
    df, counts = apply_sentinels(messy_frame(), sentinels=[-999])
    assert counts["total_replaced"] == 1
    assert df["value"].isna().sum() == 2


def test_panel_known_capability_values():
    # mean 10, sd exactly 1 by construction pairs; spec 7..13
    real = np.array([9.0, 11.0] * 50)   # mean 10, sd ~1.005
    sim = np.array([9.5, 10.5] * 50)    # mean 10, sd ~0.503
    panel = complete_picture_panel(
        real, sim, spec_limits=(7.0, 13.0),
        within_sd_real=1.0, within_sd_sim=0.5)
    cap_r = panel["capability"]["real"]
    # Cp with within sigma 1: (13-7)/(6*1) = 1; Cpk = 1
    assert cap_r["cp_cpk_within"]["cp"] == pytest.approx(1.0)
    assert cap_r["cp_cpk_within"]["cpk"] == pytest.approx(1.0)
    cap_s = panel["capability"]["sim"]
    assert cap_s["cp_cpk_within"]["cp"] == pytest.approx(2.0)
    assert panel["spec"]["out_of_spec_real"]["fraction"] == 0.0
    assert panel["mean"]["difference_sim_minus_real"] == \
        pytest.approx(0.0)
    # no within sigma declared -> Cp/Cpk unavailable, not faked
    panel2 = complete_picture_panel(real, sim,
                                    spec_limits=(7.0, 13.0))
    assert panel2["capability"]["real"]["cp_cpk_within"][
        "available"] is False
    assert panel2["capability"]["real"]["pp_ppk_overall"][
        "available"] is True
    assert "super-verdict" in panel["role"]
    assert "out of spec" in render_panel_markdown(panel)


def test_panel_out_of_spec_and_mean_band():
    rng = np.random.default_rng(3)
    real = rng.normal(10, 1, 2000)
    sim = rng.normal(10, 0.8, 2000)
    panel = complete_picture_panel(
        real, sim, spec_limits=(7.0, 13.0),
        mean_band=(-0.2, 0.2))
    # narrower sim understates out-of-spec fraction
    assert panel["spec"]["fraction_diff_sim_minus_real"] < 0
    tost = panel["mean"]["tost"]
    # statsmodels optional: graceful absence without it;
    # with it (CI stats-extra job) the real TOST must run
    # and, means equal by construction, declare equivalence
    # inside the declared +/-0.2 band.
    assert tost["available"] in (True, False)
    try:
        import statsmodels  # noqa: F401
    except ImportError:
        pass
    else:
        # Present statsmodels must mean a real TOST ran;
        # a broken ttost_ind import must not hide behind
        # the graceful-absence branch.
        assert tost["available"] is True, tost
    if not tost["available"]:
        assert "statsmodels" in tost["reason"]
    else:
        assert 0.0 <= tost["pvalue"] <= 1.0
        assert tost["equivalent_at_0.05"] is True
        assert tost["band"] == [-0.2, 0.2]
    with pytest.raises(ValueError, match="spec_limits"):
        complete_picture_panel(real, sim, spec_limits=(13, 7))


def test_determinism_and_provenance():
    df = messy_frame()
    doc1 = attach_provenance(
        {"verdict_block": {"verdict": "abstain"}}, df,
        seed=42, config={"unit_kind": "part"})
    doc2 = attach_provenance(
        {"verdict_block": {"verdict": "abstain"}}, df.copy(),
        seed=42, config={"unit_kind": "part"})
    assert deterministic_json(doc1) == deterministic_json(doc2)
    assert validate_document(doc1) == []
    assert doc1["schema_version"] == SCHEMA_VERSION
    assert len(input_hash(df)) == 64
    changed = df.copy()
    changed.loc[5, "value"] += 1.0
    assert input_hash(changed) != input_hash(df)
    schema = verdict_schema()
    assert schema["properties"]["schema_version"]["const"] == \
        SCHEMA_VERSION
    bad = dict(doc1)
    bad["verdict_block"] = {"verdict": "maybe"}
    assert validate_document(bad)
    prov = provenance(df, seed=None)
    assert prov["seed"] is None


def test_plot_data_and_plots():
    rng = np.random.default_rng(1)
    real, sim = rng.normal(10, 1, 300), rng.normal(10, 0.8, 300)
    data = plot_data(
        real, sim, spec_limits=(7.0, 13.0),
        subgroup_summary=[
            {"subgroup": "A", "verdict": "accept",
             "ratio": 0.95, "ci90_ratio": [0.85, 1.06]},
            {"subgroup": "B", "verdict": "abstain",
             "ratio": None, "ci90_ratio": None}])
    json.dumps(data)
    assert len(data["qq"]["real_quantiles"]) == 200
    assert data["capability_histogram"]["spec_limits"] == \
        [7.0, 13.0]
    matplotlib = pytest.importorskip("matplotlib")
    from spreadgate.manufacturing_plots import (
        plot_capability,
        plot_ecdf,
        plot_qq,
        plot_subgroup_forest,
    )
    for fn in (plot_qq, plot_ecdf, plot_capability,
               plot_subgroup_forest):
        ax = fn(data)
        assert ax.get_title()
        matplotlib.pyplot.close("all")


def test_cli_fail_on_opt_in_exit_codes(capsys):
    from pathlib import Path

    from spreadgate.cli import main
    data = Path(__file__).resolve().parents[1] / "examples" \
        / "data" / "replicates.csv"
    # bundled example abstains: default contract exit 0
    assert main(["check", str(data), "--scope",
                 "seed_only"]) == 0
    capsys.readouterr()
    assert main(["check", str(data), "--scope", "seed_only",
                 "--fail-on", "abstain"]) == 4
    capsys.readouterr()
    assert main(["check", str(data), "--scope", "seed_only",
                 "--fail-on", "refine"]) == 0
    capsys.readouterr()


def test_checker_regressions(capsys):
    df = messy_frame()
    df["unit_col"] = ["mm", "cm"] * (len(df) // 2)
    with pytest.raises(ValueError, match="unit_column"):
        validate_manufacturing_contract(
            df, unit_kind="part", unit_column="unit_col")
    with pytest.raises(ValueError, match="source_column"):
        validate_manufacturing_contract(
            df[df.source == "real"], unit_kind="part")
    panel = complete_picture_panel(
        [1.0, 2.0, np.nan, np.inf, 3.0], [1.0, 2.0, 3.0],
        spec_limits=(None, 13.0))
    assert panel["dropped_non_finite"]["real"] == 2
    assert "nan" not in render_panel_markdown(panel)
    out, counts = apply_sentinels(
        pd.DataFrame({"value": ["abc", -999, 5]}),
        sentinels=[-999])
    assert counts["non_numeric_coerced_to_missing"] == 1
    assert counts["total_replaced"] == 1
    with pytest.raises(ValueError, match="value_column"):
        apply_sentinels(df, sentinels=[-999],
                        value_column="nope")
    # CLI JSON carries schema + provenance and validates
    from pathlib import Path

    from spreadgate.cli import main
    data = Path(__file__).resolve().parents[1] / "examples" \
        / "data" / "replicates.csv"
    assert main(["check", str(data), "--scope", "seed_only",
                 "--json"]) == 0
    doc = json.loads(capsys.readouterr().out)
    assert validate_document(doc) == []
    assert doc["provenance"]["seed"] == 20261205
