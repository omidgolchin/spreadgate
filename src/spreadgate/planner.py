"""Study planner: how many units x draws a decisive verdict needs.

The planner answers a design question from a PILOT table (the
standard long-table schema, replicates declared ``seed_only``):
given the pilot's variance components, which candidate designs
(n units per side, R draws per unit) are projected to give the
spread gate a decisive verdict — its 90% interval falling entirely
inside the equivalence bounds (accept) or entirely outside on one
side (refine)?

Widths (analytic): for each side the pilot gives the between-unit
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
+ Var(log tau2_real)) / 4. The projected CI width from this
variance was validated in the v0.2.0 recovery run from
uniform-R pilots (within 5-9% of the realised mean width
against a 12% bar) and remains the planner's width basis;
later rounds measured a uniform-R width 13.3% too narrow
(near_edge, v0.2.2 — the first anti-conservative miss) and
mixed-R widths overstated by about 18-19%, and the planner's
output note says so.

Decisive probability (assurance, since v0.3.0): three rounds
of pricing the decisive probability at ONE pilot-derived
ratio failed their validations the same way — the point
projection (v0.2.0: realised 0.679 and 0.572 against
projected 0.800 and 0.811) and the conservative-centre
projections (v0.2.1/0.2.2: realised 0.06-0.64 against
projections of 0.80-0.90 in the recommending regimes) all
overstate exactly when the pilot is a few SEs off, which is
when a planner matters. The centring approach is replaced,
not patched. For each design the planner now reports
ASSURANCE: the probability of a decisive verdict averaged
over the ratios the pilot cannot rule out. The true log
ratio is drawn from the pilot's sampling distribution,
theta_draw ~ Normal(theta_pilot, se_pilot^2) — theta_pilot
the pilot's estimated log ratio, se_pilot its
influence-function SE (the normal form is chosen over a
parametric bootstrap of the pilot fit because the pilot
estimator's own interval is built on this asymptotic
normality; a bootstrap of the fit would re-derive the same
distribution at far higher cost). Variance components stay
at the pilot fit (the real side as fitted; the sim side's
tau2 is set per draw so the population ratio is
exp(theta_draw), its noise the pilot's fitted noise) —
component uncertainty beyond what the ratio's SE already
aggregates is not averaged, and the output says so. At each
draw, studies are simulated from those components at the
candidate design and read with the shipped gate (the
planner's unit-level gate read, bootstrap interval,
boundary rule, cut regimes and directional decision, as
since v0.2.1); assurance is the decisive share averaged over
draws and studies, and its Monte Carlo SE — the standard
error of the per-draw decisive shares — is reported. Draw
streams are shared across designs (common random numbers
per draw index), so designs are compared on the same drawn
ratios. Studies are generated at the unit level — unit
means and noise terms, the sufficient statistics the gate
itself resamples (for normal draws the unit mean and the
within-unit variance are independent, with the variance a
scaled chi-square, so this generation is exact).

Alongside assurance, each design reports a WRONG-VERDICT
probability under the same averaging: a simulated verdict
is wrong when it is refine and the drawn truth is inside
the band, or accept and the drawn truth is outside it. It
appears next to the assurance in the JSON and the
rendering. Since v0.5.0 (diagnosis and frozen design in
tests/recovery/RESULTS.md) analytic assurance is computed
for every grid design and the shortlist simulated is the
cheapest designs with analytic assurance at least
target - 0.05 and centre target - 0.05, capped at 12 (8 in quick mode), or the
highest-analytic designs when none qualifies; the design
table lists the simulated shortlist. The recommendation is
the cheapest shortlisted design whose simulated assurance
reaches the averaged target (default 0.70) and — when the pilot's
90% interval for the spread ratio crosses an equivalence
bound — whose edge assurance also reaches it (draws
centred at the bound nearer the pilot centre, the pilot
SE unchanged, the same standardised draws; the band-edge
gate of the v0.5.0 addendum, with the warning carried
alongside). The pick is re-priced on independent fresh
draws and studies (50 x 20; quick mode 20 x 10) and the
accept / step-up decision uses that re-price, with
step-ups to the next-cheapest reaching design (at most
3) when re-pricing falls below the target; a pick that
fails every re-price does not count as a recommendation
and is reported like the best design. The reported
assurance and wrong-verdict probability come from a
third independent pricing at the pilot centre, so the
decision and the reported number never share draws. A point-based
normal-approximation decisive probability (the v0.2.0
construction, centred at the pilot's point ratio) is still
reported per design as a labelled comparison column; it
never chooses the recommendation, and it is the only
decisive column in the widths-only fallback (see below).

When no grid design reaches the target (since v0.2.2), the
planner still returns the best design in the grid — the
highest assurance, with its Monte Carlo SE — and a rough
extrapolated (n x R) that would reach the target: the
analytic decisive curve averaged over the same drawn
ratios, calibrated so it reproduces the best in-grid
design's simulated assurance, inverted at the target and
priced on an extended ladder. The status stays "no
recommendation": the best design is a report of what the
grid holds, and the extrapolated design is marked as an
extrapolation everywhere it appears — neither is a
recommendation. Whenever the recommended or best design
sits on the grid edge (the largest n or R in the grid), the
output says so. Designs below the gate's unit floor (A10)
can never be decisive — the gate abstains there — so their
assurance is 0 by construction and they are not simulated.

Two-stage route (the default recommendation presentation
since v0.5.0, with the one-stage design reported alongside
and the two-stage projected width taken at the recommended
combined design): plan_study also returns a stage-1 design
(the recommended — or best — design's R, with stage-1 units
= ceil(0.5 x the design's n) per side, at least the gate's
unit floor). After stage 1 is collected, plan_stage2 refits
on the stage-1 data and sizes stage 2 (additional units at
the re-plan's chosen design); the final verdict uses all
data with the shipped gate. Which refit plan_stage2 applies
is a validation outcome, recorded in VALIDATION.md: the
frozen v0.3.0 rule ships the full refit unless its realised
wrong-verdict rate breaches the wrong-verdict bar where the
one-stage pipeline's does not, or in two or more regimes —
then nuisance-only refitting (components from the stage-1
data, the ratio centre and SE from the original pilot) in
the breaching regimes, and if that also breaches, a fixed
split with no refit at all.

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

import time
import warnings

import numpy as np
import pandas as pd
from scipy import stats

from .contract import Refusal, validate_replicate_scope
from .f1 import (
    BOUNDARY_REL_SE_MAX,
    BOUNDARY_TRUNC_MAX,
    MIN_N_INTERIOR,
    TRUNC_INTERIOR,
    _components,
    _cut_regime,
    _if_se_tau2,
    _point_se_log_tau2,
    _replicate_scores,
    _side_unit_stats,
    crossed_seed_screen,
)
from .gate import DEFAULT_BOUNDS, decide_gate
from .report import FEW_UNITS_FLOOR, HEAVY_TAIL_KURTOSIS, _round

Z90 = float(stats.norm.ppf(0.95))

DEFAULT_N_GRID = (100, 150, 200, 300, 400, 600, 800, 1200,
                  1600, 2400)
DEFAULT_R_GRID = (2, 3, 4, 5, 8, 10, 15, 20, 30)

#: Default assurance simulation shape per design (full
#: mode): this many drawn ratios from the pilot's sampling
#: distribution, with this many simulated studies read at
#: each draw — 200 studies per design in total, as in the
#: earlier rounds. Quick mode lowers both. Either way the
#: counts actually used are printed in the output with the
#: Monte Carlo SEs they buy.
DEFAULT_N_DRAWS = 25
DEFAULT_STUDIES_PER_DRAW = 8
QUICK_N_DRAWS = 10
QUICK_STUDIES_PER_DRAW = 5

#: Analytic pre-screen and independent re-pricing (v0.5.0,
#: frozen in tests/recovery/RESULTS.md, with the addendum's
#: band-edge gate, third independent pricing, and
#: unconfirmed-pick rule). Analytic assurance is computed
#: for every grid design; the shortlist simulated is the
#: cheapest designs whose analytic assurance reaches
#: target - SHORTLIST_SLACK, capped at SHORTLIST_CAP (quick
#: mode: QUICK_SHORTLIST_CAP), or, when none qualifies, the
#: SHORTLIST_FALLBACK designs with the highest analytic
#: assurance. The picked design is then re-priced on
#: independent fresh draws and studies (REPRICE_N_DRAWS x
#: REPRICE_STUDIES_PER_DRAW; quick mode 20 x 10); the
#: accept / step-up decision uses that re-price, stepping
#: up to the next-cheapest reaching design at most
#: MAX_STEP_UPS times, and the reported assurance and
#: wrong-verdict probability come from a third independent
#: pricing at the same shape.
SHORTLIST_CAP = 12
QUICK_SHORTLIST_CAP = 8
SHORTLIST_SLACK = 0.20
SHORTLIST_FALLBACK = 4
REPRICE_N_DRAWS = 1000
REPRICE_STUDIES_PER_DRAW = 1
QUICK_REPRICE_N_DRAWS = 200
QUICK_REPRICE_STUDIES_PER_DRAW = 1

#: v0.6.0 redefinition (validation failed its frozen bars,
#: label experimental): headline averaged-assurance target and
#: auxiliary centre filter. Confirmation on fresh draws must
#: read at least target - CONFIRM_TOLERANCE with pooled
#: screen+confirm at least target.
DEFAULT_AVERAGED_TARGET = 0.70
DEFAULT_CENTRE_TARGET = 0.80
CONFIRM_TOLERANCE = 0.02
MAX_STEP_UPS = 3

#: Bootstrap size for every simulated study's gate read — the
#: shipped gate's own n_boot parameter, set to 500 so a full
#: grid stays interactive; the interval is the shipped
#: construction at that size (its quantile noise at 500
#: replicates is small and, in decisive terms, conservative).
#: The v0.2.1 validation reads its fresh studies with the
#: full shipped read at the default 1000.
_GATE_N_BOOT = 500

#: Cap on the (studies x bootstrap x units) resample arrays, in
#: elements, so a large design's simulation stays in memory.
_SIM_CHUNK_ELEMENTS = 4_000_000

PROJECTION_NOTE = (
    "projection from a pilot, not a verdict. The decisive-"
    "probability projection is ASSURANCE: the probability "
    "of a decisive verdict averaged over the ratios the "
    "pilot cannot rule out. The true log ratio is drawn "
    "from the pilot's sampling distribution (normal, "
    "centred at the pilot's estimated log ratio, with the "
    "pilot's influence-function SE); at each drawn ratio, "
    "studies are simulated from the pilot's fitted variance "
    "components and read with the shipped gate itself (its "
    "bootstrap interval, boundary rule, cut regimes and "
    "directional decision), so the number prices the "
    "pilot's own sampling error and the gate's actual "
    "width. The variance components are held at the pilot "
    "fit — component uncertainty beyond what the ratio's "
    "SE already aggregates is not averaged. Each design "
    "also reports a wrong-verdict probability under the "
    "same averaging: the chance that the gate's verdict is "
    "wrong for the drawn truth (refine when the truth is "
    "inside the bounds, accept when it is outside). "
    "Analytic assurance (the closed-form decisive "
    "probability averaged over the same drawn ratios) is "
    "computed for every grid design, and the shortlist "
    "simulated is the cheapest designs with analytic "
    "averaged assurance at least target - 0.05 and centre "
    "decisive probability at least centre target - 0.05 "
    "(capped at 12; 8 in "
    "quick mode), or the highest-analytic designs when "
    "none qualifies; the design table lists the simulated "
    "shortlist with analytic assurance alongside. The "
    "recommended design is the cheapest shortlisted design "
    "whose simulated averaged assurance reaches the target "
    "and whose centre decisive probability reaches the "
    "centre target. Edge assurance (draws centred at the "
    "bound nearer the pilot centre) is a diagnostic only "
    "and does not block a recommendation. The pick is "
    "confirmed on 1,000 fresh independent draws (200 in "
    "quick mode; confirmed averaged assurance at least "
    "target - 0.02 and pooled screen+confirm at least "
    "target), because the cheapest-over-target pick "
    "priced on its own simulation reads optimistic (the "
    "v0.5.0 diagnosis measured +0.05 to +0.12 of Monte "
    "Carlo noise in the pick across regimes). A re-priced "
    "assurance below the target steps up to the "
    "next-cheapest reaching design and re-prices it, at "
    "most 3 step-ups; a pick that fails every re-price "
    "does not count as a recommendation and is reported "
    "like the best design. The assurance and wrong-verdict "
    "probability reported for the final design come from "
    "a third independent pricing at the pilot centre, "
    "each with its Monte Carlo SE, so the decision and "
    "the reported number never share draws; the edge "
    "assurance is reported alongside as a diagnostic. "
    "The "
    "recommended route is two-stage (stage 1, re-plan "
    "with plan_stage2, verdict on all data), with the "
    "one-stage design reported alongside and the "
    "two-stage projected width taken at the recommended "
    "combined design. When the pilot's 90% interval for "
    "the spread ratio crosses an equivalence bound, the "
    "plan carries a band-edge warning: the truth may sit "
    "near the band edge, assurance averages over ratios "
    "the pilot cannot rule out, and a decisive verdict "
    "may not come at any affordable size. A point-based "
    "normal approximation "
    "centred at the pilot's point ratio is reported for "
    "comparison only: in the v0.2.0 validation it was "
    "optimistic in both regimes (realised decisive rates "
    "0.68 and 0.57 against projected 0.80 and 0.81 at "
    "M = 1000); since v0.6.0 it is the auxiliary centre "
    "filter, never the headline. "
    "The single-ratio projections it and the conservative "
    "centre (v0.2.1/0.2.2) priced designs from overstated "
    "the realised decisive rate whenever the pilot was a "
    "few SEs off; assurance replaces the single centre "
    "with the average over the pilot's own uncertainty. "
    "Read a recommended design as the cheapest design "
    "whose averaged decisive probability reaches the "
    "target — a recommendation can be too big or too "
    "small: v0.2.1's overshot (realised 0.978 at a 0.80 "
    "target, on the largest grid design) and v0.2.2's "
    "undershot in every recommending regime (realised "
    "0.06-0.64 against a 0.75 bar). The projected CI "
    "widths are analytic (influence-function): usually "
    "within about 5-9% of the realised mean width from "
    "uniform-R pilots, but they can miss in both "
    "directions — a uniform-R width in v0.2.2 was 13.3% "
    "too narrow, and mixed-R pilots have overstated "
    "widths by about 18-19% (the planner then promises a "
    "wider interval than the study gets). The pilot's "
    "variance components are themselves estimates, so "
    "every projection inherits the pilot's sampling "
    "uncertainty; a design that projects as decisive can "
    "still abstain. The v0.3.0 validation (fresh pilots, "
    "M = 200 per regime, the whole pipeline run end to "
    "end) found the realised decisive rate within five "
    "points of the reported assurance in three of five "
    "judged regimes (balanced, high seed share, mixed-R); "
    "it fell short in two — opposite_side (realised 0.57 "
    "against 0.83 reported) and pilot_error (0.70 against "
    "0.84) — and near_edge recommended too rarely to be "
    "judged (48 of 200 pilots; realised 0.08 among them, "
    "against 0.83 reported). "
    "Realised wrong-verdict rates were at most 0.005 in "
    "every judged cell, and one-stage projected widths "
    "were within 5% of the realised widths in all six "
    "regimes. Read the assurance figure as calibrated "
    "for balanced pilots and close for high-seed-share "
    "pilots; in mixed-R pilots it passed its bar but ran "
    "about 12 points too cautious (realised 0.961 "
    "against 0.838 reported), so it is conservative "
    "there, not calibrated. Read it as optimistic for "
    "pilots whose estimated ratio sits across the band "
    "from the truth and for small, noisy pilots. The "
    "recommendation is EXPERIMENTAL: the planner failed "
    "2 of the 5 judged setups in that validation, and "
    "the projected interval widths are the more reliable "
    "output. v0.5.0 then recommended almost never (0-12 "
    "per 500 pilots, no judged cells): an 0.80 target on "
    "averaged assurance is near-unreachable at realistic "
    "pilot sizes and the band-edge gate double-counted "
    "the averaging. v0.6.0 (validation failed, still "
    "experimental) redefines the rule: cheapest design "
    "with averaged assurance at least 0.70 (headline: "
    "about 7 in 10 decisive — plan a top-up) and centre "
    "decisive probability at least 0.80 (auxiliary "
    "filter), confirmed on 1,000 fresh draws; edge "
    "assurance is diagnostic only.")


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
    is 0 by construction. This is the point-based projection:
    reported, and (since v0.2.1) never the basis of the
    recommendation.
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


def _conservative_log_ratio(theta: float, se: float,
                            bounds=DEFAULT_BOUNDS,
                            z: float = 0.0) -> float:
    """The conservative end of the pilot's interval for the log ratio.

    theta +- z * se, z at a stated one-sided level, closest
    to the nearest equivalence-band edge. This was the
    centre of the v0.2.1/0.2.2 decisive projection, dropped
    in v0.3.0 when assurance replaced single-centre pricing;
    it remains only as the centre of the frozen v0.3.0
    validation's diagnostic variant (assurance draws centred
    here instead of at the pilot estimate), which earns the
    centring machinery its place back only under the
    criterion written in tests/recovery/RESULTS.md.
    """
    ends = (theta - z * se, theta + z * se)
    edges = (float(np.log(bounds[0])), float(np.log(bounds[1])))
    return float(min(ends, key=lambda e: min(abs(e - edges[0]),
                                             abs(e - edges[1]))))


# ------------------------------------------------------------------
# Simulated gate reads (Fix 2)
#
# A simulated study is generated at the unit level: for each side,
# unit effects are normal with the fitted tau2, the unit mean adds
# independent noise of variance sigma2 / R, and the unit's noise
# term is s^2 / R with s^2 a scaled chi-square on R - 1 degrees of
# freedom (independent of the mean, as normal theory gives). The
# read below then applies the shipped gate's own machinery to
# those sufficient statistics, in the same order
# f1_corrected_spread and build_f1_report apply it: named cut
# regimes, the A1 truncation refusal, the unit bootstrap with
# influence-function standard errors, the boundary rule, the
# bootstrap-t (interior) / percentile regime rule for the
# interval, the A9 kurtosis and A10 floor abstentions, and the
# directional decide_gate. The simulated population carries no
# shared seed component across units, so the crossed-seed screen
# has nothing to find by construction (in the v0.2.0 validation's
# 2000 full-table reads it never fired); bounded/discrete
# detection cannot fire on continuous normal draws.
# ------------------------------------------------------------------

def _gen_frames(rng, c: int, n: int, R: int, tau2: float,
                sigma2: float):
    """Unit means and noise terms for c simulated studies of one side."""
    scale = np.sqrt(tau2)
    if np.ndim(scale):
        scale = np.asarray(scale, dtype=float)[:, None]
    a = rng.normal(0.0, scale, size=(c, n))
    if sigma2 > 0.0:
        means = a + rng.normal(0.0, np.sqrt(sigma2 / R), size=(c, n))
        noise = (sigma2 * rng.chisquare(R - 1, size=(c, n))
                 / (R - 1)) / R
    else:
        means, noise = a, np.zeros((c, n))
    return means, noise


def _bootstrap_frames(rng, means, noise, n_boot: int):
    """Bootstrap tau2 and its IF-SE for every study in a chunk.

    Rows of the resample are (study, bootstrap) pairs; the
    arithmetic is F1's own (_if_se_tau2 operates row-wise on
    exactly these batches in the shipped code).
    """
    c, n = means.shape
    idx = rng.integers(0, n, size=(c * n_boot, n))
    rows = np.repeat(np.arange(c), n_boot)
    mb = means[rows[:, None], idx]
    qb = noise[rows[:, None], idx]
    tau2_b = np.var(mb, axis=1, ddof=1) - qb.mean(axis=1)
    se_b = _if_se_tau2(mb, qb, tau2_b)
    return tau2_b.reshape(c, n_boot), se_b.reshape(c, n_boot)


def _counts_from_idx(idx, n):
    """Counts (B, n) float64 from resample indices (B, n).

    counts[b, i] is the number of times unit i appears in
    row b of ``idx``.
    """
    idx = np.asarray(idx)
    b = idx.shape[0]
    offsets = (np.arange(b, dtype=np.int64) * n)[:, None]
    # bincount over the flattened (row-offset + index) stream:
    # the same counts np.add.at accumulated, at C speed
    # instead of a scattered ufunc add (measured several
    # times faster at the sizes the planner's read uses).
    flat = np.bincount((offsets + idx).ravel(),
                       minlength=b * n)
    return flat.astype(np.float64).reshape(b, n)


def _tau2_se_from_counts(counts, means, noise):
    """Bootstrap tau2 and its IF-SE from a count matrix.

    ``counts`` is (B, n) float64, ``means``/``noise`` are
    (B, n) row-aligned arrays. Algebraically identical to
    the gather computation (var of resampled means, ddof=1,
    minus mean resampled noise, and _if_se_tau2 on the
    resample): with C = counts, m = means, q = noise and
    S1 = C@m, S2 = C@m^2, S3 = C@m^3, S4 = C@m^4,
    Q1 = C@q, Q2 = C@q^2, T11 = C@(m*q), T21 = C@(m^2*q),
    mu = S1/n, V = (S2 - S1^2/n)/(n-1), nu = Q1/n, the
    resampled tau2 is V - nu and sum_j IF_j^2 equals
    sum_i c_i*u_i^2 - (n-2)*V^2, where
    u_i = (m_i - mu)^2 - (q_i - nu) and sum_i c_i*u_i^2
    expands to the count-weighted sums used below.
    Returns (tau2_b, se_b), each (B,).
    """
    counts = np.asarray(counts, dtype=np.float64)
    means = np.asarray(means, dtype=np.float64)
    noise = np.asarray(noise, dtype=np.float64)
    b, n = counts.shape
    sums = np.empty((b, 8), dtype=np.float64)
    # Group contiguous rows sharing the same (means, noise)
    # row -- in the fast path each study's row is repeated
    # n_boot times -- so each group needs one (n x 8)
    # feature matrix and one matmul counts @ F. If almost
    # every row is distinct, fall back to the same sums
    # computed directly (still one feature build per row
    # group is wasteful there).
    if b == 1:
        starts = np.array([0])
        ends = np.array([1])
    else:
        changed = np.any(means[1:] != means[:-1], axis=1) \
            | np.any(noise[1:] != noise[:-1], axis=1)
        starts = np.flatnonzero(
            np.concatenate(([True], changed)))
        ends = np.append(starts[1:], b)
    if len(starts) > 128 and len(starts) > b // 4:
        m = means
        q = noise
        m2 = m * m
        sums[:, 0] = np.sum(counts * m, axis=1)
        sums[:, 1] = np.sum(counts * m2, axis=1)
        sums[:, 2] = np.sum(counts * (m2 * m), axis=1)
        sums[:, 3] = np.sum(counts * (m2 * m2), axis=1)
        sums[:, 4] = np.sum(counts * q, axis=1)
        sums[:, 5] = np.sum(counts * (q * q), axis=1)
        sums[:, 6] = np.sum(counts * (m * q), axis=1)
        sums[:, 7] = np.sum(counts * (m2 * q), axis=1)
    else:
        for s, e in zip(starts, ends):
            m = means[s]
            q = noise[s]
            m2 = m * m
            feats = np.empty((n, 8), dtype=np.float64)
            feats[:, 0] = m
            feats[:, 1] = m2
            feats[:, 2] = m2 * m
            feats[:, 3] = m2 * m2
            feats[:, 4] = q
            feats[:, 5] = q * q
            feats[:, 6] = m * q
            feats[:, 7] = m2 * q
            # counts @ feats, via einsum: the skinny
            # (B x n) @ (n x 8) product is memory-bound, and
            # einsum's single-threaded loop avoids the BLAS
            # thread pool, whose spinning threads throttle
            # the surrounding numpy work on CPU-quota hosts
            # (measured: multi-threaded gemm made the full
            # simulated read slower than the gather path at
            # n >= 600 on a 1.5-CPU box, single-threaded it
            # is several times faster).
            sums[s:e] = np.einsum("bn,nk->bk", counts[s:e],
                                  feats)
    s1 = sums[:, 0]
    s2 = sums[:, 1]
    s3 = sums[:, 2]
    s4 = sums[:, 3]
    q1 = sums[:, 4]
    q2 = sums[:, 5]
    t11 = sums[:, 6]
    t21 = sums[:, 7]
    nf = float(n)
    mu = s1 / nf
    var_star = (s2 - s1 * s1 / nf) / (nf - 1.0)
    nu = q1 / nf
    tau2_b = var_star - nu
    sum_u2 = (s4 - 4.0 * mu * s3 + 6.0 * mu * mu * s2
              - 3.0 * nf * mu ** 4) \
        - 2.0 * ((t21 - 2.0 * mu * t11 + mu * mu * q1)
                 - nu * (s2 - nf * mu * mu)) \
        + (q2 - nf * nu * nu)
    sum_if2 = sum_u2 - (nf - 2.0) * var_star * var_star
    np.maximum(sum_if2, 0.0, out=sum_if2)
    se_b = np.sqrt(sum_if2) / nf
    return tau2_b, se_b


def _bootstrap_frames_fast(rng, means, noise, n_boot: int):
    """Fast equivalent of _bootstrap_frames via counts.

    The resample counts are multinomial(n, uniform) by
    construction: they are the counts of iid uniform
    resample indices (drawn with rng.integers and counted
    with _counts_from_idx), which is exactly that
    multinomial's distribution -- and far faster than
    Generator.multinomial at large n, whose sequential
    binomials over n categories measured slower than the
    gather path itself at n >= 600. tau2 / IF-SE are then
    computed via _tau2_se_from_counts, with means/noise
    repeated row-wise to align with the counts.
    Returns (tau2_b, se_b), each reshaped (c, n_boot).

    The work is blocked over studies so the transient
    index/count arrays stay cache-sized (an unblocked call
    at c=20 studies, n_boot=500, n=1500 materialises
    several ~120 MB arrays at once). Blocking changes
    nothing numerically: the generator's output stream is
    a fixed sequence however it is split into draw calls,
    so the resamples are the same ones the unblocked call
    draws, and each study's rows are computed from its own
    counts exactly as before.
    """
    c, n = means.shape
    tau2_b = np.empty((c, n_boot), dtype=np.float64)
    se_b = np.empty((c, n_boot), dtype=np.float64)
    block = max(1, int(2_000_000 // max(1, n_boot * n)))
    for s in range(0, c, block):
        e = min(c, s + block)
        idx = rng.integers(0, n, size=((e - s) * n_boot, n))
        counts = _counts_from_idx(idx, n)
        means_rep = np.repeat(means[s:e], n_boot, axis=0)
        noise_rep = np.repeat(noise[s:e], n_boot, axis=0)
        t_b, s_b = _tau2_se_from_counts(counts, means_rep,
                                        noise_rep)
        tau2_b[s:e] = t_b.reshape(e - s, n_boot)
        se_b[s:e] = s_b.reshape(e - s, n_boot)
    return tau2_b, se_b


def _gate_read_frames(frames: dict, R: int, rng,
                      bounds=DEFAULT_BOUNDS, boot_fn=None) -> list:
    """Read a chunk of simulated studies with the shipped gate.

    ``frames`` maps "real"/"sim" to (means, noise) arrays of
    shape (c, n). Returns the verdict word per study:
    "accept" / "refine" / "abstain" / "refused".
    """
    sides = ("real", "sim")
    stats_by_side = {}
    refused = None
    for source in sides:
        means, noise = frames[source]
        tau2_hat = np.var(means, axis=1, ddof=1) - noise.mean(axis=1)
        uncorr = np.var(means, axis=1, ddof=1)
        mean_noise = noise.mean(axis=1)
        se_tau2 = _if_se_tau2(means, noise, tau2_hat)
        stats_by_side[source] = {
            "means": means, "noise": noise, "tau2": tau2_hat,
            "uncorrected": uncorr, "mean_noise": mean_noise,
            "se_tau2": se_tau2,
            "rel_se": np.where(tau2_hat > 0,
                               se_tau2 / np.where(tau2_hat > 0,
                                                  tau2_hat, 1.0),
                               np.inf),
            "kurtosis": stats.kurtosis(means, axis=1),
        }
        if refused is None:
            refused = np.zeros(len(tau2_hat), dtype=bool)
        # A1: a corrected side's tau2 truncates at 0.
        refused |= tau2_hat <= 0
    # Named cut regimes (the r2_at_high_seed_share rule is the
    # only one that can fire on continuous normal draws; the
    # bounded/discrete detection cannot).
    for i in range(len(refused)):
        if refused[i]:
            continue
        comps = {}
        for source in sides:
            st = stats_by_side[source]
            comps[source] = {
                "corrected": True,
                "R_median": float(R),
                "seed_share": (float(st["mean_noise"][i]
                                     / st["uncorrected"][i])
                               if st["uncorrected"][i] > 0 else 0.0)}
        if _cut_regime(comps["real"], comps["sim"], {}, {}) \
                is not None:
            refused[i] = True
    if boot_fn is None:
        boot_fn = _bootstrap_frames_fast
    boot, boot_se = {}, {}
    for source in sides:
        boot[source], boot_se[source] = boot_fn(
            rng, frames[source][0], frames[source][1], _GATE_N_BOOT)
    trunc = {s: np.mean(boot[s] <= 0, axis=1) for s in sides}
    valid = (boot["real"] > 0) & (boot["sim"] > 0)
    refused |= valid.sum(axis=1) < 50
    # Boundary rule (named regime "tau2_near_zero"): a corrected
    # side at or below its seed-noise floor refuses when its own
    # precision does not resolve the boundary.
    for source in sides:
        st = stats_by_side[source]
        in_zone = (st["mean_noise"] > 0) \
            & (st["tau2"] <= st["mean_noise"])
        unresolved = in_zone & ((trunc[source] > BOUNDARY_TRUNC_MAX)
                                | (st["rel_se"] > BOUNDARY_REL_SE_MAX))
        refused |= unresolved
    with np.errstate(divide="ignore", invalid="ignore"):
        point_log = 0.5 * (np.log(stats_by_side["sim"]["tau2"])
                           - np.log(stats_by_side["real"]["tau2"]))
    with np.errstate(divide="ignore", invalid="ignore"):
        blog = 0.5 * (np.log(np.where(boot["sim"] > 0, boot["sim"],
                                      np.nan))
                      - np.log(np.where(boot["real"] > 0,
                                        boot["real"], np.nan)))
        se_star = 0.5 * np.sqrt(
            (boot_se["sim"] / boot["sim"]) ** 2
            + (boot_se["real"] / boot["real"]) ** 2)
        t_star = (blog - point_log[:, None]) / se_star
    t_valid = np.isfinite(t_star) & valid
    blog_masked = np.where(valid, blog, np.nan)
    t_masked = np.where(t_valid, t_star, np.nan)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)
        t_q = np.nanpercentile(t_masked, [5, 95], axis=1)
        p_q = np.nanpercentile(blog_masked, [5, 95], axis=1)
    se_point = 0.5 * np.sqrt(sum(
        (stats_by_side[s]["se_tau2"]
         / np.where(stats_by_side[s]["tau2"] > 0,
                    stats_by_side[s]["tau2"], np.nan)) ** 2
        for s in sides))
    n_units = frames["real"][0].shape[1]
    interior = (n_units >= MIN_N_INTERIOR) & (
        np.maximum(trunc["real"], trunc["sim"]) <= TRUNC_INTERIOR)
    t_ok = interior & (t_valid.sum(axis=1) >= 100) \
        & np.isfinite(se_point) & (se_point > 0)
    ci_lo = np.where(t_ok, point_log - t_q[1] * se_point, p_q[0])
    ci_hi = np.where(t_ok, point_log - t_q[0] * se_point, p_q[1])
    kurt_max = np.maximum(stats_by_side["real"]["kurtosis"],
                          stats_by_side["sim"]["kurtosis"])
    verdicts = []
    for i in range(len(refused)):
        if refused[i]:
            verdicts.append("refused")
        elif kurt_max[i] > HEAVY_TAIL_KURTOSIS:
            verdicts.append("abstain")
        elif n_units < FEW_UNITS_FLOOR:
            verdicts.append("abstain")
        else:
            dec = decide_gate(float(np.exp(point_log[i])),
                              [float(ci_lo[i]), float(ci_hi[i])],
                              bounds=bounds, real_corrected=True,
                              sim_corrected=True)
            verdicts.append(dec["verdict"])
    return verdicts


def _simulated_decisive(rng, n_units: int, R: int, gen: dict,
                        n_sim: int, bounds=DEFAULT_BOUNDS) -> dict:
    """Simulate n_sim studies at one design and count gate verdicts.

    ``gen`` maps "real"/"sim" to (tau2, sigma2) generation
    parameters — the pilot's fitted components, with the sim
    side's tau2 set so the population ratio is the ratio the
    caller is pricing (a drawn ratio, under assurance).
    Studies are read in chunks sized to keep the resample
    arrays in memory.
    """
    counts = {"accept": 0, "refine": 0, "abstain": 0, "refused": 0}
    chunk = max(1, _SIM_CHUNK_ELEMENTS // (_GATE_N_BOOT * n_units))
    done = 0
    while done < n_sim:
        c = min(chunk, n_sim - done)
        frames = {s: _gen_frames(rng, c, n_units, R, *gen[s])
                  for s in ("real", "sim")}
        for verdict in _gate_read_frames(frames, R, rng,
                                         bounds=bounds):
            counts[verdict] += 1
        done += c
    decisive = counts["accept"] + counts["refine"]
    p = decisive / n_sim
    return {"accept": counts["accept"] / n_sim,
            "refine": counts["refine"] / n_sim,
            "decisive": p,
            "mc_se": float(np.sqrt(p * (1.0 - p) / n_sim)),
            "counts": counts,
            "n_simulated": int(n_sim)}


def _assurance_simulation(rng, n_units: int, R: int,
                          comps: dict, thetas: np.ndarray,
                          studies_per_draw: int,
                          bounds=DEFAULT_BOUNDS) -> dict:
    """Assurance and wrong-verdict probability at one design.

    ``thetas`` are the drawn log ratios (shared across
    designs — common random numbers per draw index). At each
    drawn ratio the sim side's tau2 is set so the population
    ratio is exp(theta_draw) against the fitted real side;
    both sides' per-draw noise stays at the pilot fit.
    ``studies_per_draw`` studies are simulated and read with
    the shipped gate at that population. A simulated verdict
    is wrong when it is refine and the drawn truth is inside
    the band, or accept and the drawn truth is outside it.

    Returns the decisive share averaged over draws and
    studies (the assurance), the wrong-verdict share, the
    averaged accept/refine shares, and Monte Carlo SEs taken
    across the per-draw shares (the standard error of the
    draw-level mean, which prices both simulation levels).
    """
    tau2_real = comps["real"]["tau2"]
    gen_real = (tau2_real, comps["real"]["sigma2_per_draw"])
    lo_b, hi_b = float(bounds[0]), float(bounds[1])
    d_shares, w_shares, a_shares, r_shares = [], [], [], []
    total = 0
    if int(studies_per_draw) == 1:
        # Batched confirmation pricing: one study per drawn
        # ratio, generated and gate-read in chunks (same
        # distribution as the per-draw loop below).
        chunk = max(1, _SIM_CHUNK_ELEMENTS
                    // (_GATE_N_BOOT * n_units))
        for start in range(0, len(thetas), chunk):
            batch = np.asarray(thetas[start:start + chunk],
                               dtype=float)
            c = len(batch)
            frames = {
                "real": _gen_frames(
                    rng, c, n_units, R, *gen_real),
                "sim": _gen_frames(
                    rng, c, n_units, R,
                    tau2_real * np.exp(batch) ** 2,
                    comps["sim"]["sigma2_per_draw"])}
            for theta_draw, verdict in zip(
                    batch,
                    _gate_read_frames(frames, R, rng,
                                      bounds=bounds)):
                ratio_draw = float(np.exp(theta_draw))
                inside = lo_b <= ratio_draw <= hi_b
                d_shares.append(
                    1.0 if verdict in ("accept", "refine")
                    else 0.0)
                w_shares.append(
                    1.0 if (verdict == "refine" and inside)
                    or (verdict == "accept" and not inside)
                    else 0.0)
                a_shares.append(
                    1.0 if verdict == "accept" else 0.0)
                r_shares.append(
                    1.0 if verdict == "refine" else 0.0)
                total += 1
        thetas = []
    for theta_draw in thetas:
        ratio_draw = float(np.exp(theta_draw))
        gen = {"real": gen_real,
               "sim": (tau2_real * ratio_draw ** 2,
                       comps["sim"]["sigma2_per_draw"])}
        res = _simulated_decisive(rng, n_units, R, gen,
                                  int(studies_per_draw),
                                  bounds=bounds)
        inside = lo_b <= ratio_draw <= hi_b
        wrong = res["refine"] if inside else res["accept"]
        d_shares.append(res["decisive"])
        w_shares.append(wrong)
        a_shares.append(res["accept"])
        r_shares.append(res["refine"])
        total += res["n_simulated"]
    k = len(d_shares)

    def _mean_se(shares):
        arr = np.asarray(shares, dtype=float)
        mean = float(np.mean(arr))
        se = float(np.std(arr, ddof=1) / np.sqrt(k)) if k > 1 \
            else 0.0
        return mean, se

    assurance, assurance_se = _mean_se(d_shares)
    wrong_p, wrong_se = _mean_se(w_shares)
    return {"assurance": assurance,
            "assurance_mc_se": assurance_se,
            "wrong_verdict_probability": wrong_p,
            "wrong_verdict_probability_mc_se": wrong_se,
            "accept": float(np.mean(a_shares)),
            "refine": float(np.mean(r_shares)),
            "n_simulated": int(total)}


# ------------------------------------------------------------------
# Extrapolation beyond the grid (v0.2.2; assurance form v0.3.0)
#
# When no grid design reaches the target, the planner reports
# a rough size that would: the analytic decisive curve
# averaged over the same drawn ratios the assurance
# simulation used (the closed form of _decisive_probability
# at each drawn ratio, averaged), calibrated to the
# simulation at the best in-grid design and inverted at the
# target. The calibration finds the SE at which the analytic
# assurance curve reproduces the best design's simulated
# assurance; the ratio of that SE to the best design's
# analytic SE is the factor by which the shipped gate's
# decisiveness lags (or leads) the analytic curve under
# this pilot's draw distribution, and it is carried to the
# target unchanged. The required SE is then priced on an
# extended ladder of (n, R) under the caller's cost model.
# Every step is an approximation stacked on the one before,
# so the result is labelled an extrapolation wherever it
# appears and is never the recommendation.
# ------------------------------------------------------------------

_EXTRAPOLATION_R_LADDER = (2, 3, 4, 5, 8, 10, 15, 20, 30, 40,
                           60)
_EXTRAPOLATION_N_CAP = 100_000


def _analytic_assurance(thetas: np.ndarray, se: float,
                        bounds=DEFAULT_BOUNDS) -> float:
    """Analytic decisive probability averaged over drawn ratios."""
    return float(np.mean([
        _decisive_probability(float(t), se, bounds=bounds)["decisive"]
        for t in thetas]))


def _se_for_assurance(thetas: np.ndarray, p: float,
                      se_ref: float,
                      bounds=DEFAULT_BOUNDS) -> float | None:
    """SE at which the analytic assurance curve crosses p.

    Scans a log ladder of SEs around se_ref for the first
    crossing of p from above (on the branch that matters for
    planning, the decisive probability falls as the SE
    grows) and refines the crossing with brentq. None when
    the ladder shows no crossing — the analytic curve's
    decisive probability never falls to p (it bottoms out
    near 0.10 at very large SEs), or never reaches p (draws
    sitting on a band edge reach only about 0.5 however
    tight the interval).
    """
    from scipy.optimize import brentq

    mults = np.exp(np.linspace(np.log(0.02), np.log(60.0),
                               240))
    ses = se_ref * mults
    vals = [_analytic_assurance(thetas, float(s), bounds)
            for s in ses]
    for i in range(len(ses) - 1):
        if vals[i] >= p > vals[i + 1]:
            return float(brentq(
                lambda s: _analytic_assurance(thetas, s,
                                              bounds) - p,
                ses[i], ses[i + 1], xtol=1e-12))
    return None


def _extrapolated_design(comps: dict, best: dict,
                         thetas: np.ndarray,
                         target: float,
                         cost_per_unit: float,
                         cost_per_draw: float,
                         bounds=DEFAULT_BOUNDS) -> dict | None:
    """Rough (n, R) beyond the grid that would reach the target.

    ``best`` is the best in-grid design dict. Returns the
    extrapolated design dict, or None when the target cannot
    be priced from this pilot's draw distribution (no
    analytic crossing at the target, or the size needed
    passes the ladder cap). The construction is described in
    the section comment above; the returned dict is marked
    as an extrapolation in its fields and its basis.
    """
    se_best = float(best["se_log_ratio"])
    n_simulated = int(best["n_simulated_studies"])
    if n_simulated <= 0 or se_best <= 0:
        return None
    # A simulated read of exactly 0 in n_simulated studies is
    # priced at the half-count 0.5 / n_simulated, the standard
    # continuity read; the calibration below is rough either
    # way and says so.
    p_read = max(float(best["assurance"]),
                 0.5 / n_simulated)
    se_eff = _se_for_assurance(thetas, p_read, se_best, bounds)
    se_tgt = _se_for_assurance(thetas, float(target), se_best,
                               bounds)
    if se_tgt is None:
        return None
    if se_eff is None:
        # The simulated read sits below the analytic curve's
        # floor, so no calibration factor exists; price the
        # target off the uncalibrated curve and say so.
        se_needed = se_tgt
        calibrated = False
    else:
        se_needed = se_tgt * se_best / se_eff
        calibrated = True
    candidates = []
    for r in _EXTRAPOLATION_R_LADDER:
        se_at_1 = _log_ratio_se(comps, 1, r)
        if se_at_1 <= 0:
            continue
        n_needed = int(np.ceil((se_at_1 / se_needed) ** 2))
        n_needed = max(n_needed, FEW_UNITS_FLOOR)
        if n_needed > _EXTRAPOLATION_N_CAP:
            continue
        cost = 2.0 * n_needed * (float(cost_per_unit)
                                 + r * float(cost_per_draw))
        candidates.append((cost, n_needed, r))
    if not candidates:
        return None
    cost, n_x, r_x = min(candidates)
    basis = (
        "extrapolation: the analytic decisive curve averaged "
        "over the assurance draws, "
        + ("calibrated so it reproduces the best in-grid "
           "design's simulated assurance, "
           if calibrated else
           "uncalibrated (the best in-grid design's simulated "
           "read sits below the analytic curve's floor), ")
        + "inverted at the target decisive probability and "
          "priced on an extended ladder under the cost model. "
          "Rough by construction — an extrapolation, not a "
          "recommendation.")
    return {"n_units": int(n_x), "R": int(r_x),
            "total_cost": float(cost),
            "extrapolation": True,
            "target_decisive_probability": float(target),
            "basis": basis}


def _pilot_fit(df: pd.DataFrame, replicate_scope):
    """Fit the planner's components on a pilot (or stage-1) table.

    Returns (sides, comps, n_items, warnings). Refusals are
    F1's vocabulary, exactly as plan_study has always applied
    them: A8 for the scope contract, A5 when the table cannot
    support the components (an empty side, no replicates on
    the sim side, no positive spread, a bad schema), A1 when
    a corrected side's tau2 truncates at 0, A10 when the
    smaller side is below the gate's unit floor.
    """
    has_config = "config" in df.columns
    has_replicates = "replicate" in df.columns
    validate_replicate_scope(replicate_scope,
                             has_config=has_config,
                             has_replicates=has_replicates)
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
    return sides, comps, n_items, warnings


def _pilot_log_ratio(sides: dict, comps: dict):
    """The fitted log ratio and its influence-function SE."""
    ratio = float(np.sqrt(comps["sim"]["tau2"]
                          / comps["real"]["tau2"]))
    theta = float(np.log(ratio))
    se_pilot = 0.5 * float(np.sqrt(
        _point_se_log_tau2(sides["real"]) ** 2
        + _point_se_log_tau2(sides["sim"]) ** 2))
    return ratio, theta, se_pilot


def _pilot_block(comps: dict) -> dict:
    pilot = {}
    for source in ("real", "sim"):
        c = comps[source]
        pilot[source] = {
            "n_units": c["n_units"], "R_median": c["R_median"],
            "R_min": c["R_min"], "R_max": c["R_max"],
            "tau2": c["tau2"],
            "sigma2_per_draw": c["sigma2_per_draw"],
            "seed_share": c["seed_share"],
            "corrected": c["corrected"],
            "n_imputed_cells": c["n_imputed_cells"],
        }
    return pilot


def _band_edge_warning(theta: float, se: float,
                       bounds=DEFAULT_BOUNDS) -> dict | None:
    """Band-edge warning when the pilot interval crosses a bound.

    The pilot's 90% interval for the spread ratio is
    exp(theta +- Z90 * se). When it crosses either equivalence
    bound, the truth may sit near the band edge, where
    assurance averaging and a decisive verdict at one fixed
    truth can come apart (the v0.5.0 diagnosis, recorded in
    tests/recovery/RESULTS.md); the plan carries the warning
    in its dict and rendering. Returns None when the interval
    crosses neither bound.
    """
    lo = float(np.exp(theta - Z90 * se))
    hi = float(np.exp(theta + Z90 * se))
    crossed = [float(b) for b in bounds if lo < float(b) < hi]
    if not crossed:
        return None
    return {
        "pilot_ratio_ci90": [lo, hi],
        "bounds": [float(bounds[0]), float(bounds[1])],
        "crossed_bounds": crossed,
        "message": "band-edge warning: the pilot's 90% "
                   "interval for the spread ratio crosses an "
                   "equivalence bound, so the truth may sit "
                   "near the band edge; assurance averages "
                   "over ratios the pilot cannot rule out, "
                   "and a decisive verdict may not come at "
                   "any affordable size."}


def _band_edge_gate(centre: float, se: float,
                    bounds=DEFAULT_BOUNDS) -> dict:
    """Band-edge gate state for a pilot centre/SE (addendum A2).

    The gate triggers exactly when the pilot's 90% interval
    for the spread ratio crosses an equivalence bound — the
    same condition as the band-edge warning, computed from
    the same centre and SE the warning uses. When triggered,
    the gate bound is the bound nearer the centre on the log
    scale: edge assurance prices draws centred there, the
    pilot SE unchanged.
    """
    warning = _band_edge_warning(centre, se, bounds=bounds)
    if warning is None:
        return {"triggered": False, "bound": None,
                "crossed_bounds": []}
    log_bounds = [float(np.log(bounds[0])),
                  float(np.log(bounds[1]))]
    nearer = min(range(2),
                 key=lambda i: abs(log_bounds[i] - centre))
    return {"triggered": True,
            "bound": float(bounds[nearer]),
            "bound_log_ratio": log_bounds[nearer],
            "crossed_bounds": warning["crossed_bounds"]}


def _design_table(comps: dict, theta_point: float,
                  draw_centre: float, draw_se: float, *,
                  bounds, target_decisive: float,
                  centre_target: float = DEFAULT_CENTRE_TARGET,
                  cost_per_unit: float, cost_per_draw: float,
                  n_grid, r_grid, n_draws: int,
                  studies_per_draw: int, rng,
                  shortlist_cap: int = SHORTLIST_CAP,
                  reprice_n_draws: int = REPRICE_N_DRAWS,
                  reprice_studies_per_draw: int
                  = REPRICE_STUDIES_PER_DRAW,
                  gate_centre: float | None = None,
                  gate_se: float | None = None) -> dict:
    """The candidate-design table under the assurance construction.

    Draws the log-ratio draws once (shared across designs —
    common random numbers per draw index). Analytic assurance
    (the closed-form decisive probability averaged over the
    same drawn ratios) is computed for every grid design, and
    the shortlist — the cheapest designs with analytic
    assurance at least target - SHORTLIST_SLACK, capped at
    ``shortlist_cap``, or the SHORTLIST_FALLBACK designs with
    the highest analytic assurance when none qualifies — is
    simulated. The design table lists the simulated
    shortlist, each design with its analytic assurance
    alongside the simulated values. Designs below the gate's
    unit floor are never shortlisted: their assurance is 0 by
    construction.

    Band-edge gate (v0.5.0 addendum A2): when the pilot's 90%
    interval for the spread ratio crosses an equivalence
    bound — computed from ``gate_centre`` / ``gate_se``, the
    centre and SE the band-edge warning uses, defaulting to
    the draw centre and SE — each shortlisted design also
    gets an edge assurance: the assurance construction with
    draws centred at the bound nearer the centre (log
    scale), the pilot SE unchanged, the same standardised
    draws as the pick simulation, priced at the
    pick-simulation shape. A design may be recommended only
    if its pick-simulation assurance reaches the target and,
    when the gate triggers, its edge assurance also reaches
    it; the pick is the cheapest shortlisted design passing
    both. If none passes both there is no recommendation and
    the best design is reported with its edge assurance as
    information.

    The picked design is re-priced on independent fresh draws
    and studies, and the accept / step-up decision uses that
    re-price: a re-priced assurance below the target steps
    up to the next-cheapest design passing the pick (and
    gate), at most MAX_STEP_UPS step-ups. A pick that fails
    every re-price does not count as a recommendation
    (addendum C): it is reported like the best design, with
    ``unconfirmed_pick`` set. The assurance and
    wrong-verdict numbers reported for the final design —
    recommended, best, or unconfirmed pick — come from a
    further, third independent pricing on new draws and
    studies at the re-pricing shape (addendum B), so the
    decision and the reported number never share draws; the
    re-price values stay in the dict alongside. Returns the
    designs, the recommendation / best / extrapolated
    blocks, the drawn ratios, the pre-screen counts, the
    band-edge gate state, and the simulation runtime.
    """
    thetas = float(draw_centre) + float(draw_se) \
        * rng.standard_normal(int(n_draws))
    gate = _band_edge_gate(
        float(draw_centre) if gate_centre is None
        else float(gate_centre),
        float(draw_se) if gate_se is None else float(gate_se),
        bounds=bounds)
    edge_thetas = None
    if gate["triggered"]:
        # Same standardised draws as the pick simulation,
        # re-centred at the nearer bound, pilot SE unchanged.
        if float(draw_se) > 0:
            standardised = (thetas - float(draw_centre)) \
                / float(draw_se)
        else:
            standardised = np.zeros_like(thetas)
        edge_thetas = gate["bound_log_ratio"] \
            + float(draw_se) * standardised
    max_n, max_r = n_grid[-1], r_grid[-1]
    candidates = []
    for n in n_grid:
        for r in r_grid:
            se = _log_ratio_se(comps, n, r)
            probs = _decisive_probability(theta_point, se,
                                          bounds=bounds,
                                          n_units=n)
            cost = 2.0 * n * (float(cost_per_unit)
                              + r * float(cost_per_draw))
            analytic = 0.0 if probs["below_floor_A10"] else \
                _analytic_assurance(thetas, se, bounds)
            candidates.append({
                "n_units": int(n), "R": int(r),
                "se_log_ratio": se,
                "ci90_width_log": 2.0 * Z90 * se,
                "analytic_assurance": float(analytic),
                "projected_decisive_probability_point_based":
                    probs["decisive"],
                "projected_accept_probability_point_based":
                    probs["accept"],
                "projected_refine_probability_point_based":
                    probs["refine"],
                "below_floor_A10": probs["below_floor_A10"],
                "on_grid_edge": bool(n == max_n or r == max_r),
                "total_cost": float(cost),
            })
    eligible = [c for c in candidates
                if not c["below_floor_A10"]]
    qualifying = [c for c in eligible
                  if c["analytic_assurance"]
                  >= float(target_decisive) - 0.05
                  and c["projected_decisive_probability_point_based"]
                  >= float(centre_target) - 0.05]
    if qualifying:
        shortlist = sorted(
            qualifying,
            key=lambda c: (c["total_cost"], c["n_units"],
                           c["R"]))[:int(shortlist_cap)]
    else:
        shortlist = sorted(
            eligible,
            key=lambda c: (-c["analytic_assurance"],
                           c["total_cost"], c["n_units"],
                           c["R"]))[:SHORTLIST_FALLBACK]
    shortlisted = {(c["n_units"], c["R"]) for c in shortlist}
    sim_seconds = 0.0
    designs = []
    for cand in candidates:
        if (cand["n_units"], cand["R"]) not in shortlisted:
            continue
        t0 = time.perf_counter()
        sim = _assurance_simulation(
            rng, cand["n_units"], cand["R"], comps, thetas,
            int(studies_per_draw), bounds=bounds)
        sim_seconds += time.perf_counter() - t0
        edge = None
        if edge_thetas is not None:
            t0 = time.perf_counter()
            edge = _assurance_simulation(
                rng, cand["n_units"], cand["R"], comps,
                edge_thetas, int(studies_per_draw),
                bounds=bounds)
            sim_seconds += time.perf_counter() - t0
        reaches = bool(sim["assurance"]
                       >= float(target_decisive))
        centre_reaches = bool(
            cand["projected_decisive_probability_point_based"]
            >= float(centre_target))
        gate_passed = (None if edge is None else bool(
            edge["assurance"] >= float(target_decisive)))
        designs.append({
            **cand,
            "assurance": sim["assurance"],
            "assurance_mc_se": sim["assurance_mc_se"],
            "wrong_verdict_probability":
                sim["wrong_verdict_probability"],
            "wrong_verdict_probability_mc_se":
                sim["wrong_verdict_probability_mc_se"],
            "projected_accept_probability": sim["accept"],
            "projected_refine_probability": sim["refine"],
            "n_simulated_studies": sim["n_simulated"],
            "edge_assurance": (edge["assurance"]
                               if edge is not None else None),
            "edge_assurance_mc_se":
                (edge["assurance_mc_se"]
                 if edge is not None else None),
            "band_edge_gate_passed": gate_passed,
            "reaches_target": reaches,
            "centre_decisive_probability":
                cand["projected_decisive_probability_point_based"],
            "centre_reaches_target": centre_reaches,
            "eligible_for_recommendation": bool(
                reaches and centre_reaches),
        })

    def _fresh_pricing(design):
        """Price one design on independent fresh draws/studies."""
        nonlocal sim_seconds
        fresh = float(draw_centre) + float(draw_se) \
            * rng.standard_normal(int(reprice_n_draws))
        t0 = time.perf_counter()
        sim = _assurance_simulation(
            rng, design["n_units"], design["R"], comps, fresh,
            int(reprice_studies_per_draw), bounds=bounds)
        sim_seconds += time.perf_counter() - t0
        return sim

    def _reprice_block(sim):
        return {"n_draws": int(reprice_n_draws),
                "studies_per_draw":
                    int(reprice_studies_per_draw),
                "n_simulated_studies": sim["n_simulated"],
                "assurance": sim["assurance"],
                "assurance_mc_se": sim["assurance_mc_se"],
                "wrong_verdict_probability":
                    sim["wrong_verdict_probability"],
                "wrong_verdict_probability_mc_se":
                    sim["wrong_verdict_probability_mc_se"],
                "basis": "independent re-pricing: fresh drawn "
                         "ratios and fresh simulated studies, "
                         "independent of the pick simulation; "
                         "the accept / step-up decision uses "
                         "this re-price"}

    def _reported_block(sim):
        return {"n_draws": int(reprice_n_draws),
                "studies_per_draw":
                    int(reprice_studies_per_draw),
                "n_simulated_studies": sim["n_simulated"],
                "basis": "third independent pricing: fresh "
                         "drawn ratios and fresh simulated "
                         "studies, independent of both the "
                         "pick simulation and the re-pricing "
                         "that decided acceptance; the "
                         "reported assurance and wrong-verdict "
                         "probability are these values, so the "
                         "decision and the reported number "
                         "never share draws"}

    def _gate_fields(design):
        return {
            "edge_assurance": design["edge_assurance"],
            "edge_assurance_mc_se":
                design["edge_assurance_mc_se"],
            "band_edge_gate": {
                "triggered": gate["triggered"],
                "bound": gate["bound"],
                "crossed_bounds": gate["crossed_bounds"],
                "edge_assurance": design["edge_assurance"],
                "edge_assurance_mc_se":
                    design["edge_assurance_mc_se"],
                "passed": design["band_edge_gate_passed"],
                "basis": (
                    "band-edge diagnostic (v0.6.0: not a "
                    "gate): the pilot's 90% interval crosses "
                    "an equivalence bound; edge assurance "
                    "prices draws centred at the bound "
                    "nearer the pilot centre, pilot SE "
                    "unchanged, and is reported as a warning "
                    "value only — it does not block a "
                    "recommendation"
                    if gate["triggered"] else
                    "band-edge diagnostic not triggered: the "
                    "pilot's 90% interval crosses neither "
                    "equivalence bound")}}

    def _priced_fields(design, reprice_sim, reported_sim):
        """Headline (third-pricing) and re-price fields."""
        return {
            "assurance": reported_sim["assurance"],
            "averaged_assurance": reported_sim["assurance"],
            "centre_decisive_probability":
                design["projected_decisive_probability_point_based"],
            "assurance_mc_se":
                reported_sim["assurance_mc_se"],
            "wrong_verdict_probability":
                reported_sim["wrong_verdict_probability"],
            "wrong_verdict_probability_mc_se":
                reported_sim[
                    "wrong_verdict_probability_mc_se"],
            "reprice_assurance": reprice_sim["assurance"],
            "reprice_assurance_mc_se":
                reprice_sim["assurance_mc_se"],
            "reprice_wrong_verdict_probability":
                reprice_sim["wrong_verdict_probability"],
            "reprice_wrong_verdict_probability_mc_se":
                reprice_sim[
                    "wrong_verdict_probability_mc_se"],
            "pick_simulation_assurance": design["assurance"],
            "pick_simulation_assurance_mc_se":
                design["assurance_mc_se"],
            "analytic_assurance":
                design["analytic_assurance"],
            "reprice": _reprice_block(reprice_sim),
            "reported_pricing": _reported_block(reported_sim),
            "n_simulated_studies":
                reported_sim["n_simulated"],
            "projected_accept_probability":
                reported_sim["accept"],
            "projected_refine_probability":
                reported_sim["refine"],
            **_gate_fields(design)}

    reaching = sorted(
        [d for d in designs
         if d["eligible_for_recommendation"]],
        key=lambda d: (d["total_cost"], d["n_units"], d["R"]))
    recommended = None
    best_design = None
    extrapolated = None
    unconfirmed_pick = False
    if reaching:
        def _confirmed(design, confirm_sim):
            pooled = (
                design["assurance"] * design["n_simulated_studies"]
                + confirm_sim["assurance"]
                * confirm_sim["n_simulated"]) / (
                design["n_simulated_studies"]
                + confirm_sim["n_simulated"])
            return bool(
                confirm_sim["assurance"]
                >= float(target_decisive) - CONFIRM_TOLERANCE
                and pooled >= float(target_decisive)), pooled
        chosen = reaching[0]
        sim = _fresh_pricing(chosen)
        step_ups = 0
        confirmed, pooled = _confirmed(chosen, sim)
        while not confirmed \
                and step_ups < MAX_STEP_UPS \
                and step_ups + 1 < len(reaching):
            step_ups += 1
            chosen = reaching[step_ups]
            sim = _fresh_pricing(chosen)
            confirmed, pooled = _confirmed(chosen, sim)
        reported = _fresh_pricing(chosen)
        if confirmed:
            basis = ("assurance (see projection_note): the "
                     "cheapest shortlisted design whose "
                     "assurance — the decisive probability "
                     "averaged over the ratios the pilot "
                     "cannot rule out — reaches the target "
                     "in the pick simulation and whose centre "
                     "decisive probability (pilot ratio taken "
                     "as right) reaches the centre target, "
                     "confirmed on fresh independent draws "
                     "(confirmed averaged assurance at least "
                     "target - 0.02, pooled screen+confirm at "
                     "least target); the reported assurance "
                     "is a further independent pricing, so "
                     "the decision and the reported number "
                     "never share draws. Edge assurance, when "
                     "shown, is a diagnostic only")
            if step_ups:
                basis += (f"; the initial pick did not "
                          f"confirm on re-pricing, so the "
                          f"recommendation stepped up "
                          f"{step_ups} time(s) to the "
                          f"next-cheapest reaching design")
            recommended = {
                "n_units": chosen["n_units"],
                "R": chosen["R"],
                "total_cost": chosen["total_cost"],
                **_priced_fields(chosen, sim, reported),
                "target_confirmed": True,
                "unconfirmed_pick": False,
                "n_step_ups": int(step_ups),
                "projected_decisive_probability_point_based":
                    chosen["projected_decisive_probability_point_based"],
                "ci90_width_log": chosen["ci90_width_log"],
                "se_log_ratio": chosen["se_log_ratio"],
                "on_grid_edge": chosen["on_grid_edge"],
                "basis": basis}
        else:
            # Addendum C: a pick that fails every re-price
            # does not count as a recommendation; it is
            # reported like the best design.
            unconfirmed_pick = True
            best_design = {
                "n_units": chosen["n_units"],
                "R": chosen["R"],
                "total_cost": chosen["total_cost"],
                **_priced_fields(chosen, sim, reported),
                "target_confirmed": False,
                "unconfirmed_pick": True,
                "n_step_ups": int(step_ups),
                "projected_decisive_probability_point_based":
                    chosen["projected_decisive_probability_point_based"],
                "ci90_width_log": chosen["ci90_width_log"],
                "se_log_ratio": chosen["se_log_ratio"],
                "on_grid_edge": chosen["on_grid_edge"],
                "basis": "not a recommendation: this design "
                         "was the pick — the cheapest "
                         "shortlisted design reaching the "
                         "targets in the pick simulation"
                         + " — but it failed every "
                           "independent re-pricing (the "
                           "target was not confirmed), so it "
                           "does not count as a "
                           "recommendation and is reported "
                           "like the best design; its "
                           "reported assurance is a third "
                           "independent pricing"}
            extrapolated = _extrapolated_design(
                comps, best_design, thetas,
                float(target_decisive),
                float(cost_per_unit), float(cost_per_draw),
                bounds=bounds)
    elif designs:
        top = max(designs,
                  key=lambda d: (d["assurance"],
                                 -d["total_cost"], -d["n_units"],
                                 -d["R"]))
        sim = _fresh_pricing(top)
        reported = _fresh_pricing(top)
        gate_failed = gate["triggered"] and any(
            d["reaches_target"]
            and d["band_edge_gate_passed"] is False
            for d in designs)
        best_design = {
            "n_units": top["n_units"], "R": top["R"],
            "total_cost": top["total_cost"],
            **_priced_fields(top, sim, reported),
            "target_confirmed": False,
            "unconfirmed_pick": False,
            "n_step_ups": 0,
            "ci90_width_log": top["ci90_width_log"],
            "se_log_ratio": top["se_log_ratio"],
            "on_grid_edge": top["on_grid_edge"],
            "basis": "best design in the grid by assurance "
                     "— not a recommendation: no shortlisted "
                     "design reached the target"
                     + ("; edge assurance is reported as "
                        "diagnostic information only"
                        if gate_failed else "")
                     + "; its reported assurance is a third "
                       "independent pricing"}
        extrapolated = _extrapolated_design(
            comps, best_design, thetas,
            float(target_decisive),
            float(cost_per_unit), float(cost_per_draw),
            bounds=bounds)
    else:
        # Every grid design is below the gate's unit floor:
        # nothing can be simulated or recommended. Report the
        # cheapest grid design as the best the grid holds,
        # assurance 0 by construction, as before the screen.
        top = min(candidates,
                  key=lambda c: (c["total_cost"], c["n_units"],
                                 c["R"]))
        best_design = {
            "n_units": top["n_units"], "R": top["R"],
            "total_cost": top["total_cost"],
            "assurance": 0.0,
            "assurance_mc_se": 0.0,
            "wrong_verdict_probability": 0.0,
            "wrong_verdict_probability_mc_se": 0.0,
            "reprice_assurance": 0.0,
            "reprice_assurance_mc_se": 0.0,
            "reprice_wrong_verdict_probability": 0.0,
            "reprice_wrong_verdict_probability_mc_se": 0.0,
            "pick_simulation_assurance": 0.0,
            "pick_simulation_assurance_mc_se": 0.0,
            "analytic_assurance": top["analytic_assurance"],
            "edge_assurance": None,
            "edge_assurance_mc_se": None,
            "band_edge_gate": {
                "triggered": gate["triggered"],
                "bound": gate["bound"],
                "crossed_bounds": gate["crossed_bounds"],
                "edge_assurance": None,
                "edge_assurance_mc_se": None,
                "passed": None,
                "basis": "not priced: every grid design is "
                         "below the gate's unit floor"},
            "target_confirmed": False,
            "unconfirmed_pick": False,
            "n_step_ups": 0,
            "reprice": {"n_draws": 0, "studies_per_draw": 0,
                        "n_simulated_studies": 0,
                        "basis": "not re-priced: every grid "
                                 "design is below the gate's "
                                 "unit floor, so no design "
                                 "can be decisive"},
            "reported_pricing": {
                "n_draws": 0, "studies_per_draw": 0,
                "n_simulated_studies": 0,
                "basis": "not priced: every grid design "
                         "is below the gate's unit floor, "
                         "so no design can be decisive"},
            "n_simulated_studies": 0,
            "projected_accept_probability": 0.0,
            "projected_refine_probability": 0.0,
            "ci90_width_log": top["ci90_width_log"],
            "se_log_ratio": top["se_log_ratio"],
            "on_grid_edge": top["on_grid_edge"],
            "basis": "best design in the grid by assurance "
                     "— not a recommendation: every grid "
                     "design is below the gate's unit floor"}
    curve = sorted(
        ({"n_units": c["n_units"], "R": c["R"],
          "total_cost": c["total_cost"],
          "analytic_averaged_assurance":
              c["analytic_assurance"],
          "centre_decisive_probability":
              c["projected_decisive_probability_point_based"]}
         for c in candidates if not c["below_floor_A10"]),
        key=lambda c: (c["total_cost"], c["n_units"], c["R"]))
    ceiling = max((c["analytic_averaged_assurance"]
                   for c in curve), default=0.0)
    decline = None
    if recommended is None:
        if unconfirmed_pick:
            decline = {
                "reason": "pick_not_confirmed",
                "remedy": "collect a larger pilot or accept "
                          "the best design's averaged "
                          "assurance; the pick did not confirm "
                          "on fresh draws"}
        elif ceiling < float(target_decisive):
            decline = {
                "reason": "averaged_target_unreachable_in_grid",
                "remedy": "enlarge the pilot (shrinks pilot "
                          "uncertainty) or widen the grid; "
                          "no grid design reaches the averaged "
                          "target"}
        else:
            decline = {
                "reason": "no_design_meets_both_targets",
                "remedy": "enlarge the pilot, widen the grid, "
                          "or read the assurance curve and "
                          "choose a design knowingly below "
                          "target; centre near the band edge "
                          "may mean no design fixes it"}
    return {"designs": designs,
            "assurance_curve": curve,
            "grid_ceiling_analytic_averaged_assurance": ceiling,
            "averaged_080_unreachable": bool(ceiling < 0.80),
            "decline": decline,
            "recommended_design": recommended,
            "best_design": best_design,
            "extrapolated_design": extrapolated,
            "unconfirmed_pick": unconfirmed_pick,
            "band_edge_gate": {
                "triggered": gate["triggered"],
                "bound": gate["bound"],
                "crossed_bounds": gate["crossed_bounds"]},
            "thetas": thetas,
            "n_grid_designs": len(candidates),
            "n_shortlisted_designs": len(designs),
            "sim_seconds": sim_seconds}


def _stage1_design(chosen: dict | None, source: str) -> dict | None:
    """The two-stage option's stage-1 design from a chosen design."""
    if chosen is None:
        return None
    return {
        "n_units": int(max(-(-chosen["n_units"] // 2),
                           FEW_UNITS_FLOOR)),
        "R": int(chosen["R"]),
        "source_design": source,
        "basis": "stage 1 of the two-stage option: half the "
                 f"{source} design's units per side (rounded "
                 "up, at least the gate's unit floor) at its "
                 "R. Collect stage 1, re-plan with plan_stage2 "
                 "on the stage-1 data, and read the final "
                 "verdict on all data with the shipped gate."}


def _check_plan_args(target_decisive, cost_per_unit,
                     cost_per_draw, n_draws, studies_per_draw,
                     n_grid, r_grid):
    if not (0.0 < float(target_decisive) < 1.0):
        raise Refusal("A5", "target_decisive must lie strictly "
                            "between 0 and 1.")
    if cost_per_unit < 0 or cost_per_draw < 0 \
            or (cost_per_unit == 0 and cost_per_draw == 0):
        raise Refusal("A5", "cost_per_unit and cost_per_draw must "
                            "be non-negative and not both zero.")
    if int(n_draws) < 2:
        raise Refusal("A5", "n_draws must be at least 2; the "
                            "assurance Monte Carlo SE is taken "
                            "across draws, and one draw is the "
                            "single-centre construction the "
                            "assurance average replaces.")
    if int(studies_per_draw) < 5:
        raise Refusal("A5", "n_sim (studies per draw) must be "
                            "at least 5; a per-draw decisive "
                            "share from fewer studies is too "
                            "coarse to average.")
    if any(n < 10 for n in n_grid) or any(r < 2 for r in r_grid):
        raise Refusal("A5", "candidate designs need n_units >= 10 "
                            "and R >= 2 (a design with R = 1 "
                            "carries no replicates, so its spread "
                            "cannot be seed-corrected).")


def _resolve_sim_shape(n_draws, n_sim, quick):
    """(n_draws, studies_per_draw, mode) from the caller's shape."""
    if n_draws is None:
        n_draws = QUICK_N_DRAWS if quick else DEFAULT_N_DRAWS
    if n_sim is None:
        n_sim = QUICK_STUDIES_PER_DRAW if quick \
            else DEFAULT_STUDIES_PER_DRAW
    mode = "quick" if (quick and n_draws == QUICK_N_DRAWS
                       and n_sim == QUICK_STUDIES_PER_DRAW) \
        else "full"
    return int(n_draws), int(n_sim), mode


def _prescreen_shape(mode: str) -> dict:
    """Shortlist cap and re-pricing shape for a simulation mode.

    Quick mode caps the shortlist at 8 and re-prices at
    20 draws x 10 studies; full mode caps at 12 and re-prices
    at 50 x 20 (frozen in tests/recovery/RESULTS.md, v0.5.0).
    The mode is the resolved one: explicit draw/study counts
    that override the quick shape resolve to full mode, as
    they always have, and take the full cap and re-pricing.
    """
    if mode == "quick":
        return {"shortlist_cap": QUICK_SHORTLIST_CAP,
                "reprice_n_draws": QUICK_REPRICE_N_DRAWS,
                "reprice_studies_per_draw":
                    QUICK_REPRICE_STUDIES_PER_DRAW}
    return {"shortlist_cap": SHORTLIST_CAP,
            "reprice_n_draws": REPRICE_N_DRAWS,
            "reprice_studies_per_draw":
                REPRICE_STUDIES_PER_DRAW}


#: The refit plan_stage2 applies by default. Which variant
#: ships is a validation outcome under the rule frozen in
#: tests/recovery/RESULTS.md (planner rebuild validation,
#: v0.3.0): full refit unless its realised wrong-verdict
#: rate breaches the wrong-verdict bar where the one-stage
#: pipeline's does not, or in two or more regimes — then
#: nuisance-only, and if that also breaches, the fixed
#: split. The v0.3.0 validation's outcome is recorded in
#: VALIDATION.md.
DEFAULT_REFIT = "full"


def plan_study(df: pd.DataFrame, *,
               replicate_scope: str | None = None,
               bounds=DEFAULT_BOUNDS,
               target_decisive: float = DEFAULT_AVERAGED_TARGET,
               centre_target_decisive: float = DEFAULT_CENTRE_TARGET,
               cost_per_unit: float = 1.0,
               cost_per_draw: float = 0.1,
               n_grid=None, r_grid=None,
               n_draws: int | None = None,
               n_sim: int | None = None, quick: bool = False,
               seed: int = 20261205,
               draw_centre: float | None = None) -> dict:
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
    components and ratio, and a table of candidate designs
    (n units per side x R draws per unit) with the projected 90%
    CI width for the log ratio (analytic, influence-function),
    the ASSURANCE — the decisive probability averaged over the
    ratios the pilot cannot rule out: the log ratio is drawn
    from Normal(pilot estimate, pilot IF SE^2), ``n_draws``
    draws shared across designs, and at each draw ``n_sim``
    studies are simulated from the pilot's fitted components
    and read with the shipped gate — the wrong-verdict
    probability under the same averaging, and a simple cost
    (both sides at the same design; cost = 2 * n *
    (cost_per_unit + R * cost_per_draw)). A point-based
    normal-approximation decisive probability is reported per
    design as a labelled comparison column; it never chooses
    the recommendation. Analytic assurance is computed for
    every grid design and the shortlist simulated is the
    cheapest designs with analytic assurance at least
    ``target_decisive`` - 0.20, capped at 12, or the
    highest-analytic designs when none qualifies; the design
    table lists the simulated shortlist, each design with
    its analytic assurance alongside. The cheapest
    shortlisted design whose simulated assurance reaches
    ``target_decisive`` — and, when the pilot's 90%
    interval crosses an equivalence bound, whose edge
    assurance (draws centred at the nearer bound, pilot SE
    unchanged) also reaches it — is the pick; it is
    re-priced on independent fresh draws and studies
    (50 x 20), the accept / step-up decision uses that
    re-price (step-ups to the next-cheapest reaching
    design, at most 3, when re-pricing falls below the
    target), and a pick that fails every re-price does not
    count as a recommendation. The reported assurance and
    wrong-verdict probability come from a third
    independent pricing at the pilot centre, with the edge
    assurance reported alongside as the gate value. When
    no shortlisted design reaches the target and passes
    the band-edge gate, there is no recommendation: the
    document instead carries the best
    design in the grid (the highest assurance, with its
    Monte Carlo SE and its edge assurance as information)
    and a rough extrapolated
    (n x R) that would reach the target, marked as an
    extrapolation — neither is a recommendation. The
    recommended route is two-stage (stage 1, re-plan with
    plan_stage2, verdict on all data), presented as the
    default with the one-stage design alongside and the
    two-stage projected width at the recommended combined
    design; the document also carries the stage-1 design.
    When the pilot's 90% interval for the spread ratio
    crosses an equivalence bound, ``band_edge_warning``
    carries the warning. Defaults are ``n_draws`` = 25 draws
    with ``n_sim`` = 8 studies per draw (200 studies per
    design); ``quick=True`` lowers the pick simulation to
    10 x 5, caps the shortlist at 8, re-prices at 20 x 10,
    and is labelled approximate (explicit values always
    win). ``draw_centre``
    overrides the centre of the draw distribution — a
    diagnostic hook used by the validation harness, not a
    planning input. This is a planning aid: it emits no
    verdict.
    """
    n_grid = sorted({int(n) for n in (n_grid or DEFAULT_N_GRID)})
    r_grid = sorted({int(r) for r in (r_grid or DEFAULT_R_GRID)})
    n_draws, n_sim, simulation_mode = _resolve_sim_shape(
        n_draws, n_sim, quick)
    _check_plan_args(target_decisive, cost_per_unit,
                     cost_per_draw, n_draws, n_sim, n_grid, r_grid)
    sides, comps, n_items, warnings = _pilot_fit(
        df, replicate_scope)
    ratio, theta, se_pilot = _pilot_log_ratio(sides, comps)
    centre = theta if draw_centre is None else float(draw_centre)
    rng = np.random.default_rng(seed)
    prescreen = _prescreen_shape(simulation_mode)
    table = _design_table(
        comps, theta, centre, se_pilot, bounds=bounds,
        target_decisive=float(target_decisive),
        centre_target=float(centre_target_decisive),
        cost_per_unit=float(cost_per_unit),
        cost_per_draw=float(cost_per_draw),
        n_grid=n_grid, r_grid=r_grid, n_draws=n_draws,
        studies_per_draw=n_sim, rng=rng,
        gate_centre=theta, gate_se=se_pilot, **prescreen)
    recommended = table["recommended_design"]
    chosen = recommended if recommended is not None \
        else table["best_design"]
    stage1 = _stage1_design(
        chosen,
        "recommended" if recommended is not None else "best")
    band_warning = _band_edge_warning(theta, se_pilot,
                                      bounds=bounds)
    out = {
        "tool": "spreadgate",
        "stage": "planner",
        "replicate_scope": str(replicate_scope),
        "bounds": [float(bounds[0]), float(bounds[1])],
        "pilot": _pilot_block(comps),
        "pilot_ratio": ratio,
        "pilot_log_ratio": theta,
        "pilot_log_ratio_se": se_pilot,
        "assurance": {
            "n_draws": int(n_draws),
            "studies_per_draw": int(n_sim),
            "draw_centre_log_ratio": centre,
            "draw_centre": ("pilot estimate"
                            if draw_centre is None else
                            "caller-supplied (diagnostic)"),
            "definition": "the true log ratio is drawn from "
                          "Normal(draw centre, pilot "
                          "influence-function SE^2); at each "
                          "draw, studies are simulated from "
                          "the pilot's fitted variance "
                          "components (the sim side's tau2 set "
                          "so the population ratio is the "
                          "drawn ratio, its noise the pilot's "
                          "fitted noise) and read with the "
                          "shipped gate; assurance is the "
                          "decisive share averaged over draws "
                          "and studies, and the wrong-verdict "
                          "probability is the share of "
                          "simulated verdicts wrong for their "
                          "drawn truth (refine with the truth "
                          "inside the bounds, accept with it "
                          "outside). Draws are shared across "
                          "designs (common random numbers). "
                          "Variance components are held at "
                          "the pilot fit: component uncertainty "
                          "beyond what the ratio's SE already "
                          "aggregates is not averaged."},
        "pilot_n_items": n_items,
        "target_decisive_probability": float(target_decisive),
        "averaged_target_probability": float(target_decisive),
        "centre_target_probability":
            float(centre_target_decisive),
        "headline_promise": "about 7 in 10 decisive, "
                            "averaging over ratios the pilot "
                            "cannot rule out — plan a top-up "
                            "(averaged target as set; centre "
                            "figure is an auxiliary filter)",
        "assurance_curve": table["assurance_curve"],
        "grid_ceiling_analytic_averaged_assurance":
            table["grid_ceiling_analytic_averaged_assurance"],
        "averaged_080_unreachable":
            table["averaged_080_unreachable"],
        "decline": table["decline"],
        "cost_model": {
            "cost_per_unit": float(cost_per_unit),
            "cost_per_draw": float(cost_per_draw),
            "note": "total cost counts both sides at the same "
                    "design: 2 * n_units * (cost_per_unit + R * "
                    "cost_per_draw). Defaults (1.0 per unit, 0.1 "
                    "per draw) price a unit at ten draws; set them "
                    "to your own costs before comparing designs."},
        "simulation": {
            "n_draws": int(n_draws),
            "studies_per_draw": int(n_sim),
            "studies_per_design": int(n_draws * n_sim),
            "mode": simulation_mode,
            "approximate": simulation_mode == "quick",
            "shortlist_cap": prescreen["shortlist_cap"],
            "n_grid_designs": table["n_grid_designs"],
            "n_shortlisted_designs":
                table["n_shortlisted_designs"],
            "reprice_n_draws": prescreen["reprice_n_draws"],
            "reprice_studies_per_draw":
                prescreen["reprice_studies_per_draw"],
            "reported_pricing_n_draws":
                prescreen["reprice_n_draws"],
            "reported_pricing_studies_per_draw":
                prescreen["reprice_studies_per_draw"],
            "seed": int(seed),
            "gate_n_boot": _GATE_N_BOOT,
            "runtime_seconds": float(table["sim_seconds"]),
            "basis": "analytic assurance is computed for "
                     "every grid design and the shortlist "
                     "(cheapest designs with analytic "
                     "averaged assurance at least target - 0.05 "
                     "and centre at least centre target - 0.05, "
                     "capped; or the highest-analytic "
                     "designs when none qualifies) is "
                     "simulated: per shortlisted design, "
                     "n_draws drawn ratios x n_sim studies "
                     "simulated from the pilot's fitted "
                     "components, generated at the unit "
                     "level (unit means and noise terms) and "
                     "read with the shipped gate (bootstrap "
                     "interval, boundary rule, cut regimes, "
                     "A9/A10 screens, directional decision); "
                     "designs below the gate's unit floor are "
                     "not shortlisted — their assurance is 0 "
                     "by construction. When the pilot's 90% "
                     "interval crosses an equivalence bound, "
                     "each shortlisted design is also priced "
                     "at the nearer bound (edge assurance, "
                     "diagnostic only). The picked design is "
                     "re-priced on independent fresh draws "
                     "and studies for the accept / step-up "
                     "decision, and the reported assurance "
                     "comes from a third independent "
                     "pricing"},
        "designs": table["designs"],
        "recommendation_status": ("recommended"
                                  if recommended is not None
                                  else "no_recommendation"),
        "recommendation_label": "experimental",
        "target_confirmed_on_repricing": (
            True if recommended is not None
            else False if table["unconfirmed_pick"]
            else None),
        "unconfirmed_pick": table["unconfirmed_pick"],
        "band_edge_gate": table["band_edge_gate"],
        "band_edge_warning": band_warning,
        "recommended_route": "two_stage",
        "two_stage_recommendation": {
            "route": "two_stage",
            "stage1_design": stage1,
            "combined_design": {
                "n_units": chosen["n_units"],
                "R": chosen["R"],
                "total_cost": chosen["total_cost"],
                "source_design": ("recommended"
                                  if recommended is not None
                                  else "best"),
                "ci90_width_log": chosen["ci90_width_log"]},
            "projected_ci90_width_log":
                chosen["ci90_width_log"],
            "assurance": chosen["assurance"],
            "assurance_mc_se": chosen["assurance_mc_se"],
            "basis": "the recommended route is two-stage: "
                     "collect the stage-1 design, re-plan "
                     "with plan_stage2 on the stage-1 data, "
                     "collect the additional units it sizes, "
                     "and read the final verdict on all data "
                     "with the shipped gate. The projected "
                     "width is the width at the recommended "
                     "(combined) design; the one-stage design "
                     "is reported alongside as "
                     "recommended_design"
                     + ("" if recommended is not None else
                        ". No design reached the target, so "
                        "the combined design here is the best "
                        "design in the grid, not a "
                        "recommendation")},
        "recommended_design": recommended,
        "stage1_design": stage1,
        "warnings": warnings,
        "projection_note": PROJECTION_NOTE,
        "what_this_is_not": "not a verdict: the planner gates "
                            "nothing and emits no accept / refine / "
                            "abstain. Run build_f1_report on the "
                            "collected study for the verdict.",
    }
    if recommended is None:
        # No dead ends (v0.2.2): the best in-grid design and
        # the extrapolated size are reported alongside the
        # no-recommendation status. They exist only in this
        # branch — an extrapolated design never appears next
        # to a recommendation.
        out["best_design"] = table["best_design"]
        out["extrapolated_design"] = table["extrapolated_design"]
    return _round(out)


def plan_stage2(stage1_df: pd.DataFrame, *,
                replicate_scope: str | None = None,
                original_plan: dict | None = None,
                refit: str = DEFAULT_REFIT,
                bounds=DEFAULT_BOUNDS,
                target_decisive: float = DEFAULT_AVERAGED_TARGET,
                centre_target_decisive: float = DEFAULT_CENTRE_TARGET,
                cost_per_unit: float = 1.0,
                cost_per_draw: float = 0.1,
                n_grid=None, r_grid=None,
                n_draws: int | None = None,
                n_sim: int | None = None, quick: bool = False,
                seed: int = 20261206) -> dict:
    """Size stage 2 of a two-stage study from the stage-1 data.

    ``stage1_df`` is the collected stage-1 table (standard
    schema; collected at the stage-1 design plan_study
    returned). The re-plan refits on it and returns a
    stage-2 design: the additional units per side to collect
    (at the re-plan's chosen R) so the combined study reaches
    the re-plan's recommended — or, if none reaches the
    target, best — total design. The final verdict uses all
    data (stage 1 + stage 2) with the shipped gate
    (build_f1_report); this function emits no verdict.

    ``refit`` selects what the re-plan takes from the
    stage-1 data:

    - "full": everything — variance components, and the
      assurance draw centre and SE from the stage-1 fit;
    - "nuisance": the variance components from the stage-1
      fit, but the draw centre and SE are the ORIGINAL
      pilot's (taken from ``original_plan``, the plan_study
      document the stage-1 design came from — required);
    - "none": no refit at all — stage 2 is the remainder of
      the original plan's recommended (or best) design
      (``original_plan`` required), and no simulation runs.

    Which refit ships as the default is a validation outcome
    under the rule frozen in tests/recovery/RESULTS.md
    (v0.3.0); DEFAULT_REFIT records it, and VALIDATION.md
    reports the measured wrong-verdict rates behind it.
    Refusals on the stage-1 table are the planner's usual
    A8/A5/A1/A10.

    **Status: experimental** — the planner's recommendation
    carries the same label as :func:`plan_study`'s (see its
    docstring and VALIDATION.md).

    Parameters
    ----------
    stage1_df : pandas.DataFrame
        The collected stage-1 table (standard schema).
    replicate_scope : str
        The enforced declaration; ``"seed_only"`` only.
    original_plan : dict
        The :func:`plan_study` document the stage-1 design came
        from. Required for ``refit="nuisance"`` (its pilot ratio
        is the draw centre) and ``refit="none"`` (stage 2 is the
        remainder of its design).
    refit : str
        ``"full"`` (default; components and ratio from the
        stage-1 data), ``"nuisance"`` (components only) or
        ``"none"`` (fixed split, no simulation).
    bounds, target_decisive, cost_per_unit, cost_per_draw,
    n_grid, r_grid, n_draws, n_sim, quick, seed
        As in :func:`plan_study`.

    Returns
    -------
    dict
        The stage-2 planner document (stage
        ``"planner_stage2"``): the stage-1 block and ratio, the
        refit mode, the design table, the recommendation (with
        ``recommendation_label: "experimental"``) and the
        ``stage2_additional_design`` — the additional units per
        side to collect at the chosen R so the combined study
        reaches the re-plan's total design.

    Raises
    ------
    Refusal
        A5 — an unknown ``refit``, or ``original_plan`` missing
        where the refit mode requires it. A8/A1/A10 as in
        :func:`plan_study`, on the stage-1 table.

    Examples
    --------
    >>> import pandas as pd
    >>> import spreadgate as sg
    >>> pilot = pd.read_csv("examples/data/pilot.csv")
    >>> plan = sg.plan_study(pilot, replicate_scope="seed_only",
    ...                      quick=True, n_grid=(200, 400),
    ...                      r_grid=(5, 10))
    >>> stage2 = sg.plan_stage2(pilot, replicate_scope="seed_only",
    ...                         original_plan=plan, refit="none")
    >>> stage2["stage2_additional_design"]["R"]
    5
    """
    if refit not in ("full", "nuisance", "none"):
        raise Refusal("A5", "refit must be 'full', 'nuisance' "
                            "or 'none'.")
    sides, comps, n_items, warnings = _pilot_fit(
        stage1_df, replicate_scope)
    ratio1, theta1, se1 = _pilot_log_ratio(sides, comps)
    stage1_n = min(comps["real"]["n_units"],
                   comps["sim"]["n_units"])
    base = {
        "tool": "spreadgate",
        "stage": "planner_stage2",
        "replicate_scope": str(replicate_scope),
        "bounds": [float(bounds[0]), float(bounds[1])],
        "refit": refit,
        "stage1": _pilot_block(comps),
        "stage1_ratio": ratio1,
        "stage1_log_ratio": theta1,
        "stage1_log_ratio_se": se1,
        "stage1_units_per_side": int(stage1_n),
        "stage1_n_items": n_items,
        "recommendation_label": "experimental",
        "warnings": warnings,
        "what_this_is_not": "not a verdict: the final verdict "
                            "uses all data (stage 1 + stage 2) "
                            "with the shipped gate — run "
                            "build_f1_report on the combined "
                            "table.",
    }
    if refit == "none":
        if original_plan is None:
            raise Refusal("A5", "refit='none' sizes stage 2 as "
                                "the remainder of the original "
                                "plan's design; pass "
                                "original_plan (the plan_study "
                                "document).")
        total = original_plan.get("recommended_design") \
            or original_plan.get("best_design")
        if total is None:
            raise Refusal("A5", "the original plan carries no "
                                "recommended or best design to "
                                "take the remainder of.")
        additional = max(0, int(total["n_units"]) - stage1_n)
        base.update({
            "designs": [],
            "recommendation_status":
                original_plan.get("recommendation_status"),
            "target_confirmed_on_repricing":
                original_plan.get(
                    "target_confirmed_on_repricing"),
            "band_edge_warning":
                original_plan.get("band_edge_warning"),
            "band_edge_gate":
                original_plan.get("band_edge_gate"),
            "unconfirmed_pick":
                original_plan.get("unconfirmed_pick"),
            "stage2_additional_design": {
                "additional_units_per_side": int(additional),
                "R": int(total["R"]),
                "total_units_per_side": int(stage1_n + additional),
                "projected_ci90_width_log":
                    total.get("ci90_width_log"),
                "basis": "fixed split: stage 2 is the remainder "
                         "of the original plan's "
                         f"{'recommended' if original_plan.get('recommended_design') else 'best'} "
                         "design; nothing was refit on the "
                         "stage-1 data and no simulation ran"},
            "projection_note": PROJECTION_NOTE})
        return _round(base)
    if refit == "nuisance":
        if original_plan is None:
            raise Refusal("A5", "refit='nuisance' takes the "
                                "draw centre and SE from the "
                                "original pilot; pass "
                                "original_plan (the plan_study "
                                "document the stage-1 design "
                                "came from).")
        centre = float(original_plan["pilot_log_ratio"])
        draw_se = float(original_plan["pilot_log_ratio_se"])
        centre_label = "original pilot estimate (nuisance-only " \
                       "refit: components from the stage-1 data)"
    else:
        centre, draw_se = theta1, se1
        centre_label = "stage-1 fit (full refit)"
    n_grid = sorted({int(n) for n in (n_grid or DEFAULT_N_GRID)})
    r_grid = sorted({int(r) for r in (r_grid or DEFAULT_R_GRID)})
    n_draws, n_sim, simulation_mode = _resolve_sim_shape(
        n_draws, n_sim, quick)
    _check_plan_args(target_decisive, cost_per_unit,
                     cost_per_draw, n_draws, n_sim, n_grid, r_grid)
    rng = np.random.default_rng(seed)
    prescreen = _prescreen_shape(simulation_mode)
    table = _design_table(
        comps, theta1, centre, draw_se, bounds=bounds,
        target_decisive=float(target_decisive),
        centre_target=float(centre_target_decisive),
        cost_per_unit=float(cost_per_unit),
        cost_per_draw=float(cost_per_draw),
        n_grid=n_grid, r_grid=r_grid, n_draws=n_draws,
        studies_per_draw=n_sim, rng=rng,
        gate_centre=centre, gate_se=draw_se, **prescreen)
    recommended = table["recommended_design"]
    chosen = recommended if recommended is not None \
        else table["best_design"]
    additional = max(0, int(chosen["n_units"]) - stage1_n) \
        if chosen is not None else 0
    base.update({
        "target_decisive_probability": float(target_decisive),
        "averaged_target_probability": float(target_decisive),
        "centre_target_probability":
            float(centre_target_decisive),
        "assurance_curve": table["assurance_curve"],
        "grid_ceiling_analytic_averaged_assurance":
            table["grid_ceiling_analytic_averaged_assurance"],
        "averaged_080_unreachable":
            table["averaged_080_unreachable"],
        "decline": table["decline"],
        "assurance": {
            "n_draws": int(n_draws),
            "studies_per_draw": int(n_sim),
            "draw_centre_log_ratio": centre,
            "draw_centre": centre_label,
            "definition": "as in plan_study, with the "
                          "components and centre the refit "
                          "mode selects (see the refit field)"},
        "simulation": {
            "n_draws": int(n_draws),
            "studies_per_draw": int(n_sim),
            "studies_per_design": int(n_draws * n_sim),
            "mode": simulation_mode,
            "approximate": simulation_mode == "quick",
            "shortlist_cap": prescreen["shortlist_cap"],
            "n_grid_designs": table["n_grid_designs"],
            "n_shortlisted_designs":
                table["n_shortlisted_designs"],
            "reprice_n_draws": prescreen["reprice_n_draws"],
            "reprice_studies_per_draw":
                prescreen["reprice_studies_per_draw"],
            "reported_pricing_n_draws":
                prescreen["reprice_n_draws"],
            "reported_pricing_studies_per_draw":
                prescreen["reprice_studies_per_draw"],
            "seed": int(seed),
            "gate_n_boot": _GATE_N_BOOT,
            "runtime_seconds": float(table["sim_seconds"])},
        "designs": table["designs"],
        "recommendation_status": ("recommended"
                                  if recommended is not None
                                  else "no_recommendation"),
        "target_confirmed_on_repricing": (
            True if recommended is not None
            else False if table["unconfirmed_pick"]
            else None),
        "unconfirmed_pick": table["unconfirmed_pick"],
        "band_edge_gate": table["band_edge_gate"],
        "band_edge_warning": _band_edge_warning(
            centre, draw_se, bounds=bounds),
        "recommended_design": recommended,
        "stage2_additional_design": {
            "additional_units_per_side": int(additional),
            "R": int(chosen["R"]) if chosen is not None else None,
            "total_units_per_side": int(stage1_n + additional),
            "projected_ci90_width_log":
                chosen["ci90_width_log"]
                if chosen is not None else None,
            "basis": "the re-plan's "
                     f"{'recommended' if recommended is not None else 'best'} "
                     "total design minus the stage-1 units "
                     "already collected; collect the additional "
                     "units per side at this R and read the "
                     "final verdict on all data with the "
                     "shipped gate"},
        "projection_note": PROJECTION_NOTE})
    if recommended is None:
        base["best_design"] = table["best_design"]
        base["extrapolated_design"] = table["extrapolated_design"]
    return _round(base)


def render_planner_markdown(plan: dict) -> str:
    """Render a planner document as short markdown.

    Every number printed is exactly the (rounded) number in the
    JSON document, as with the report rendering. The rendering
    carries the experimental status line and the full
    ``projection_note`` with the planner's validation labels.

    Parameters
    ----------
    plan : dict
        A planner document from :func:`plan_study`.

    Returns
    -------
    str
        The markdown rendering: pilot block, recommended-design
        section, the candidate-design table, the projection
        note, and warnings.

    Examples
    --------
    >>> import pandas as pd
    >>> import spreadgate as sg
    >>> pilot = pd.read_csv("examples/data/pilot.csv")
    >>> plan = sg.plan_study(pilot, replicate_scope="seed_only",
    ...                      quick=True, n_grid=(100, 200, 400),
    ...                      r_grid=(5, 10))
    >>> sg.render_planner_markdown(plan).splitlines()[0]
    '# spreadgate study planner'
    """
    def f(x):
        return str(x)

    asu = plan["assurance"]
    sim = plan["simulation"]
    lines = [
        "# spreadgate study planner",
        "",
        "## Pilot",
        f"pilot spread ratio (sim/real): {f(plan['pilot_ratio'])}",
        f"pilot log-ratio SE: {f(plan['pilot_log_ratio_se'])}",
        f"assurance: {f(asu['n_draws'])} drawn ratios x "
        f"{f(asu['studies_per_draw'])} studies per design, "
        f"draw centre {asu['draw_centre']} (log ratio "
        f"{f(asu['draw_centre_log_ratio'])})",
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
        "recommendation status: experimental — the planner "
        "failed 2 of the 5 judged setups in its v0.3.0 "
        "validation; the projected widths are the more "
        "reliable output (see the projection note below)",
        f"target averaged assurance (headline): "
        f"{f(plan['target_decisive_probability'])}; centre "
        f"filter: {f(plan.get('centre_target_probability'))}",
        f"grid ceiling (analytic averaged assurance): "
        f"{f(plan.get('grid_ceiling_analytic_averaged_assurance'))}"
        + (" — 0.80 averaged is unreachable in this grid"
           if plan.get("averaged_080_unreachable") else ""),
    ]
    bw = plan.get("band_edge_warning")
    if bw is not None:
        lines.append(
            f"warning: {bw['message']} (pilot ratio 90% "
            f"interval [{f(bw['pilot_ratio_ci90'][0])}, "
            f"{f(bw['pilot_ratio_ci90'][1])}], bounds "
            f"[{f(bw['bounds'][0])}, {f(bw['bounds'][1])}])")
    ts = plan.get("two_stage_recommendation")
    if ts is not None:
        s1_ts = ts["stage1_design"]
        comb = ts["combined_design"]
        lines += [
            "recommended route: two-stage — collect stage 1, "
            "re-plan with plan_stage2 on the stage-1 data, "
            "collect the additional units it sizes, and read "
            "the final verdict on all data with the shipped "
            "gate; the one-stage design is reported alongside "
            "below",
            f"two-stage stage 1: n_units "
            f"{f(s1_ts['n_units'])} per side x R "
            f"{f(s1_ts['R'])} draws per unit",
            f"two-stage combined design: n_units "
            f"{f(comb['n_units'])} per side x R {f(comb['R'])} "
            f"draws per unit, projected 90% CI width (log "
            f"ratio) {f(ts['projected_ci90_width_log'])}",
        ]
        lines.append("one-stage design (reported alongside):")
    rec = plan["recommended_design"]
    if rec is None:
        bd = plan["best_design"]
        if bd.get("unconfirmed_pick"):
            lines.append(
                "the pick failed every independent "
                "re-pricing — the target was not confirmed "
                "— so it does not count as a "
                "recommendation; it is reported like the "
                "best design below, with a rough "
                "extrapolated size, and neither is a "
                "recommendation.")
        else:
            lines.append(
                "no design in the grid meets both targets "
                "(averaged assurance and centre filter), "
                "so there is no recommendation; the "
                  "best design in the grid and a rough "
                  "extrapolated size follow, and neither "
                  "is a recommendation.")
        lines += [
            f"best design in the grid (not a recommendation): "
            f"n_units {f(bd['n_units'])} per side x R "
            f"{f(bd['R'])} draws per unit",
            f"its assurance (decisive probability averaged "
            f"over the pilot's uncertainty): "
            f"{f(bd['assurance'])} "
            f"(Monte Carlo SE {f(bd['assurance_mc_se'])})",
            f"its wrong-verdict probability: "
            f"{f(bd['wrong_verdict_probability'])}",
            f"its projected 90% CI width (log ratio): "
            f"{f(bd['ci90_width_log'])}",
            f"its total cost: {f(bd['total_cost'])}",
            f"its assurance comes from a third independent "
            f"pricing on fresh draws and studies "
            f"({f(bd['reported_pricing']['n_draws'])} draws x "
            f"{f(bd['reported_pricing']['studies_per_draw'])} "
            f"studies), independent of the re-pricing that "
            f"read {f(bd['reprice_assurance'])} and of the "
            f"pick simulation that read "
            f"{f(bd['pick_simulation_assurance'])}",
        ]
        if plan.get("decline"):
            lines.append(
                f"decline reason: {plan['decline']['reason']}; "
                f"remedy: {plan['decline']['remedy']}")
        gate_bd = bd.get("band_edge_gate") or {}
        if gate_bd.get("triggered"):
            lines.append(
                f"band-edge diagnostic: triggered (pilot interval "
                f"crosses a bound; gate bound "
                f"{f(gate_bd['bound'])}); this design's edge "
                f"assurance is {f(bd['edge_assurance'])} "
                f"(Monte Carlo SE "
                f"{f(bd['edge_assurance_mc_se'])}) — "
                + "diagnostic only, it does not block a "
                  "recommendation")
        if bd["on_grid_edge"]:
            lines.append(
                "note: the best design sits on the grid edge "
                "(the largest n_units or R in the grid) — the "
                "grid, not the cost model, bounded this choice; "
                "pass wider n_grid / r_grid to look beyond it.")
        ex = plan["extrapolated_design"]
        if ex is None:
            lines.append(
                "extrapolated design: none — the target cannot "
                "be priced by extrapolation from this pilot's "
                "draw distribution (the size needed passes "
                "the extrapolation ladder's cap, or the draws "
                "sit where no interval reaches the target); a "
                "bigger pilot is the lever.")
        else:
            lines += [
                f"extrapolated design (extrapolation, not a "
                f"recommendation): n_units {f(ex['n_units'])} "
                f"per side x R {f(ex['R'])} draws per unit",
                f"extrapolated total cost: "
                f"{f(ex['total_cost'])}",
                f"extrapolation basis: {ex['basis']}",
            ]
    else:
        lines += [
            f"collect n_units {f(rec['n_units'])} per side x R "
            f"{f(rec['R'])} draws per unit",
            f"averaged assurance (headline, decisive "
            f"probability averaged over the pilot's "
            f"uncertainty): {f(rec['assurance'])} "
            f"(Monte Carlo SE {f(rec['assurance_mc_se'])}); "
            f"centre decisive probability (auxiliary): "
            f"{f(rec.get('centre_decisive_probability'))}",
            f"wrong-verdict probability: "
            f"{f(rec['wrong_verdict_probability'])}",
            f"projected decisive probability (point-based, for "
            f"comparison): "
            f"{f(rec['projected_decisive_probability_point_based'])}",
            f"projected 90% CI width (log ratio): "
            f"{f(rec['ci90_width_log'])}",
            f"total cost: {f(rec['total_cost'])}",
            f"the assurance above comes from a third "
            f"independent pricing on fresh draws and "
            f"studies "
            f"({f(rec['reported_pricing']['n_draws'])} draws "
            f"x {f(rec['reported_pricing']['studies_per_draw'])} "
            f"studies), independent of the re-pricing that "
            f"confirmed the target at "
            f"{f(rec['reprice_assurance'])} and of the pick "
            f"simulation that read "
            f"{f(rec['pick_simulation_assurance'])}; the "
            f"decision and the reported number never share "
            f"draws",
        ]
        gate_rec = rec.get("band_edge_gate") or {}
        if gate_rec.get("triggered"):
            lines.append(
                f"band-edge diagnostic: triggered (pilot interval "
                f"crosses a bound; gate bound "
                f"{f(gate_rec['bound'])}); this design's "
                f"edge assurance is "
                f"{f(rec['edge_assurance'])} (Monte Carlo SE "
                f"{f(rec['edge_assurance_mc_se'])}) — "
                f"diagnostic only, not a gate")
        if rec["n_step_ups"]:
            lines.append(
                f"note: the initial pick did not confirm on "
                f"re-pricing; the recommendation stepped up "
                f"{f(rec['n_step_ups'])} time(s) to this "
                f"design.")
        if rec["on_grid_edge"]:
            lines.append(
                "note: the recommended design sits on the grid "
                "edge (the largest n_units or R in the grid) — "
                "the grid, not the cost model, bounded this "
                "choice; pass wider n_grid / r_grid to look "
                "beyond it.")
    s1 = plan.get("stage1_design")
    if s1 is not None:
        lines.append(
            f"stage-1 design (two-stage route above): "
            f"n_units {f(s1['n_units'])} per side x R "
            f"{f(s1['R'])} draws per unit, then re-plan with "
            f"plan_stage2 on the stage-1 data; the final "
            f"verdict uses all data with the shipped gate.")
    lines += [
        f"cost model: {f(plan['cost_model']['cost_per_unit'])} per "
        f"unit, {f(plan['cost_model']['cost_per_draw'])} per draw "
        "(both sides at the same design)",
        f"simulation: {f(sim['n_draws'])} draws x "
        f"{f(sim['studies_per_draw'])} studies = "
        f"{f(sim['studies_per_design'])} studies per design, "
        f"seed {f(sim['seed'])}, gate bootstrap "
        f"{f(sim['gate_n_boot'])}, runtime "
        f"{f(sim['runtime_seconds'])} seconds, mode "
        f"{f(sim['mode'])}"
        + (" (approximate: quick mode, Monte Carlo SEs "
           "printed with every assurance)"
           if sim.get("approximate") else ""),
        "",
        "## Candidate designs",
        f"analytic pre-screen: {f(sim['n_shortlisted_designs'])} "
        f"of {f(sim['n_grid_designs'])} grid designs "
        f"shortlisted and simulated (cheapest with analytic "
        f"averaged assurance at least target - 0.05, cap "
        f"{f(sim['shortlist_cap'])}); the table lists the "
        f"simulated shortlist",
    ]
    for d in plan["designs"]:
        lines.append(
            f"n_units {f(d['n_units'])}, R {f(d['R'])}: assurance "
            f"{f(d['assurance'])} (Monte Carlo SE "
            f"{f(d['assurance_mc_se'])}, wrong-verdict "
            f"probability {f(d['wrong_verdict_probability'])}, "
            f"accept {f(d['projected_accept_probability'])}, "
            f"refine {f(d['projected_refine_probability'])}, "
            f"point-based "
            f"{f(d['projected_decisive_probability_point_based'])}), "
            f"90% CI width (log) {f(d['ci90_width_log'])}, cost "
            f"{f(d['total_cost'])}, analytic assurance "
            f"{f(d['analytic_assurance'])}")
    lines += ["", plan["projection_note"], "",
              plan["what_this_is_not"]]
    for w in plan["warnings"]:
        lines += ["", f"warning: {w}"]
    return "\n".join(lines) + "\n"
