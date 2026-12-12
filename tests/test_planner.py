"""Study planner: analytic case, monotonicity, trade-off, refusals,
JSON/rendering identity, and the v0.3.0 assurance construction
(draw-averaged decisive probability, wrong-verdict probability,
two-stage option).

The planner projects units x draws for a decisive gate verdict
from a pilot. Interval widths are analytic (influence-function
variances, no bootstrap); decisive probabilities come in two
reported kinds — a point-based normal approximation (never the
basis of the recommendation) and the ASSURANCE (since v0.3.0):
the decisive probability averaged over the ratios the pilot
cannot rule out, computed by drawing the log ratio from the
pilot's sampling distribution and reading simulated studies
with the shipped gate at each draw. These tests pin the
analytic formula against a hand-derived value, the shape of
the projections, the averaging behaviour (a diffuse pilot's
assurance falls well below a tight pilot's at the same
design), the wrong-verdict probability's bounds, the
two-stage end-to-end path, the units-against-draws trade-off,
and the refusal vocabulary shared with F1.
"""
import json

import numpy as np
import pandas as pd
import pytest

from spreadgate import (Refusal, plan_stage2, plan_study,
                        render_markdown, to_json)
from spreadgate.planner import _log_ratio_se, _side_var_tau2


def _pilot(n=250, R=5, tau_r=1.0, tau_s=0.9, sig_r=1.0, sig_s=1.0,
           seed=7):
    rng = np.random.default_rng(seed)
    rows = {"unit_id": [], "source": [], "replicate": [], "value": []}
    for source, tau, sig in (("real", tau_r, sig_r),
                             ("sim", tau_s, sig_s)):
        a = rng.normal(0, tau, n)
        vals = a[:, None] + rng.normal(0, sig, (n, R))
        for i in range(n):
            for k in range(R):
                rows["unit_id"].append(i)
                rows["source"].append(source)
                rows["replicate"].append(k)
                rows["value"].append(float(vals[i, k]))
    return pd.DataFrame(rows)


def _study(n, R, tau_r=1.0, tau_s=0.9, sig_r=1.0, sig_s=1.0,
           seed=3):
    return _pilot(n=n, R=R, tau_r=tau_r, tau_s=tau_s,
                  sig_r=sig_r, sig_s=sig_s, seed=seed)


# Small grids / simulation shapes keep the simulated planner
# tests fast; the defaults are exercised by the recovery-suite
# validation, not here.
FAST = dict(n_grid=(200, 300, 400, 600), r_grid=(3, 5, 10),
            n_draws=6, n_sim=10)


def test_analytic_if_variance_matches_hand_derivation():
    # Balanced normal design, known components: tau2 = 1,
    # per-draw noise variance sigma2 = 2, pilot R = 5, so the
    # unit means have variance V = tau2 + sigma2/R = 1.4 and the
    # between-unit IF part is A = 2 V^2 (normal fourth moment).
    comp = {"tau2": 1.0, "sigma2_per_draw": 2.0,
            "var_unit_means": 1.4, "between_if_var": 2 * 1.4 ** 2,
            "corrected": True}
    # Hand-derived: Var(tau2-hat) at (n=100, R=5) =
    # [2 (tau2 + sigma2/R)^2 + 2 sigma2^2 / ((R-1) R^2)] / n
    hand = (2 * (1.0 + 2.0 / 5) ** 2
            + 2 * 2.0 ** 2 / ((5 - 1) * 5 ** 2)) / 100
    assert _side_var_tau2(comp, 100, 5) == pytest.approx(hand,
                                                         rel=1e-12)
    # Two identical sides: Var(log ratio) = (Var(log tau2)_sim
    # + Var(log tau2)_real) / 4, each Var(log tau2) = Var/tau2^2.
    se = _log_ratio_se({"real": comp, "sim": comp}, 100, 5)
    assert se == pytest.approx(np.sqrt(0.25 * 2 * hand / 1.0 ** 2),
                               rel=1e-12)


def test_monotonicity_in_n_and_R():
    # The point-based projection is the analytic object whose
    # monotonicity is a theorem-shaped property: at a centred
    # ratio with low noise, its decisive probability grows as
    # the SE shrinks, in both n and R. (The assurance is
    # monotone in expectation, not in any finite simulation,
    # so it is not asserted here.)
    plan = plan_study(_pilot(tau_s=1.0, sig_r=0.6, sig_s=0.6),
                      replicate_scope="seed_only",
                      n_grid=(100, 200, 400), r_grid=(2, 5, 10),
                      n_draws=4, n_sim=5)
    designs = plan["designs"]
    by_r = {}
    by_n = {}
    for d in designs:
        by_r.setdefault(d["R"], []).append(d)
        by_n.setdefault(d["n_units"], []).append(d)
    for r, ds in by_r.items():
        probs = [d["projected_decisive_probability_point_based"]
                 for d in sorted(ds, key=lambda d: d["n_units"])]
        assert all(b >= a - 1e-9 for a, b in zip(probs, probs[1:]))
    for n, ds in by_n.items():
        probs = [d["projected_decisive_probability_point_based"]
                 for d in sorted(ds, key=lambda d: d["R"])]
        assert all(b >= a - 1e-9 for a, b in zip(probs, probs[1:]))


def test_units_vs_draws_tradeoff_at_high_seed_share():
    # Per-draw noise dominates (sigma = 1.5, tau = 1: at the
    # pilot's R = 2 the seed share of the unit-mean variance is
    # above 1/2), so extra draws are cheap decisive power: the
    # cheapest decisive design (chosen on the assurance) must
    # use MORE draws than the pilot, not just more units.
    # n = 2000 keeps the pilot interval inside the band, so
    # the band-edge gate does not trigger and the trade-off
    # is what decides the recommendation (at n = 400 the
    # gate triggers and no shortlisted design passes it).
    pilot = _pilot(n=2000, R=2, tau_r=1.0, tau_s=1.0, sig_r=1.5,
                   sig_s=1.5, seed=21)
    plan = plan_study(pilot, replicate_scope="seed_only",
                      n_grid=(300, 400, 600, 800, 1200),
                      r_grid=(2, 10, 20), n_draws=8, n_sim=10)
    assert plan["pilot"]["sim"]["seed_share"] > 0.5
    rec = plan["recommended_design"]
    assert rec is not None
    assert rec["R"] > plan["pilot"]["sim"]["R_median"]


def test_planner_emits_no_verdict():
    plan = plan_study(_pilot(), replicate_scope="seed_only", **FAST)
    assert plan["stage"] == "planner"
    assert "verdict" not in plan
    assert "not a verdict" in plan["what_this_is_not"]
    assert plan["recommended_design"] is not None
    rec = plan["recommended_design"]
    # The recommendation is chosen on the assurance, and says so.
    # Since the v0.5.0 addendum the re-price decides
    # acceptance (an unconfirmed pick is not a
    # recommendation at all) and the reported assurance is
    # a third independent pricing, which need not itself
    # reach the target.
    assert rec["pick_simulation_assurance"] \
        >= plan["target_decisive_probability"]
    assert rec["reprice_assurance"] \
        >= plan["target_decisive_probability"]
    assert rec["target_confirmed"] is True
    assert plan["target_confirmed_on_repricing"] is True
    assert plan["unconfirmed_pick"] is False
    assert "assurance" in rec["basis"]
    assert rec["assurance_mc_se"] > 0
    assert 0.0 <= rec["wrong_verdict_probability"] <= 1.0


def test_assurance_averaging_tight_vs_diffuse_pilot():
    # The assurance averages the decisive probability over the
    # pilot's own sampling distribution of the ratio. Two
    # pilots reading nearly the same ratio (~1.0, inside the
    # band) but with very different SEs: the tight pilot's
    # assurance at a fixed design stays near its point-based
    # projection, while the diffuse pilot's assurance falls
    # far below the tight one's — its draws stray toward and
    # past the band edges, where studies are rarely decisive.
    kw = dict(replicate_scope="seed_only", n_grid=(300,),
              r_grid=(5,), n_draws=12, n_sim=15)
    tight = plan_study(
        _pilot(n=400, R=5, tau_r=1.0, tau_s=1.0, sig_r=0.5,
               sig_s=0.5, seed=2), **kw)
    diffuse = plan_study(
        _pilot(n=120, R=3, tau_r=1.0, tau_s=1.0, sig_r=2.0,
               sig_s=2.0, seed=3), **kw)
    assert 0.9 < tight["pilot_ratio"] < 1.1
    assert 0.9 < diffuse["pilot_ratio"] < 1.1
    assert diffuse["pilot_log_ratio_se"] \
        > 3.0 * tight["pilot_log_ratio_se"]
    d_tight = tight["designs"][0]
    d_diffuse = diffuse["designs"][0]
    assert d_diffuse["assurance"] < d_tight["assurance"] - 0.2
    # The tight pilot's average barely moves off its point read.
    assert abs(d_tight["assurance"]
               - d_tight["projected_decisive_probability_point_based"]) \
        < 0.1


def test_wrong_verdict_probability_present_and_bounded():
    # Every design reports a wrong-verdict probability under
    # the same averaging as the assurance. A wrong verdict is
    # a subset of the decisive verdicts (refine with the drawn
    # truth inside the band, accept with it outside), so the
    # probability is bounded by the assurance — exactly, since
    # both come from the same simulated counts — and by 1.
    plan = plan_study(_pilot(), replicate_scope="seed_only", **FAST)
    for d in plan["designs"]:
        w = d["wrong_verdict_probability"]
        assert 0.0 <= w <= d["assurance"] <= 1.0
        assert d["wrong_verdict_probability_mc_se"] >= 0.0
    parsed = json.loads(to_json(plan))
    assert "wrong_verdict_probability" in parsed["designs"][0]
    assert "wrong-verdict probability" in render_markdown(plan)


def test_simulated_decisive_reproducible_under_fixed_seed():
    pilot = _pilot()
    kw = dict(replicate_scope="seed_only", n_grid=(200, 400),
              r_grid=(5,), n_draws=6, n_sim=10)
    a = plan_study(pilot, seed=123, **kw)
    b = plan_study(pilot, seed=123, **kw)
    for da, db in zip(a["designs"], b["designs"]):
        assert da["assurance"] == db["assurance"]
        assert da["assurance_mc_se"] == db["assurance_mc_se"]
        assert da["wrong_verdict_probability"] \
            == db["wrong_verdict_probability"]
    assert a["recommended_design"] == b["recommended_design"]


def test_simulated_decisive_near_certain_at_huge_design():
    # Hand-checkable sanity: a centred pilot (ratio 1) with low
    # noise at the largest design — the gate interval is far
    # inside the bounds, so the assurance is near 1, and it is
    # accept that carries it.
    pilot = _pilot(n=250, R=5, tau_r=1.0, tau_s=1.0, sig_r=0.5,
                   sig_s=0.5, seed=9)
    plan = plan_study(pilot, replicate_scope="seed_only",
                      n_grid=(1200,), r_grid=(20,), n_draws=5,
                      n_sim=8)
    d = plan["designs"][0]
    assert d["assurance"] >= 0.95
    assert d["projected_accept_probability"] >= 0.90
    assert d["n_simulated_studies"] == 40


def test_below_floor_designs_are_not_simulated():
    # Since v0.5.0 the design table lists the simulated
    # shortlist: a below-floor design is never shortlisted
    # (its assurance is 0 by construction), so it does not
    # appear in the table at all.
    plan = plan_study(_pilot(), replicate_scope="seed_only",
                      n_grid=(50, 200), r_grid=(5,), n_draws=4,
                      n_sim=5)
    assert plan["simulation"]["n_grid_designs"] == 2
    assert [d["n_units"] for d in plan["designs"]] == [200]
    big = plan["designs"][0]
    assert big["below_floor_A10"] is False
    assert big["n_simulated_studies"] == 20


def test_two_stage_end_to_end():
    # Plan -> stage-1 design -> collect stage 1 -> re-plan.
    pilot = _pilot()
    plan = plan_study(pilot, replicate_scope="seed_only", **FAST)
    rec = plan["recommended_design"]
    assert rec is not None
    s1 = plan["stage1_design"]
    assert s1 is not None
    assert s1["R"] == rec["R"]
    assert s1["n_units"] == max(-(-rec["n_units"] // 2), 100)
    assert s1["source_design"] == "recommended"
    stage1_df = _study(s1["n_units"], s1["R"], seed=31)
    kw = dict(replicate_scope="seed_only", n_grid=(200, 400, 600),
              r_grid=(3, 5, 10), n_draws=6, n_sim=10)
    # Full refit: a stage-2 sizing exists and is coherent.
    p2 = plan_stage2(stage1_df, original_plan=plan, **kw)
    assert p2["stage"] == "planner_stage2"
    assert p2["refit"] == "full"
    add = p2["stage2_additional_design"]
    assert add["additional_units_per_side"] >= 0
    assert add["total_units_per_side"] \
        == s1["n_units"] + add["additional_units_per_side"]
    assert add["R"] >= 2
    # Nuisance-only: centre taken from the original pilot.
    p2n = plan_stage2(stage1_df, original_plan=plan,
                      refit="nuisance", **kw)
    assert p2n["assurance"]["draw_centre_log_ratio"] \
        == plan["pilot_log_ratio"]
    with pytest.raises(Refusal) as ei:
        plan_stage2(stage1_df, refit="nuisance", **kw)
    assert ei.value.code == "A5"
    # Fixed split: stage 2 is exactly the remainder of the
    # original recommendation, and nothing was simulated.
    p2x = plan_stage2(stage1_df, replicate_scope="seed_only",
                      original_plan=plan, refit="none")
    addx = p2x["stage2_additional_design"]
    assert addx["additional_units_per_side"] \
        == max(0, rec["n_units"] - s1["n_units"])
    assert addx["R"] == rec["R"]
    assert p2x["designs"] == []


def test_draw_centre_diagnostic_hook():
    # The draw_centre override (the validation harness's
    # diagnostic hook) moves the draw distribution: centred
    # far above the band, the simulated verdicts at a large
    # design are refines, not accepts.
    pilot = _pilot(n=250, R=5, tau_r=1.0, tau_s=1.0, sig_r=0.5,
                   sig_s=0.5, seed=9)
    plan = plan_study(pilot, replicate_scope="seed_only",
                      n_grid=(600,), r_grid=(10,), n_draws=6,
                      n_sim=10, draw_centre=float(np.log(1.6)))
    assert plan["assurance"]["draw_centre"] \
        == "caller-supplied (diagnostic)"
    d = plan["designs"][0]
    assert d["projected_refine_probability"] \
        > d["projected_accept_probability"]


def test_refusal_non_seed_only_scope_A8():
    with pytest.raises(Refusal) as ei:
        plan_study(_pilot(), replicate_scope="seed+prompt")
    assert ei.value.code == "A8"
    with pytest.raises(Refusal) as ei2:
        plan_study(_pilot(), replicate_scope=None)
    assert ei2.value.code == "A8"


def test_refusal_pilot_without_replicates_A5():
    df = _pilot()
    one_draw = df[df["replicate"] == 0].drop(columns=["replicate"])
    with pytest.raises(Refusal) as ei:
        plan_study(one_draw, replicate_scope="seed_only")
    assert ei.value.code == "A5"
    # Replicate column present but every unit has a single draw on
    # the sim side: nothing to correct, nothing to plan from.
    single = df[df["replicate"] == 0]
    with pytest.raises(Refusal) as ei2:
        plan_study(single, replicate_scope="seed_only")
    assert ei2.value.code == "A5"


def test_refusal_small_pilot_A10():
    with pytest.raises(Refusal) as ei:
        plan_study(_pilot(n=60), replicate_scope="seed_only")
    assert ei.value.code == "A10"


def test_refusal_tau2_at_boundary_A1():
    # Sim units share one true effect (tau = 0): the corrected
    # spread truncates at 0, exactly the A1 condition in F1.
    pilot = _pilot(n=150, R=4, tau_s=0.0, seed=3)
    with pytest.raises(Refusal) as ei:
        plan_study(pilot, replicate_scope="seed_only")
    assert ei.value.code == "A1"


def test_no_recommendation_output_shape():
    # No dead ends (v0.2.2): a pilot whose assurance stays low
    # on a small grid — no design reaches the target, so there
    # is no recommendation, but the best in-grid design (with
    # its Monte Carlo SE) and a marked extrapolated size are
    # still reported.
    pilot = _pilot(n=100, R=5, tau_r=1.0, tau_s=1.15, sig_r=1.5,
                   sig_s=1.5, seed=3)
    plan = plan_study(pilot, replicate_scope="seed_only",
                      n_grid=(100, 150, 200), r_grid=(2, 5),
                      n_draws=6, n_sim=10)
    assert plan["recommendation_status"] == "no_recommendation"
    assert plan["recommended_design"] is None
    best = plan["best_design"]
    assert best["assurance"] < plan["target_decisive_probability"]
    assert best["assurance_mc_se"] > 0
    assert "not a recommendation" in best["basis"]
    ex = plan["extrapolated_design"]
    assert ex is not None and ex["extrapolation"] is True
    assert "extrapolation" in ex["basis"]
    assert "not a recommendation" in ex["basis"]
    # The extrapolated size is beyond the grid it extrapolates
    # from (that is what makes it an extrapolation).
    assert ex["n_units"] > 200 or ex["R"] > 5
    # The stage-1 design follows the best design in this branch.
    assert plan["stage1_design"]["source_design"] == "best"
    # JSON and rendering identity for the new blocks: the same
    # numbers, and the extrapolation marked in both.
    parsed = json.loads(to_json(plan))
    assert parsed["extrapolated_design"]["extrapolation"] is True
    md = render_markdown(plan)
    assert "no recommendation" in md
    assert (f"best design in the grid (not a recommendation): "
            f"n_units {parsed['best_design']['n_units']} per "
            f"side x R {parsed['best_design']['R']} draws per "
            f"unit" in md)
    assert (f"extrapolated design (extrapolation, not a "
            f"recommendation): n_units "
            f"{parsed['extrapolated_design']['n_units']} per "
            f"side x R {parsed['extrapolated_design']['R']} "
            f"draws per unit" in md)


def test_extrapolation_absent_when_recommendation_exists():
    plan = plan_study(_pilot(), replicate_scope="seed_only",
                      **FAST)
    assert plan["recommendation_status"] == "recommended"
    assert plan["recommended_design"] is not None
    assert "best_design" not in plan
    assert "extrapolated_design" not in plan
    assert "extrapolated_design" not in to_json(plan)
    assert "extrapolated design (extrapolation" not in \
        render_markdown(plan)


def test_grid_edge_flag():
    # A single-design grid: the recommendation is the grid's
    # only design, at its largest n and R — on the edge.
    pilot = _pilot(n=250, R=5, tau_r=1.0, tau_s=1.0, sig_r=0.5,
                   sig_s=0.5, seed=9)
    plan = plan_study(pilot, replicate_scope="seed_only",
                      n_grid=(1200,), r_grid=(20,), n_draws=5,
                      n_sim=8)
    assert plan["recommended_design"]["on_grid_edge"] is True
    # The same pilot on a wider grid: the cheapest reaching
    # design is interior, and the flag says so.
    plan2 = plan_study(pilot, replicate_scope="seed_only",
                       n_grid=(200, 400, 800), r_grid=(3, 5, 10),
                       n_draws=6, n_sim=10)
    rec2 = plan2["recommended_design"]
    assert rec2 is not None
    assert rec2["on_grid_edge"] is False
    assert "grid edge" not in render_markdown(plan2)
    # Per-design flags agree with the grid: a design is on the
    # edge exactly when its n or R is the grid's largest.
    for d in plan2["designs"]:
        assert d["on_grid_edge"] == (d["n_units"] == 800
                                     or d["R"] == 10)


def test_quick_mode_default_count():
    # Quick mode lowers the default simulation shape for
    # interactive use and says so in the output; explicit
    # counts always win, and the full default is unchanged.
    kw = dict(replicate_scope="seed_only", n_grid=(200,),
              r_grid=(5,))
    quick = plan_study(_pilot(), quick=True, **kw)
    assert quick["simulation"]["studies_per_design"] == 50
    assert quick["simulation"]["n_draws"] == 10
    assert quick["simulation"]["studies_per_draw"] == 5
    assert quick["simulation"]["mode"] == "quick"
    explicit = plan_study(_pilot(), quick=True, n_draws=6,
                          n_sim=10, **kw)
    assert explicit["simulation"]["studies_per_design"] == 60
    assert explicit["simulation"]["mode"] == "full"
    full = plan_study(_pilot(), **kw)
    assert full["simulation"]["studies_per_design"] == 200
    assert full["simulation"]["n_draws"] == 25
    assert full["simulation"]["studies_per_draw"] == 8
    assert full["simulation"]["mode"] == "full"


def test_planner_json_rendering_identity():
    plan = plan_study(_pilot(), replicate_scope="seed_only", **FAST)
    parsed = json.loads(to_json(plan))
    md = render_markdown(plan)
    assert (f"pilot spread ratio (sim/real): {parsed['pilot_ratio']}"
            in md)
    asu = parsed["assurance"]
    assert (f"assurance: {asu['n_draws']} drawn ratios x "
            f"{asu['studies_per_draw']} studies per design, "
            f"draw centre {asu['draw_centre']} (log ratio "
            f"{asu['draw_centre_log_ratio']})" in md)
    rec = parsed["recommended_design"]
    assert (f"collect n_units {rec['n_units']} per side x R "
            f"{rec['R']} draws per unit" in md)
    assert (f"assurance (decisive probability averaged over "
            f"the pilot's uncertainty): {rec['assurance']} "
            f"(Monte Carlo SE {rec['assurance_mc_se']})" in md)
    assert (f"wrong-verdict probability: "
            f"{rec['wrong_verdict_probability']}" in md)
    sim = parsed["simulation"]
    assert (f"simulation: {sim['n_draws']} draws x "
            f"{sim['studies_per_draw']} studies = "
            f"{sim['studies_per_design']} studies per design, "
            f"seed {sim['seed']}, gate bootstrap "
            f"{sim['gate_n_boot']}, runtime "
            f"{sim['runtime_seconds']} seconds" in md)
    assert parsed["replicate_scope"] == "seed_only"
    assert "inherits the pilot's sampling uncertainty" in md
    assert "not a verdict" in md
    # A design-table line matches the JSON numbers exactly.
    d0 = parsed["designs"][0]
    assert (f"n_units {d0['n_units']}, R {d0['R']}: assurance "
            f"{d0['assurance']} (Monte Carlo SE "
            f"{d0['assurance_mc_se']}, wrong-verdict "
            f"probability {d0['wrong_verdict_probability']}, "
            f"accept {d0['projected_accept_probability']}, "
            f"refine {d0['projected_refine_probability']}, "
            f"point-based "
            f"{d0['projected_decisive_probability_point_based']}), "
            f"90% CI width (log) {d0['ci90_width_log']}, cost "
            f"{d0['total_cost']}" in md)


# ------------------------------------------------------------------
# v0.5.0 frozen fix: analytic pre-screen, independent
# re-pricing with bounded step-ups, two-stage default
# presentation, band-edge warning. Design and bars frozen in
# tests/recovery/RESULTS.md before implementation.
# ------------------------------------------------------------------

import spreadgate.planner as planner_mod


def _fake_assurance(pick=0.95, edge=None,
                    pricing_values=(0.87,)):
    """Fake _assurance_simulation keyed by call kind.

    Pick simulations run at the caller's shape with draws
    centred at the pilot centre. Edge-assurance calls (the
    band-edge gate) run at the same shape with the same
    standardised draws re-centred at the nearer bound, so
    their thetas are the pick thetas shifted by a non-zero
    constant — the fake tells them apart by that exact
    shift. Re-pricing and the third reported pricing both
    run at 50 draws x 20 studies (full mode) and take
    ``pricing_values`` in sequence (the last repeats).
    ``pick`` and ``edge`` may be floats or callables of
    (n_units, R). Wrong-verdict probabilities differ by
    call kind (pick 0.01, edge 0.02, first pricing 0.03,
    later pricings 0.04) so a test can tell which read was
    reported.
    """
    calls = {"pick": 0, "edge": 0, "pricing": 0}
    last_pick_thetas = {}

    def _value(spec, n_units, R):
        return spec(n_units, R) if callable(spec) else spec

    def fake(rng, n_units, R, comps, thetas, studies_per_draw,
             bounds=None):
        thetas = np.asarray(thetas, dtype=float)
        if len(thetas) == 50 and studies_per_draw == 20:
            idx = min(calls["pricing"],
                      len(pricing_values) - 1)
            assurance = pricing_values[idx]
            wrong = 0.03 if calls["pricing"] == 0 else 0.04
            calls["pricing"] += 1
        else:
            prev = last_pick_thetas.get((n_units, R))
            shift = None
            if prev is not None and len(prev) == len(thetas):
                diffs = thetas - prev
                if np.allclose(diffs, diffs[0]) \
                        and abs(diffs[0]) > 1e-9:
                    shift = diffs[0]
            if shift is not None:
                calls["edge"] += 1
                assurance = _value(
                    pick if edge is None else edge, n_units, R)
                wrong = 0.02
            else:
                calls["pick"] += 1
                last_pick_thetas[(n_units, R)] = thetas
                assurance = _value(pick, n_units, R)
                wrong = 0.01
        return {"assurance": assurance,
                "assurance_mc_se": 0.02,
                "wrong_verdict_probability": wrong,
                "wrong_verdict_probability_mc_se": 0.005,
                "accept": assurance, "refine": 0.0,
                "n_simulated": len(thetas) * studies_per_draw}

    return fake, calls


def test_shortlist_cap_respected(monkeypatch):
    fake, calls = _fake_assurance()
    monkeypatch.setattr(planner_mod, "_assurance_simulation",
                        fake)
    # Full default grid (90 designs): at most 12 simulated,
    # each carrying its analytic assurance alongside.
    plan = plan_study(_pilot(), replicate_scope="seed_only")
    assert plan["simulation"]["n_grid_designs"] == 90
    assert len(plan["designs"]) <= 12
    assert plan["simulation"]["n_shortlisted_designs"] \
        == len(plan["designs"])
    assert plan["simulation"]["shortlist_cap"] == 12
    for d in plan["designs"]:
        assert 0.0 <= d["analytic_assurance"] <= 1.0
    assert calls["pick"] == len(plan["designs"])
    # Quick mode: cap 8, re-pricing shape 20 x 10, labelled
    # approximate. (The fake keys re-pricing on the full-mode
    # shape, so quick re-pricing reads as a pick read here;
    # the shape fields are what this asserts.)
    quick = plan_study(_pilot(), replicate_scope="seed_only",
                       quick=True)
    assert len(quick["designs"]) <= 8
    assert quick["simulation"]["shortlist_cap"] == 8
    assert quick["simulation"]["reprice_n_draws"] == 20
    assert quick["simulation"]["reprice_studies_per_draw"] == 10
    assert quick["simulation"]["approximate"] is True
    assert "approximate" in render_markdown(quick)


def test_shortlist_fallback_highest_analytic(monkeypatch):
    # No design's analytic assurance reaches target - 0.20:
    # the shortlist is the 4 designs with the highest
    # analytic assurance.
    fake, calls = _fake_assurance(pick=0.5,
                                 pricing_values=(0.45,))
    monkeypatch.setattr(planner_mod, "_assurance_simulation",
                        fake)
    pilot = _pilot(n=100, R=5, tau_r=1.0, tau_s=1.15,
                   sig_r=1.5, sig_s=1.5, seed=3)
    plan = plan_study(pilot, replicate_scope="seed_only",
                      n_grid=(100, 150, 200), r_grid=(2, 5),
                      n_draws=6, n_sim=10)
    assert len(plan["designs"]) == 4
    assert all(d["analytic_assurance"]
               < plan["target_decisive_probability"] - 0.20
               for d in plan["designs"])
    # Best design is re-priced, and its reported assurance
    # comes from the third independent pricing.
    best = plan["best_design"]
    assert best["assurance"] == 0.45
    assert best["reprice_assurance"] == 0.45
    assert best["pick_simulation_assurance"] == 0.5
    assert calls["pricing"] == 2


def test_reported_assurance_is_third_pricing(monkeypatch):
    # Addendum B: the re-price decides acceptance; the
    # reported numbers come from a further independent
    # pricing, so decision and reported number never share
    # draws.
    fake, calls = _fake_assurance(
        pick=0.95, pricing_values=(0.87, 0.83))
    monkeypatch.setattr(planner_mod, "_assurance_simulation",
                        fake)
    plan = plan_study(_pilot(), replicate_scope="seed_only",
                      **FAST)
    rec = plan["recommended_design"]
    assert rec is not None
    assert rec["assurance"] == 0.83
    assert rec["reprice_assurance"] == 0.87
    assert rec["pick_simulation_assurance"] == 0.95
    assert rec["wrong_verdict_probability"] == 0.04
    assert rec["reprice_wrong_verdict_probability"] == 0.03
    assert rec["target_confirmed"] is True
    assert rec["unconfirmed_pick"] is False
    assert plan["unconfirmed_pick"] is False
    assert rec["n_step_ups"] == 0
    assert rec["reprice"]["n_draws"] == 50
    assert rec["reported_pricing"]["n_draws"] == 50
    assert rec["reported_pricing"]["studies_per_draw"] == 20
    assert calls["pricing"] == 2
    # Gate not triggered for this pilot: no edge assurance.
    assert plan["band_edge_gate"]["triggered"] is False
    assert rec["edge_assurance"] is None
    assert all(d["edge_assurance"] is None
               for d in plan["designs"])
    assert "third independent pricing" in render_markdown(plan)


def test_unconfirmed_pick_is_not_a_recommendation(monkeypatch):
    # Addendum C: re-pricing never confirms (at most 3
    # step-ups, 4 re-pricings), so the pick does not count
    # as a recommendation; it is reported like the best
    # design, with the unconfirmed occurrence recorded.
    fake, calls = _fake_assurance(pick=0.95,
                                 pricing_values=(0.70,))
    monkeypatch.setattr(planner_mod, "_assurance_simulation",
                        fake)
    plan = plan_study(_pilot(), replicate_scope="seed_only",
                      **FAST)
    assert plan["recommendation_status"] == "no_recommendation"
    assert plan["recommended_design"] is None
    assert plan["unconfirmed_pick"] is True
    assert plan["target_confirmed_on_repricing"] is False
    best = plan["best_design"]
    assert best["unconfirmed_pick"] is True
    assert best["target_confirmed"] is False
    assert best["n_step_ups"] == 3
    # 4 re-pricings (initial pick + 3 step-ups) plus the
    # third pricing for the reported number.
    assert calls["pricing"] == 5
    assert best["assurance"] == 0.70
    assert best["reprice_assurance"] == 0.70
    # The reported design is the fourth-cheapest eligible
    # design in the shortlist.
    eligible = sorted(
        [d for d in plan["designs"]
         if d["eligible_for_recommendation"]],
        key=lambda d: (d["total_cost"], d["n_units"], d["R"]))
    assert len(eligible) >= 4
    assert (best["n_units"], best["R"]) == (
        eligible[3]["n_units"], eligible[3]["R"])
    md = render_markdown(plan)
    assert "failed every independent re-pricing" in md
    assert "does not count as a recommendation" in md


def test_step_up_confirms_on_larger_design(monkeypatch):
    fake, calls = _fake_assurance(
        pick=0.95, pricing_values=(0.70, 0.85, 0.82))
    monkeypatch.setattr(planner_mod, "_assurance_simulation",
                        fake)
    plan = plan_study(_pilot(), replicate_scope="seed_only",
                      **FAST)
    rec = plan["recommended_design"]
    assert rec["n_step_ups"] == 1
    # Re-price confirmed at 0.85; reported assurance is the
    # third pricing, 0.82.
    assert rec["reprice_assurance"] == 0.85
    assert rec["assurance"] == 0.82
    assert rec["target_confirmed"] is True
    reaching = sorted(
        [d for d in plan["designs"]
         if d["eligible_for_recommendation"]],
        key=lambda d: (d["total_cost"], d["n_units"], d["R"]))
    assert (rec["n_units"], rec["R"]) == (
        reaching[1]["n_units"], reaching[1]["R"])


def test_band_edge_warning_fires_and_not_otherwise(monkeypatch):
    fake, _ = _fake_assurance()
    monkeypatch.setattr(planner_mod, "_assurance_simulation",
                        fake)
    kw = dict(replicate_scope="seed_only", n_grid=(200, 400),
              r_grid=(5,), n_draws=6, n_sim=10)
    # Pilot ratio near the upper bound with a wide interval:
    # the 90% interval crosses 1.25 and the warning fires,
    # in the dict and the rendering.
    near = plan_study(
        _pilot(n=120, R=3, tau_r=1.0, tau_s=1.22, sig_r=1.5,
               sig_s=1.5, seed=4), **kw)
    bw = near["band_edge_warning"]
    assert bw is not None
    assert bw["pilot_ratio_ci90"][0] < 1.25 \
        < bw["pilot_ratio_ci90"][1]
    assert "truth may sit near the band edge" in bw["message"]
    assert "warning: band-edge warning" in render_markdown(near)
    # Tight pilot centred in the band: no crossing, no
    # warning.
    centred = plan_study(
        _pilot(n=400, R=5, tau_r=1.0, tau_s=1.0, sig_r=0.5,
               sig_s=0.5, seed=2), **kw)
    assert centred["band_edge_warning"] is None
    assert "warning: band-edge warning" not in render_markdown(centred)


def test_two_stage_presented_as_default(monkeypatch):
    fake, _ = _fake_assurance()
    monkeypatch.setattr(planner_mod, "_assurance_simulation",
                        fake)
    plan = plan_study(_pilot(), replicate_scope="seed_only",
                      **FAST)
    assert plan["recommended_route"] == "two_stage"
    ts = plan["two_stage_recommendation"]
    rec = plan["recommended_design"]
    assert ts["stage1_design"] == plan["stage1_design"]
    assert ts["combined_design"]["n_units"] == rec["n_units"]
    assert ts["combined_design"]["R"] == rec["R"]
    # Two-stage projected width is the width at the
    # recommended (combined) design.
    assert ts["projected_ci90_width_log"] \
        == rec["ci90_width_log"]
    md = render_markdown(plan)
    assert "recommended route: two-stage" in md
    # The two-stage route is presented before the one-stage
    # design reported alongside it.
    assert md.index("recommended route: two-stage") \
        < md.index("collect n_units")


# ------------------------------------------------------------------
# v0.5.0 addendum: A2 band-edge gate (price at the nearer
# bound), B third independent pricing, C unconfirmed pick is
# not a recommendation. Frozen in tests/recovery/RESULTS.md
# before implementation.
# ------------------------------------------------------------------

def _gate_pilot():
    # Ratio near the upper bound, wide interval crossing
    # 1.25: the band-edge gate triggers, gate bound 1.25.
    return _pilot(n=120, R=3, tau_r=1.0, tau_s=1.22,
                  sig_r=1.5, sig_s=1.5, seed=4)


def test_band_edge_gate_blocks_pick(monkeypatch):
    # Pick-simulation assurance reaches the target at every
    # design, but edge assurance does not: no design may be
    # recommended, and the best design carries its edge
    # assurance as information.
    fake, calls = _fake_assurance(pick=0.95, edge=0.70,
                                 pricing_values=(0.90,))
    monkeypatch.setattr(planner_mod, "_assurance_simulation",
                        fake)
    plan = plan_study(_gate_pilot(),
                      replicate_scope="seed_only", **FAST)
    assert plan["band_edge_warning"] is not None
    assert plan["band_edge_gate"]["triggered"] is True
    assert plan["band_edge_gate"]["bound"] == 1.25
    assert calls["edge"] == len(plan["designs"])
    assert all(d["reaches_target"] for d in plan["designs"])
    assert all(d["edge_assurance"] == 0.70
               for d in plan["designs"])
    assert all(d["band_edge_gate_passed"] is False
               for d in plan["designs"])
    assert not any(d["eligible_for_recommendation"]
                   for d in plan["designs"])
    assert plan["recommendation_status"] == "no_recommendation"
    assert plan["recommended_design"] is None
    assert plan["unconfirmed_pick"] is False
    best = plan["best_design"]
    assert best["edge_assurance"] == 0.70
    assert best["band_edge_gate"]["triggered"] is True
    assert best["band_edge_gate"]["passed"] is False
    md = render_markdown(plan)
    assert "band-edge gate: triggered" in md
    assert "no shortlisted design both reached the target" in md


def test_band_edge_gate_passes_at_larger_design(monkeypatch):
    # Edge assurance reaches the target only at n >= 400:
    # the pick is the cheapest design passing both the
    # pick simulation and the gate, and the reported
    # assurance stays the pilot-centre third pricing.
    fake, calls = _fake_assurance(
        pick=0.95,
        edge=lambda n, R: 0.90 if n >= 400 else 0.70,
        pricing_values=(0.88, 0.86))
    monkeypatch.setattr(planner_mod, "_assurance_simulation",
                        fake)
    plan = plan_study(_gate_pilot(),
                      replicate_scope="seed_only", **FAST)
    rec = plan["recommended_design"]
    assert rec is not None
    eligible = sorted(
        [d for d in plan["designs"]
         if d["eligible_for_recommendation"]],
        key=lambda d: (d["total_cost"], d["n_units"], d["R"]))
    assert (rec["n_units"], rec["R"]) == (
        eligible[0]["n_units"], eligible[0]["R"])
    assert rec["n_units"] >= 400
    assert rec["edge_assurance"] == 0.90
    assert rec["band_edge_gate"]["triggered"] is True
    assert rec["band_edge_gate"]["bound"] == 1.25
    assert rec["band_edge_gate"]["passed"] is True
    # Reported assurance is the pilot-centre third pricing,
    # not the edge assurance.
    assert rec["assurance"] == 0.86
    assert rec["reprice_assurance"] == 0.88
    md = render_markdown(plan)
    assert "band-edge gate: triggered" in md
    assert "the gate passed" in md
