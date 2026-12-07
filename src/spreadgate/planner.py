"""Study planner: how many units x draws a decisive verdict needs.

The planner answers a design question from a PILOT table (the
standard long-table schema, replicates declared ``seed_only``):
given the pilot's variance components, which candidate designs
(n units per side, R draws per unit) are projected to give the
spread gate a decisive verdict — its 90% interval falling entirely
inside the equivalence bounds (accept) or entirely outside on one
side (refine)?

Method (analytic; no bootstrap anywhere in this module, and no F3
repeat SDs): for each side the pilot gives the between-unit
variance tau2 and the per-draw noise variance sigma2 (from F1's
sufficient statistics: unit means m_i and noise terms
q_i = sigma2_i / R_i). The influence function of tau2-hat is
IF_i = [(m_i - mean)^2 - Var(m)] - [q_i - mean(q)], so
Var(tau2-hat) = Var(IF) / n. The planner splits Var(IF) into:

- a between-unit part A = Var((m_i - mean)^2 - Var(m)), estimated
  empirically from the pilot's unit means and rescaled to a design
  with R draws by (V(R) / V_pilot)^2, where V(R) = tau2 + sigma2/R
  is the variance of a unit mean under that design (the fourth
  moment of the unit means scales with the square of their
  variance — the normal-theory rescaling);
- a noise part B(R) = 2 sigma2^2 / ((R - 1) R^2), the normal-theory
  variance of the estimated noise term q-bar at R draws (a sample
  variance of R normal draws has variance 2 sigma^4 / (R - 1), and
  q = s^2 / R). The covariance of the two parts is zero when the
  draws are normal (a sample mean and a sample variance of the
  same normal draws are independent); that is the stated
  approximation.

Then Var(tau2-hat; n, R) = [A(R) + B(R)] / n — the between-unit
part scaling with 1/n, the noise part entering through V(R) and
B(R) — and, by the delta method,
Var(log tau2) = Var(tau2-hat) / tau2^2. The two sides are two
populations, so Var(log ratio) = (Var(log tau2_sim)
+ Var(log tau2_real)) / 4.

Projected decisive probability: the future log-ratio estimate is
taken as normal around the pilot's log ratio with the design's SE;
the gate interval is estimate +- z_0.95 * SE. The probability that
it falls entirely inside the bounds (accept) or entirely outside
on either side (refine) is read off that normal distribution in
closed form. Designs below the gate's unit floor (A10) can never
be decisive — the gate abstains there — so their projected
decisive probability is 0 by construction.

A projection is not a verdict: the planner never gates and never
emits accept/refine. Its numbers inherit the pilot's own sampling
uncertainty (the pilot's components are estimates), which the
output states plainly. Refusals reuse F1's vocabulary: A8 for the
scope contract, A5 when the pilot cannot support the components
(no replicates on the sim side, missing columns, an empty side),
A1 when a corrected side's tau2 truncates at 0, A10 when the
pilot is below the gate's unit floor.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from scipy import stats

from .contract import Refusal, validate_replicate_scope
from .f1 import (
    _components,
    _replicate_scores,
    _side_unit_stats,
    crossed_seed_screen,
)
from .gate import DEFAULT_BOUNDS
from .report import FEW_UNITS_FLOOR, HEAVY_TAIL_KURTOSIS, _round

Z90 = float(stats.norm.ppf(0.95))

DEFAULT_N_GRID = (100, 150, 200, 300, 400, 600, 800, 1200)
DEFAULT_R_GRID = (2, 3, 4, 5, 8, 10, 15, 20)

PROJECTION_NOTE = (
    "projection from a pilot, not a verdict: the projected "
    "probabilities come from a normal approximation on the log "
    "scale centred at the pilot's estimated ratio, with analytic "
    "influence-function variances. The pilot's variance "
    "components are themselves estimates, so the projections "
    "inherit the pilot's sampling uncertainty; a design that "
    "projects as decisive can still abstain. Validation "
    "(VALIDATION.md): the projected CI widths were accurate "
    "(within 5-9% of the realised mean width), but the "
    "projected decisive probabilities were optimistic in both "
    "validation regimes (realised 0.68 and 0.57 against "
    "projected 0.80 and 0.81 at M = 1000) — treat the "
    "projected decisive probability as an upper bound, and "
    "size up from the recommended design if the decisive "
    "verdict is the point of the study.")


def _side_planner_components(side: dict) -> dict:
    """Planner components for one side from its sufficient statistics.

    Adds to F1's components: the per-draw noise variance sigma2,
    the empirical between-unit influence-function part A (the
    variance of (m_i - mean)^2 - Var(m) across units), and the
    pilot variance of the unit means V.
    """
    comp = _components(side)
    m, q, r = side["means"], side["noise"], side["R"]
    var_means = comp["uncorrected_variance"]
    if side["correctable"]:
        sigma2 = float(np.mean(q * r))
        centred_sq = (m - float(np.mean(m))) ** 2 - var_means
        a_var = float(np.var(centred_sq, ddof=1)) if len(m) >= 2 \
            else 0.0
    else:
        sigma2 = 0.0
        a_var = float(np.var((m - float(np.mean(m))) ** 2
                             - var_means, ddof=1)) if len(m) >= 2 \
            else 0.0
    comp.update({
        "sigma2_per_draw": sigma2,
        "var_unit_means": float(var_means),
        "between_if_var": a_var,
    })
    return comp


def _side_var_tau2(comp: dict, n_units: int, R: int) -> float:
    """Analytic Var(tau2-hat) for one side at a candidate design.

    Between-unit part: the pilot's empirical A, rescaled by
    (V(R)/V_pilot)^2 with V(R) = tau2 + sigma2/R. Noise part:
    B(R) = 2 sigma2^2 / ((R - 1) R^2) (zero for an uncorrected
    side, whose sigma2 is 0). The total is divided by n.
    """
    tau2 = comp["tau2"]
    sigma2 = comp["sigma2_per_draw"]
    v_pilot = comp["var_unit_means"]
    v_design = tau2 + sigma2 / R
    a_design = comp["between_if_var"] * (v_design / v_pilot) ** 2 \
        if v_pilot > 0 else comp["between_if_var"]
    b_design = (2.0 * sigma2 ** 2 / ((R - 1) * R ** 2)
                if comp["corrected"] and R >= 2 else 0.0)
    return float((a_design + b_design) / n_units)


def _log_ratio_se(comps: dict, n_units: int, R: int) -> float:
    """SE of the log spread ratio at a candidate design."""
    var = 0.0
    for side in ("real", "sim"):
        comp = comps[side]
        var += _side_var_tau2(comp, n_units, R) / comp["tau2"] ** 2
    return float(np.sqrt(var / 4.0))


def _decisive_probability(theta_log: float, se: float,
                          bounds=DEFAULT_BOUNDS,
                          n_units: int | None = None) -> dict:
    """Closed-form decisive probability under the normal approx.

    The future estimate is N(theta_log, se^2); its gate interval
    is estimate +- Z90 * se. Decisive = entirely inside the bounds
    (accept) or entirely below / above them (refine). Below the
    gate's unit floor the gate abstains (A10), so the probability
    is 0 by construction.
    """
    if n_units is not None and n_units < FEW_UNITS_FLOOR:
        return {"accept": 0.0, "refine": 0.0, "decisive": 0.0,
                "below_floor_A10": True}
    lo_b, hi_b = float(np.log(bounds[0])), float(np.log(bounds[1]))
    if se <= 0:
        inside = lo_b < theta_log < hi_b
        outside = theta_log < lo_b or theta_log > hi_b
        return {"accept": 1.0 if inside else 0.0,
                "refine": 1.0 if outside else 0.0,
                "decisive": 1.0 if (inside or outside) else 0.0,
                "below_floor_A10": False}
    p_accept = float(stats.norm.cdf((hi_b - Z90 * se - theta_log) / se)
                     - stats.norm.cdf((lo_b + Z90 * se - theta_log) / se))
    p_below = float(stats.norm.cdf((lo_b - Z90 * se - theta_log) / se))
    p_above = float(1.0 - stats.norm.cdf(
        (hi_b + Z90 * se - theta_log) / se))
    p_accept = max(p_accept, 0.0)
    return {"accept": p_accept, "refine": p_below + p_above,
            "decisive": p_accept + p_below + p_above,
            "below_floor_A10": False}


def plan_study(df: pd.DataFrame, *,
               replicate_scope: str | None = None,
               bounds=DEFAULT_BOUNDS,
               target_decisive: float = 0.80,
               cost_per_unit: float = 1.0,
               cost_per_draw: float = 0.1,
               n_grid=None, r_grid=None) -> dict:
    """Plan a decisive spread-gate study from a pilot table.

    ``df`` is a pilot in the standard schema (unit_id, source,
    replicate, value). ``replicate_scope`` must be declared
    explicitly (enforced contract, no default) and, as in F1,
    every scope other than ``seed_only`` refuses (A8). The pilot
    must carry replicates on the sim side (else A5: there is no
    noise component to trade units against draws with), must have
    at least the gate's unit floor of units on each side (else
    A10), and a corrected side whose tau2 truncates at 0 refuses
    (A1), exactly as in F1.

    Returns a projection document (stage "planner"): the pilot's
    components, the pilot ratio, and a table of candidate designs
    (n units per side x R draws per unit) with the projected 90%
    CI width for the log ratio, the projected decisive
    probability, and a simple cost (both sides at the same design;
    cost = 2 * n * (cost_per_unit + R * cost_per_draw)). The
    cheapest design reaching ``target_decisive`` is marked as the
    recommendation. This is a planning aid: it emits no verdict.
    """
    has_config = "config" in df.columns
    has_replicates = "replicate" in df.columns
    validate_replicate_scope(replicate_scope, has_config=has_config,
                             has_replicates=has_replicates)
    if not (0.0 < float(target_decisive) < 1.0):
        raise Refusal("A5", "target_decisive must lie strictly "
                            "between 0 and 1.")
    if cost_per_unit < 0 or cost_per_draw < 0 \
            or (cost_per_unit == 0 and cost_per_draw == 0):
        raise Refusal("A5", "cost_per_unit and cost_per_draw must "
                            "be non-negative and not both zero.")
    n_grid = sorted({int(n) for n in (n_grid or DEFAULT_N_GRID)})
    r_grid = sorted({int(r) for r in (r_grid or DEFAULT_R_GRID)})
    if any(n < 10 for n in n_grid) or any(r < 2 for r in r_grid):
        raise Refusal("A5", "candidate designs need n_units >= 10 "
                            "and R >= 2 (a design with R = 1 "
                            "carries no replicates, so its spread "
                            "cannot be seed-corrected).")
    scores, n_items = _replicate_scores(df)
    sides, comps = {}, {}
    for source in ("real", "sim"):
        st = _side_unit_stats(scores, source, has_config)
        if st is None:
            raise Refusal("A5", f"the {source} side is empty.")
        sides[source] = st
        comps[source] = _side_planner_components(st)
    if not comps["sim"]["corrected"]:
        raise Refusal("A5", "the sim side of the pilot carries no "
                            "replicates; there is no noise "
                            "component to plan the units-against-"
                            "draws trade-off from. Collect a pilot "
                            "with replicate draws on the sim side.")
    truncating = [s for s in ("real", "sim")
                  if comps[s]["corrected"]
                  and comps[s]["tau2_truncated_at_zero"]]
    if truncating:
        raise Refusal("A1", f"tau2 truncates at 0 on the "
                            f"{truncating} side(s) of the pilot; "
                            "the pilot's spread is at its "
                            "seed-noise floor, so no design "
                            "projection is honest from it. "
                            "Components are the F1 output for the "
                            "same table.")
    for source in ("real", "sim"):
        if comps[source]["tau2"] <= 0:
            raise Refusal("A5", f"the {source} side of the pilot "
                                "has no positive spread; no ratio "
                                "exists to plan around.")
    n_min = min(comps["real"]["n_units"], comps["sim"]["n_units"])
    if n_min < FEW_UNITS_FLOOR:
        raise Refusal("A10", f"the pilot's smaller side has "
                             f"{n_min} units, below the gate's "
                             f"unit floor of {FEW_UNITS_FLOOR}; "
                             "projections from a pilot this size "
                             "would rest on components the gate "
                             "itself does not decide from. Collect "
                             "a larger pilot.")
    warnings = []
    if not comps["real"]["corrected"]:
        warnings.append(
            "the real side of the pilot carries no replicates: "
            "its per-draw noise is taken as 0 in the projections, "
            "so its tau2 is its uncorrected variance. If the real "
            "measurements do carry run-to-run noise, the projected "
            "widths are optimistic for the real side.")
    for source in ("real", "sim"):
        screen = crossed_seed_screen(scores, source)
        if screen.get("material"):
            warnings.append(
                f"crossed-seed screen is material on the {source} "
                "side (A4 conditions): replicate labels carry a "
                "shared seed component, so the planner's R axis "
                "— which prices draws as independent — overstates "
                "what extra draws buy on that side.")
        kurt = float(stats.kurtosis(sides[source]["means"])) \
            if len(sides[source]["means"]) > 3 else 0.0
        if kurt > HEAVY_TAIL_KURTOSIS:
            warnings.append(
                f"the {source} side's unit means have excess "
                f"kurtosis {kurt:.2f} > {HEAVY_TAIL_KURTOSIS:g} "
                "(A9 conditions): the gate does not decide on "
                "detectable tail weight, and the planner's normal "
                "approximation is not validated there; treat the "
                "projections for this pilot as optimistic.")
    ratio = float(np.sqrt(comps["sim"]["tau2"]
                          / comps["real"]["tau2"]))
    theta = float(np.log(ratio))
    designs = []
    for n in n_grid:
        for r in r_grid:
            se = _log_ratio_se(comps, n, r)
            probs = _decisive_probability(theta, se, bounds=bounds,
                                          n_units=n)
            cost = 2.0 * n * (float(cost_per_unit)
                              + r * float(cost_per_draw))
            designs.append({
                "n_units": int(n), "R": int(r),
                "se_log_ratio": se,
                "ci90_width_log": 2.0 * Z90 * se,
                "projected_decisive_probability": probs["decisive"],
                "projected_accept_probability": probs["accept"],
                "projected_refine_probability": probs["refine"],
                "below_floor_A10": probs["below_floor_A10"],
                "total_cost": float(cost),
                "reaches_target": bool(
                    probs["decisive"] >= float(target_decisive)),
            })
    reaching = [d for d in designs if d["reaches_target"]]
    recommended = None
    if reaching:
        best = min(reaching, key=lambda d: (d["total_cost"],
                                            d["n_units"], d["R"]))
        recommended = {"n_units": best["n_units"], "R": best["R"],
                       "total_cost": best["total_cost"],
                       "projected_decisive_probability":
                           best["projected_decisive_probability"],
                       "ci90_width_log": best["ci90_width_log"]}
    pilot = {}
    for source in ("real", "sim"):
        c = comps[source]
        pilot[source] = {
            "n_units": c["n_units"], "R_median": c["R_median"],
            "R_min": c["R_min"], "R_max": c["R_max"],
            "tau2": c["tau2"], "sigma2_per_draw": c["sigma2_per_draw"],
            "seed_share": c["seed_share"],
            "corrected": c["corrected"],
            "n_imputed_cells": c["n_imputed_cells"],
        }
    out = {
        "tool": "spreadgate",
        "stage": "planner",
        "replicate_scope": str(replicate_scope),
        "bounds": [float(bounds[0]), float(bounds[1])],
        "pilot": pilot,
        "pilot_ratio": ratio,
        "pilot_log_ratio": theta,
        "pilot_n_items": n_items,
        "target_decisive_probability": float(target_decisive),
        "cost_model": {
            "cost_per_unit": float(cost_per_unit),
            "cost_per_draw": float(cost_per_draw),
            "note": "total cost counts both sides at the same "
                    "design: 2 * n_units * (cost_per_unit + R * "
                    "cost_per_draw). Defaults (1.0 per unit, 0.1 "
                    "per draw) price a unit at ten draws; set them "
                    "to your own costs before comparing designs."},
        "designs": designs,
        "recommended_design": recommended,
        "warnings": warnings,
        "projection_note": PROJECTION_NOTE,
        "what_this_is_not": "not a verdict: the planner gates "
                            "nothing and emits no accept / refine / "
                            "abstain. Run build_f1_report on the "
                            "collected study for the verdict.",
    }
    return _round(out)


def render_planner_markdown(plan: dict) -> str:
    """Render a planner document as short markdown.

    Every number printed is exactly the (rounded) number in the
    JSON document, as with the report rendering.
    """
    def f(x):
        return str(x)

    lines = [
        "# spreadgate study planner",
        "",
        "## Pilot",
        f"pilot spread ratio (sim/real): {f(plan['pilot_ratio'])}",
        f"replicate scope: {plan['replicate_scope']}",
        f"equivalence bounds: [{f(plan['bounds'][0])}, "
        f"{f(plan['bounds'][1])}]",
    ]
    for side in ("real", "sim"):
        p = plan["pilot"][side]
        lines.append(
            f"{side}: n_units {f(p['n_units'])}, R median "
            f"{f(p['R_median'])}, tau2 {f(p['tau2'])}, per-draw "
            f"noise variance {f(p['sigma2_per_draw'])}, seed share "
            f"{f(p['seed_share'])}")
    lines += [
        "",
        "## Recommended design",
        f"target decisive probability: "
        f"{f(plan['target_decisive_probability'])}",
    ]
    rec = plan["recommended_design"]
    if rec is None:
        lines.append(
            "no design in the grid reaches the target decisive "
            "probability; the cheapest near misses are in the "
            "design table below, and a larger grid (more units, "
            "or more draws where seed noise dominates) is the "
            "next step.")
    else:
        lines += [
            f"collect n_units {f(rec['n_units'])} per side x R "
            f"{f(rec['R'])} draws per unit",
            f"projected decisive probability: "
            f"{f(rec['projected_decisive_probability'])}",
            f"projected 90% CI width (log ratio): "
            f"{f(rec['ci90_width_log'])}",
            f"total cost: {f(rec['total_cost'])}",
        ]
    lines += [
        f"cost model: {f(plan['cost_model']['cost_per_unit'])} per "
        f"unit, {f(plan['cost_model']['cost_per_draw'])} per draw "
        "(both sides at the same design)",
        "",
        "## Candidate designs",
    ]
    for d in plan["designs"]:
        lines.append(
            f"n_units {f(d['n_units'])}, R {f(d['R'])}: projected "
            f"decisive probability "
            f"{f(d['projected_decisive_probability'])} (accept "
            f"{f(d['projected_accept_probability'])}, refine "
            f"{f(d['projected_refine_probability'])}), 90% CI "
            f"width (log) {f(d['ci90_width_log'])}, cost "
            f"{f(d['total_cost'])}")
    lines += ["", plan["projection_note"], "",
              plan["what_this_is_not"]]
    for w in plan["warnings"]:
        lines += ["", f"warning: {w}"]
    return "\n".join(lines) + "\n"
