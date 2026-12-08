"""Study planner: analytic case, monotonicity, trade-off, refusals,
JSON/rendering identity, and the v0.2.1 decisive-probability fix
(conservative centre, simulated gate reads, reproducibility).

The planner projects units x draws for a decisive gate verdict
from a pilot. Interval widths are analytic (influence-function
variances, no bootstrap); decisive probabilities come in two
reported kinds — a point-based normal approximation (never the
basis of the recommendation) and a conservative simulated
probability (studies simulated from the pilot's fitted
components, centred at the conservative ratio, read with the
shipped gate). These tests pin the analytic formula against a
hand-derived value, the shape of the projections, the
units-against-draws trade-off, the refusal vocabulary shared
with F1, and the fix's three named behaviours.
"""
import json

import numpy as np
import pandas as pd
import pytest

from spreadgate import Refusal, plan_study, render_markdown, to_json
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


# Small grids / simulation counts keep the simulated planner
# tests fast; the defaults are exercised by the recovery-suite
# validation, not here.
FAST = dict(n_grid=(200, 300, 400, 600), r_grid=(3, 5, 10),
            n_sim=40)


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
    # the SE shrinks, in both n and R. (The simulated
    # conservative probability is monotone in expectation, not
    # in any finite simulation, so it is not asserted here.)
    plan = plan_study(_pilot(tau_s=1.0, sig_r=0.6, sig_s=0.6),
                      replicate_scope="seed_only",
                      n_grid=(100, 200, 400), r_grid=(2, 5, 10),
                      n_sim=20)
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
    # cheapest decisive design (chosen on the conservative
    # simulated projection) must use MORE draws than the pilot,
    # not just more units. The pilot seed is one whose read sits
    # near the true ratio 1.0, so the conservative centre stays
    # inside the bounds and the grid below can reach the target.
    pilot = _pilot(n=400, R=2, tau_r=1.0, tau_s=1.0, sig_r=1.5,
                   sig_s=1.5, seed=21)
    plan = plan_study(pilot, replicate_scope="seed_only",
                      n_grid=(300, 400, 600, 800, 1200),
                      r_grid=(2, 10, 20), n_sim=50)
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
    # The recommendation is chosen on the conservative simulated
    # probability, and says so.
    assert rec["projected_decisive_probability"] >= \
        plan["target_decisive_probability"]
    assert "conservative" in rec["basis"]
    assert rec["projected_decisive_probability_mc_se"] > 0


def test_conservative_recommendation_not_smaller_than_point_based():
    # Fix 1: pricing designs from the conservative centre (the
    # pilot interval end nearest the band edge) must not shrink
    # the recommended design relative to pricing from the
    # pilot's point read. Low noise makes the design frontier
    # n-driven, so the comparison is on n_units.
    pilot = _pilot(n=300, R=5, tau_r=1.0, tau_s=0.92, sig_r=0.5,
                   sig_s=0.5, seed=5)
    plan = plan_study(pilot, replicate_scope="seed_only",
                      n_grid=(150, 200, 300, 400, 600),
                      r_grid=(2, 5), n_sim=60)
    # The conservative centre is at least as far from 0 as the
    # point read (it is the interval end nearer the edge).
    assert abs(plan["conservative"]["log_ratio"]) >= \
        abs(plan["pilot_log_ratio"])
    target = plan["target_decisive_probability"]
    point_reaching = [d for d in plan["designs"]
                      if d["projected_decisive_probability_point_based"]
                      >= target]
    assert point_reaching
    point_best = min(point_reaching,
                     key=lambda d: (d["total_cost"], d["n_units"],
                                    d["R"]))
    rec = plan["recommended_design"]
    assert rec is not None
    assert rec["n_units"] >= point_best["n_units"]


def test_simulated_decisive_reproducible_under_fixed_seed():
    pilot = _pilot()
    kw = dict(replicate_scope="seed_only", n_grid=(200, 400),
              r_grid=(5,), n_sim=30)
    a = plan_study(pilot, seed=123, **kw)
    b = plan_study(pilot, seed=123, **kw)
    for da, db in zip(a["designs"], b["designs"]):
        assert da["projected_decisive_probability"] == \
            db["projected_decisive_probability"]
        assert da["projected_decisive_probability_mc_se"] == \
            db["projected_decisive_probability_mc_se"]
    assert a["recommended_design"] == b["recommended_design"]


def test_simulated_decisive_near_certain_at_huge_design():
    # Hand-checkable sanity: a centred pilot (ratio 1) with low
    # noise at the largest design — the gate interval is far
    # inside the bounds, so the simulated decisive rate is
    # near 1, and it is accept that carries it.
    pilot = _pilot(n=250, R=5, tau_r=1.0, tau_s=1.0, sig_r=0.5,
                   sig_s=0.5, seed=9)
    plan = plan_study(pilot, replicate_scope="seed_only",
                      n_grid=(1200,), r_grid=(20,), n_sim=40)
    d = plan["designs"][0]
    assert d["projected_decisive_probability"] >= 0.95
    assert d["projected_accept_probability"] >= 0.90
    assert d["n_simulated_studies"] == 40


def test_below_floor_designs_are_not_simulated():
    plan = plan_study(_pilot(), replicate_scope="seed_only",
                      n_grid=(50, 200), r_grid=(5,), n_sim=20)
    small, big = plan["designs"]
    assert small["below_floor_A10"] is True
    assert small["n_simulated_studies"] == 0
    assert small["projected_decisive_probability"] == 0.0
    assert big["n_simulated_studies"] == 20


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
    # No dead ends (v0.2.2): a pilot whose conservative centre
    # sits past the band edge on a small grid — no design
    # reaches the target, so there is no recommendation, but
    # the best in-grid design (with its Monte Carlo SE) and a
    # marked extrapolated size are still reported.
    pilot = _pilot(n=100, R=5, tau_r=1.0, tau_s=1.15, sig_r=1.5,
                   sig_s=1.5, seed=3)
    plan = plan_study(pilot, replicate_scope="seed_only",
                      n_grid=(100, 150, 200), r_grid=(2, 5),
                      n_sim=30)
    assert plan["recommendation_status"] == "no_recommendation"
    assert plan["recommended_design"] is None
    best = plan["best_design"]
    assert best["projected_decisive_probability"] < \
        plan["target_decisive_probability"]
    assert best["projected_decisive_probability_mc_se"] > 0
    assert "not a recommendation" in best["basis"]
    ex = plan["extrapolated_design"]
    assert ex is not None and ex["extrapolation"] is True
    assert "extrapolation" in ex["basis"]
    assert "not a recommendation" in ex["basis"]
    # The extrapolated size is beyond the grid it extrapolates
    # from (that is what makes it an extrapolation).
    assert ex["n_units"] > 200 or ex["R"] > 5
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
                      n_grid=(1200,), r_grid=(20,), n_sim=40)
    assert plan["recommended_design"]["on_grid_edge"] is True
    # The same pilot on a wider grid: the cheapest reaching
    # design is interior, and the flag says so.
    plan2 = plan_study(pilot, replicate_scope="seed_only",
                       n_grid=(200, 400, 800), r_grid=(3, 5, 10),
                       n_sim=40)
    rec2 = plan2["recommended_design"]
    assert rec2 is not None
    assert (rec2["n_units"], rec2["R"]) == (400, 3)
    assert rec2["on_grid_edge"] is False
    assert "grid edge" not in render_markdown(plan2)
    # Per-design flags agree with the grid: a design is on the
    # edge exactly when its n or R is the grid's largest.
    for d in plan2["designs"]:
        assert d["on_grid_edge"] == (d["n_units"] == 800
                                     or d["R"] == 10)


def test_level_parameter_moves_conservative_centre():
    # A milder bound (70%) prices designs from a centre closer
    # to the pilot's point read than the 80% default: the
    # conservative log ratio moves toward the point estimate,
    # on the same side of it.
    pilot = _pilot(n=300, R=5, tau_r=1.0, tau_s=0.92, sig_r=0.5,
                   sig_s=0.5, seed=5)
    kw = dict(replicate_scope="seed_only", n_grid=(200,),
              r_grid=(5,), n_sim=20)
    p80 = plan_study(pilot, level=0.80, **kw)
    p70 = plan_study(pilot, level=0.70, **kw)
    assert p80["conservative"]["level_one_sided"] == 0.8
    assert p70["conservative"]["level_one_sided"] == 0.7
    theta = p80["pilot_log_ratio"]
    c80 = p80["conservative"]["log_ratio"]
    c70 = p70["conservative"]["log_ratio"]
    assert abs(c70 - theta) < abs(c80 - theta)
    assert (c70 - theta) * (c80 - theta) > 0


def test_quick_mode_default_count():
    # Quick mode lowers the default simulation count for
    # interactive use and says so in the output; an explicit
    # n_sim always wins, and the full default is unchanged.
    kw = dict(replicate_scope="seed_only", n_grid=(200,),
              r_grid=(5,))
    quick = plan_study(_pilot(), quick=True, **kw)
    assert quick["simulation"]["n_sim_per_design"] == 50
    assert quick["simulation"]["mode"] == "quick"
    explicit = plan_study(_pilot(), quick=True, n_sim=30, **kw)
    assert explicit["simulation"]["n_sim_per_design"] == 30
    assert explicit["simulation"]["mode"] == "full"
    full = plan_study(_pilot(), **kw)
    assert full["simulation"]["n_sim_per_design"] == 200
    assert full["simulation"]["mode"] == "full"


def test_planner_json_rendering_identity():
    plan = plan_study(_pilot(), replicate_scope="seed_only", **FAST)
    parsed = json.loads(to_json(plan))
    md = render_markdown(plan)
    assert (f"pilot spread ratio (sim/real): {parsed['pilot_ratio']}"
            in md)
    assert (f"conservative ratio (one-sided level "
            f"{parsed['conservative']['level_one_sided']}, the "
            f"interval end nearest the band edge): "
            f"{parsed['conservative']['ratio']}" in md)
    rec = parsed["recommended_design"]
    assert (f"collect n_units {rec['n_units']} per side x R "
            f"{rec['R']} draws per unit" in md)
    assert (f"projected decisive probability (conservative, "
            f"simulated): {rec['projected_decisive_probability']} "
            f"(Monte Carlo SE "
            f"{rec['projected_decisive_probability_mc_se']})" in md)
    assert (f"simulation: {parsed['simulation']['n_sim_per_design']} "
            f"studies per design, seed "
            f"{parsed['simulation']['seed']}, gate bootstrap "
            f"{parsed['simulation']['gate_n_boot']}, runtime "
            f"{parsed['simulation']['runtime_seconds']} seconds"
            in md)
    assert parsed["replicate_scope"] == "seed_only"
    assert "inherits the pilot's sampling uncertainty" in md
    assert "not a verdict" in md
    # A design-table line matches the JSON numbers exactly.
    d0 = parsed["designs"][0]
    assert (f"n_units {d0['n_units']}, R {d0['R']}: projected "
            f"decisive probability "
            f"{d0['projected_decisive_probability']} (accept "
            f"{d0['projected_accept_probability']}, refine "
            f"{d0['projected_refine_probability']}, Monte Carlo "
            f"SE {d0['projected_decisive_probability_mc_se']}, "
            f"point-based "
            f"{d0['projected_decisive_probability_point_based']}), "
            f"90% CI width (log) {d0['ci90_width_log']}, cost "
            f"{d0['total_cost']}" in md)
