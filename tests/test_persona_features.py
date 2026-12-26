import json

import numpy as np
import pandas as pd
import pytest

import spreadgate as sg


def _battery_frame(seed=3):
    rng = np.random.default_rng(seed)
    rows = []
    # item a: sim matches; item b: sim compressed (refine);
    # subgroup small: too few units (abstain). Item c exists
    # only in subgroup A, so c x B is a missing combination.
    specs = {("a", "A"): (200, 1.0), ("a", "B"): (200, 1.0),
             ("b", "A"): (200, 0.5), ("b", "B"): (200, 0.5),
             ("a", "small"): (30, 1.0),
             ("b", "small"): (30, 0.5),
             ("c", "A"): (200, 1.0)}
    for (item, group), (n, sim_sd) in specs.items():
        for u in range(n):
            real_effect = rng.normal(0, 1.0)
            sim_effect = rng.normal(0, sim_sd)
            for r in range(5):
                rows.append((f"{group}{u}", "real", r, item,
                             real_effect + rng.normal(0, 0.5),
                             group))
                rows.append((f"{group}{u}", "sim", r, item,
                             sim_effect + rng.normal(0, 0.5),
                             group))
    return pd.DataFrame(
        rows, columns=["unit_id", "source", "replicate",
                       "item", "value", "segment"])


def test_battery_every_cell_shown_counts_no_family_verdict():
    rep = sg.battery_report(_battery_frame(), by="segment",
                            replicate_scope="seed_only",
                            n_boot=200)
    assert rep["n_items"] == 3
    assert rep["n_subgroups"] == 3
    assert rep["n_cells"] == 9
    assert sum(rep["counts"].values()) == 9
    cells = {(c["item"], c["subgroup"]): c
             for c in rep["cells"]}
    assert cells[("b", "A")]["verdict"] == "refine"
    assert cells[("b", "B")]["verdict"] == "refine"
    assert cells[("a", "small")]["verdict"] == "abstain"
    assert "100" in cells[("a", "small")]["reason"]
    missing = cells[("c", "B")]
    assert missing["verdict"] == "refused"
    assert "no rows" in missing["reason"]
    assert rep["counts_by_item"]["b"]["refine"] == 2
    assert rep["counts_by_subgroup"]["small"]["abstain"] == 2
    assert "no family verdict" in rep["multiplicity_note"]
    assert "familywise" in rep["multiplicity_note"]
    assert "verdict_block" not in rep
    text = sg.render_markdown(rep)
    assert "9 cells, all shown" in text
    assert "c | B | refused" in text
    doc = json.loads(sg.to_json(rep))
    assert doc["n_cells"] == 9


def test_battery_missing_item_column_refuses():
    df = _battery_frame().drop(columns=["item"])
    with pytest.raises(sg.Refusal) as exc:
        sg.battery_report(df, by="segment",
                          replicate_scope="seed_only")
    assert "item" in exc.value.reason


def test_battery_missing_labels_refuse():
    df = _battery_frame()
    df.loc[0, "item"] = None
    with pytest.raises(sg.Refusal):
        sg.battery_report(df, by="segment",
                          replicate_scope="seed_only")


def _allocation_frame():
    # Balanced known-value design: 6 machines, group means
    # -2.5..2.5 step 1 (variance of means 3.5), within values
    # mean +/- 1 (within variance 2 per group, MSW = 2.222...
    # with 4 per group: SS_within per group = 4, df 18,
    # MSW = 24/18 = 1.3333). MSB: SS_between = 4*17.5=70,
    # df 5, MSB=14. n0=4. Component=(14-1.3333)/4=3.16667.
    rows = []
    for m in range(6):
        mean = m - 2.5
        for v in (mean - 1, mean - 1, mean + 1, mean + 1):
            rows.append(("real", f"M{m}", "day", v))
            rows.append(("sim", f"M{m}", "day", v))
    # shift has 3 levels -> abstains at default min_levels=5.
    df = pd.DataFrame(rows, columns=["source", "machine",
                                     "shift", "value"])
    df["shift"] = [f"S{i % 3}" for i in range(len(df))]
    return df


def test_variance_allocation_known_values_and_abstain():
    rep = sg.variance_allocation(
        _allocation_frame(), factors=["machine", "shift"])
    for side in ("real", "sim"):
        machine = rep["sides"][side]["factors"]["machine"]
        assert machine["status"] == "reported"
        assert machine["n_levels"] == 6
        assert machine["ms_between"] == pytest.approx(14.0)
        assert machine["ms_within_residual_variance"] == \
            pytest.approx(24 / 18)
        assert machine[
            "between_variance_component_untruncated"] == \
            pytest.approx((14 - 24 / 18) / 4)
        share = machine["between_share_of_factor_total"]
        assert share == pytest.approx(
            ((14 - 24 / 18) / 4)
            / ((14 - 24 / 18) / 4 + 24 / 18))
        shift = rep["sides"][side]["factors"]["shift"]
        assert shift["status"] == "abstain_few_levels"
        assert shift["between_variance_component"] is None
        assert "3 levels" in shift["reason"]
        joint = rep["sides"][side]["joint_model"]
        # statsmodels absent in the test env: graceful, named;
        # if present, convergence/boundary must be surfaced.
        if not joint["available"]:
            assert "statsmodels" in joint["reason"] or \
                "MixedLM" in joint["reason"]
            assert joint["excluded_few_level_factors"] == \
                ["shift"]
        else:
            assert "converged" in joint
            assert "at_boundary" in \
                joint["components"]["machine"]
    text = sg.render_variance_allocation_markdown(rep)
    assert "abstain" in text
    json.loads(json.dumps(rep))


def test_variance_allocation_min_levels_override():
    rep = sg.variance_allocation(
        _allocation_frame(), factors=["shift"], min_levels=3,
        joint_model=False)
    shift = rep["sides"]["real"]["factors"]["shift"]
    assert shift["status"] == "reported"
    assert rep["sides"]["real"]["joint_model"]["available"] \
        is False


def test_variance_allocation_missing_and_bad_input_refuse():
    df = _allocation_frame()
    with pytest.raises(sg.Refusal):
        sg.variance_allocation(df, factors=["nope"])
    df.loc[0, "machine"] = None
    with pytest.raises(sg.Refusal):
        sg.variance_allocation(df, factors=["machine"])
    df2 = _allocation_frame()
    df2["value"] = df2["value"].astype(object)
    df2.loc[0, "value"] = "bad"
    with pytest.raises(sg.Refusal):
        sg.variance_allocation(df2, factors=["machine"])
    with pytest.raises(sg.Refusal):
        sg.variance_allocation(df2, factors=[])


def test_tail_panel_empirical_yield_and_thin_flags():
    rng = np.random.default_rng(0)
    real = rng.normal(10, 1.0, 2000)
    sim = rng.normal(10, 0.7, 2000)
    panel = sg.tail_panel(real, sim, thresholds=[8.0, 12.0],
                          spec_limits=(7.0, 13.0))
    assert "verdict" not in panel
    rows = {r["level"]: r
            for r in panel["quantiles"]["rows"]}
    assert rows[0.5]["real"] == pytest.approx(
        float(np.median(real)))
    assert rows[0.99]["sim"] < rows[0.99]["real"]
    assert rows[0.99]["thin_real"] is False  # 20 expected
    spec = panel["spec_yield"]
    assert spec["real"]["out_of_spec"] == int(
        ((real < 7) | (real > 13)).sum())
    assert spec["sim"]["in_spec_yield_fraction"] > \
        spec["real"]["in_spec_yield_fraction"]
    assert "no fitted-tail" in spec["note"]
    thr = panel["thresholds"][0]
    assert thr["real"]["at_or_below"] == int((real <= 8).sum())
    lo, hi = thr["real"]["fraction_at_or_below_ci95_wilson"]
    assert lo <= thr["real"]["fraction_at_or_below"] <= hi
    text = sg.render_tail_panel_markdown(panel)
    assert "not a gate" in text
    json.loads(json.dumps(panel))


def test_tail_panel_thin_small_sample_and_dropped_counted():
    panel = sg.tail_panel([1.0, 2.0, 3.0, np.nan],
                          [1.0, 2.0, 4.0, np.inf])
    assert panel["dropped_non_finite"] == {"real": 1,
                                           "sim": 1}
    rows = {r["level"]: r
            for r in panel["quantiles"]["rows"]}
    assert rows[0.99]["thin_real"] is True
    assert rows[0.5]["thin_real"] is True


def test_tail_panel_bad_input_refuses():
    with pytest.raises(sg.Refusal):
        sg.tail_panel([1.0], [1.0, 2.0])
    with pytest.raises(sg.Refusal):
        sg.tail_panel([1.0, 2.0], [1.0, 2.0],
                      quantiles=[1.5])
    with pytest.raises(sg.Refusal):
        sg.tail_panel([1.0, 2.0], [1.0, 2.0],
                      spec_limits=(13.0, 7.0))
    with pytest.raises(sg.Refusal):
        sg.tail_panel(["a", "b"], [1.0, 2.0])


def test_battery_one_sided_item_cells_shown_refused():
    df = _battery_frame()
    extra = df[(df["item"] == "a")
               & (df["source"] == "real")].copy()
    extra["item"] = "real_only"
    rep = sg.battery_report(pd.concat([df, extra]),
                            by="segment",
                            replicate_scope="seed_only",
                            n_boot=100)
    cells = [c for c in rep["cells"]
             if c["item"] == "real_only"]
    assert len(cells) == 3
    assert all(c["verdict"] == "refused" for c in cells)
    assert all(c["reason"] for c in cells)
    assert rep["counts_pooled_by_item"]["refused"] == 1


def test_battery_empty_and_asserted_flags_refuse():
    with pytest.raises(sg.Refusal):
        sg.battery_report(_battery_frame().iloc[0:0],
                          by="segment",
                          replicate_scope="seed_only")
    with pytest.raises(sg.Refusal):
        sg.battery_report(_battery_frame(), by="segment",
                          mode="one_draw",
                          real_corrected=True,
                          sim_corrected=True)


def test_variance_nonfinite_missing_source_and_collisions():
    df = _allocation_frame()
    df.loc[0, "value"] = np.inf
    with pytest.raises(sg.Refusal):
        sg.variance_allocation(df, factors=["machine"])
    df = _allocation_frame()
    df.loc[0, "source"] = None
    with pytest.raises(sg.Refusal):
        sg.variance_allocation(df, factors=["machine"])
    df = _allocation_frame()
    df["machine"] = [1, "1"] * (len(df) // 2)
    with pytest.raises(sg.Refusal):
        sg.variance_allocation(df, factors=["machine"],
                               min_levels=2)
    with pytest.raises(sg.Refusal):
        sg.variance_allocation(df.iloc[0:0],
                               factors=["machine"])


def test_variance_no_source_column_single_population():
    df = _allocation_frame().drop(columns=["source"])
    rep = sg.variance_allocation(df, factors=["machine"],
                                 joint_model=False)
    assert list(rep["sides"]) == ["all"]


def test_variance_one_per_level_abstains_with_reason():
    df = pd.DataFrame({
        "source": ["real"] * 6,
        "machine": [f"M{i}" for i in range(6)],
        "value": [float(i) for i in range(6)]})
    rep = sg.variance_allocation(df, factors=["machine"],
                                 joint_model=False)
    alloc = rep["sides"]["real"]["factors"]["machine"]
    assert alloc["status"] == "abstain_unidentified"
    assert "no within-group" in alloc["reason"]
    assert "abstain" in sg.render_markdown(rep)


def test_tail_render_thin_and_bad_shapes():
    rng = np.random.default_rng(1)
    panel = sg.tail_panel(rng.normal(10, 1, 2000),
                          rng.normal(10, 0.7, 2000),
                          thresholds=[7.0],
                          spec_limits=(7.0, 13.0))
    text = sg.render_markdown(panel)
    assert "Wilson" in text
    with pytest.raises(sg.Refusal):
        sg.tail_panel([[1.0, 2.0]], [1.0, 2.0])
    with pytest.raises(sg.Refusal):
        sg.tail_panel([1.0, 2.0], [1.0, 2.0],
                      spec_limits=(float("nan"), 13.0))
    with pytest.raises(sg.Refusal):
        sg.tail_panel([1.0, 2.0], [1.0, 2.0], quantiles=0.5)


def test_battery_missing_columns_and_inf_bounds_refuse():
    df = _battery_frame()
    with pytest.raises(sg.Refusal):
        sg.battery_report(df, by="nope",
                          replicate_scope="seed_only")
    with pytest.raises(sg.Refusal):
        sg.battery_report(df.drop(columns=["unit_id"]),
                          by="segment",
                          replicate_scope="seed_only")
    with pytest.raises(sg.Refusal):
        sg.battery_report(df, by="segment",
                          replicate_scope="seed_only",
                          bounds=(0.8, float("inf")))


def test_tail_above_side_rendered_and_string_args_refuse():
    panel = sg.tail_panel(np.arange(2000.0),
                          np.arange(2000.0),
                          thresholds=[1995.0])
    text = sg.render_tail_panel_markdown(panel)
    assert "above 0.0025" in text
    assert "thin" in text
    with pytest.raises(sg.Refusal):
        sg.tail_panel([1.0, 2.0], [1.0, 2.0],
                      quantiles="0.5")
    with pytest.raises(sg.Refusal):
        sg.tail_panel([1.0, 2.0], [1.0, 2.0],
                      thresholds="8")


def _crossed_frame(seed=42):
    # Known crossed design: machine variance 4 (SD 2),
    # batch variance 1 (SD 1), residual variance 2.25
    # (SD 1.5); 8 machines x 10 batches x 6 reps, real+sim.
    rng = np.random.default_rng(seed)
    rows = []
    for source, scale in (("real", 1.0), ("sim", 0.8)):
        machine_effect = {m: rng.normal(0, 2 * scale)
                          for m in range(8)}
        batch_effect = {b: rng.normal(0, 1 * scale)
                        for b in range(10)}
        for m in range(8):
            for b in range(10):
                for _ in range(6):
                    rows.append(
                        (source, f"M{m}", f"B{b}",
                         10 + machine_effect[m]
                         + batch_effect[b]
                         + rng.normal(0, 1.5)))
    return pd.DataFrame(rows, columns=["source", "machine",
                                       "batch", "value"])


def test_variance_mixedlm_real_fit_known_design():
    # Exercises the real statsmodels MixedLM path; skipped
    # only when the optional stats extra is absent. CI runs
    # this in the stats-extra job so it cannot rot silently.
    pytest.importorskip("statsmodels")
    rep = sg.variance_allocation(
        _crossed_frame(), factors=["machine", "batch"])
    joint = rep["sides"]["real"]["joint_model"]
    assert joint["available"] is True, joint
    assert joint["converged"] is True
    assert joint["missing_components"] == []
    machine = joint["components"]["machine"]
    batch = joint["components"]["batch"]
    # True variances 4 / 1 / 2.25; REML on 8x10 levels is
    # noisy, so tolerances are wide but would catch a
    # missing, swapped or zero component.
    assert machine["variance"] == pytest.approx(4.0, abs=1.5)
    assert batch["variance"] == pytest.approx(1.0, abs=0.75)
    assert joint["residual_variance"] == pytest.approx(
        2.25, abs=0.75)
    assert machine["at_boundary"] is False
    shares = (machine["share_of_total"]
              + batch["share_of_total"]
              + joint["residual_share_of_total"])
    assert shares == pytest.approx(1.0)
    assert machine["share_of_total"] > \
        batch["share_of_total"]
    json.loads(json.dumps(rep))


def test_variance_mixedlm_single_factor_and_names():
    pytest.importorskip("statsmodels")
    df = _crossed_frame()
    single = sg.variance_allocation(
        df, factors=["machine"])["sides"]["real"][
            "joint_model"]
    assert single["available"] is True, single
    assert set(single["components"]) == {"machine"}
    assert single["components"]["machine"]["variance"] == \
        pytest.approx(4.0, abs=1.5)
    renamed = df.rename(columns={"machine": "machine id",
                                 "batch": "batch-id",
                                 "value": "val ue"})
    joint = sg.variance_allocation(
        renamed, factors=["machine id", "batch-id"],
        value_column="val ue")["sides"]["real"][
            "joint_model"]
    assert joint["available"] is True, joint
    assert set(joint["components"]) == {"machine id",
                                        "batch-id"}


def test_variance_mixedlm_three_factors_not_swapped():
    # statsmodels sorts variance-component names internally;
    # with non-alphabetical factors[1:] a positional mapping
    # swaps components. True variances: shift 1, machine 9,
    # batch 0.25, residual 1.
    pytest.importorskip("statsmodels")
    rng = np.random.default_rng(7)
    shift_effect = {s: rng.normal(0, 1) for s in range(6)}
    machine_effect = {m: rng.normal(0, 3) for m in range(8)}
    batch_effect = {b: rng.normal(0, 0.5) for b in range(10)}
    rows = []
    for s in range(6):
        for m in range(8):
            for b in range(10):
                for _ in range(3):
                    rows.append(
                        ("real", f"S{s}", f"M{m}", f"B{b}",
                         shift_effect[s] + machine_effect[m]
                         + batch_effect[b]
                         + rng.normal(0, 1)))
    df = pd.DataFrame(rows, columns=["source", "shift",
                                     "machine", "batch",
                                     "value"])
    joint = sg.variance_allocation(
        df, factors=["shift", "machine", "batch"],
        min_levels=5)["sides"]["real"]["joint_model"]
    assert joint["available"] is True, joint
    comps = joint["components"]
    assert comps["machine"]["variance"] == \
        pytest.approx(9.0, abs=5.5)
    assert comps["batch"]["variance"] == \
        pytest.approx(0.25, abs=0.5)
    assert comps["machine"]["variance"] > \
        4 * comps["batch"]["variance"]
    # Scale invariance of the boundary flag (metres vs mm).
    tiny = df.copy()
    tiny["value"] = tiny["value"] * 1e-7
    joint_tiny = sg.variance_allocation(
        tiny, factors=["shift", "machine", "batch"],
        min_levels=5)["sides"]["real"]["joint_model"]
    assert joint_tiny["components"]["machine"][
        "at_boundary"] is False
