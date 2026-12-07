"""Study planner: analytic case, monotonicity, trade-off, refusals,
and JSON/rendering identity.

The planner projects units x draws for a decisive gate verdict
from a pilot, on analytic influence-function variances (no
bootstrap). These tests pin the analytic formula against a
hand-derived value, the shape of the projections, the
units-against-draws trade-off, and the refusal vocabulary shared
with F1.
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
    # Lower-noise pilot (sigma = 0.6), ratio at the centre of the
    # bounds: every grid design is in the informative regime, where
    # the decisive probability grows as the SE shrinks. (In the
    # extreme corner — SE so large the interval is several times
    # wider than the whole equivalence region — the refine-tail
    # term can dip before the accept term takes over; that corner
    # is not a design anyone would collect, and no grid design
    # there projects above 1% decisive here.)
    plan = plan_study(_pilot(tau_s=1.0, sig_r=0.6, sig_s=0.6),
                      replicate_scope="seed_only")
    designs = plan["designs"]
    by_r = {}
    by_n = {}
    for d in designs:
        by_r.setdefault(d["R"], []).append(d)
        by_n.setdefault(d["n_units"], []).append(d)
    for r, ds in by_r.items():
        probs = [d["projected_decisive_probability"]
                 for d in sorted(ds, key=lambda d: d["n_units"])]
        assert all(b >= a - 1e-9 for a, b in zip(probs, probs[1:]))
    for n, ds in by_n.items():
        probs = [d["projected_decisive_probability"]
                 for d in sorted(ds, key=lambda d: d["R"])]
        assert all(b >= a - 1e-9 for a, b in zip(probs, probs[1:]))


def test_units_vs_draws_tradeoff_at_high_seed_share():
    # Per-draw noise dominates (sigma = 2, tau = 1: at the pilot's
    # R = 2 the seed share of the unit-mean variance is 2/3), so
    # extra draws are cheap decisive power: the cheapest decisive
    # design must use MORE draws than the pilot, not just more
    # units.
    pilot = _pilot(n=250, R=2, tau_r=1.0, tau_s=1.0, sig_r=2.0,
                   sig_s=2.0, seed=11)
    plan = plan_study(pilot, replicate_scope="seed_only")
    assert plan["pilot"]["sim"]["seed_share"] > 0.5
    rec = plan["recommended_design"]
    assert rec is not None
    assert rec["R"] > plan["pilot"]["sim"]["R_median"]


def test_planner_emits_no_verdict():
    plan = plan_study(_pilot(), replicate_scope="seed_only")
    assert plan["stage"] == "planner"
    assert "verdict" not in plan
    assert "not a verdict" in plan["what_this_is_not"]
    assert plan["recommended_design"] is not None
    rec = plan["recommended_design"]
    assert rec["projected_decisive_probability"] >= \
        plan["target_decisive_probability"]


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


def test_planner_json_rendering_identity():
    plan = plan_study(_pilot(), replicate_scope="seed_only")
    parsed = json.loads(to_json(plan))
    md = render_markdown(plan)
    assert (f"pilot spread ratio (sim/real): {parsed['pilot_ratio']}"
            in md)
    rec = parsed["recommended_design"]
    assert (f"collect n_units {rec['n_units']} per side x R "
            f"{rec['R']} draws per unit" in md)
    assert (f"projected decisive probability: "
            f"{rec['projected_decisive_probability']}" in md)
    assert parsed["replicate_scope"] == "seed_only"
    assert "inherit the pilot's sampling uncertainty" in md
    assert "not a verdict" in md
    # A design-table line matches the JSON numbers exactly.
    d0 = parsed["designs"][0]
    assert (f"n_units {d0['n_units']}, R {d0['R']}: projected "
            f"decisive probability "
            f"{d0['projected_decisive_probability']}" in md)
