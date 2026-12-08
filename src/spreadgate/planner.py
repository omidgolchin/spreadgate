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
uniform-R pilots (within 5–9% of the realised mean width
against a 12% bar) and is the planner's width basis in
v0.2.1 as well; from a mixed-R pilot the v0.2.1 run measured
the projected width overstating the realised by 18% —
outside the bar, in the conservative direction — and the
planner's output note says so.

Decisive probability (simulated, conservative centre): the
v0.2.0 planner read the decisive probability off a normal
approximation centred at the pilot's point ratio; that
projection failed its validation (realised 0.679 and 0.572
against projected 0.800 and 0.811 at M = 1000) — it centred on
the pilot's most flattering read, and the shipped gate's
bootstrap interval is wider in decisive terms than the normal
approximation at the same width. Since v0.2.1 the decisive
probability is therefore produced two ways, and only one of
them chooses the recommendation:

- point-based (reported, never used for the recommendation):
  the v0.2.0 closed-form normal approximation centred at the
  pilot's estimated ratio;
- conservative (the basis of the recommendation): studies are
  simulated from the pilot's fitted components, centred at a
  CONSERVATIVE ratio — the end of the pilot's confidence
  interval for the log ratio (influence-function SE) closest
  to the nearest equivalence-band edge, at a one-sided level
  of 80% by default (caller-settable via ``level``) — and
  each simulated study is read with the shipped gate: the
  same bootstrap interval construction, boundary rule,
  named cut regimes and directional decision the F1 report
  applies. The sim side's tau2 in the simulated population
  is set so the population ratio equals the conservative
  ratio; the real side keeps its fitted components, and
  both sides' per-draw noise is the pilot's fitted noise.
  Studies are generated at the unit level — unit means and
  noise terms, the sufficient statistics the gate itself
  resamples (for normal draws the unit mean and the
  within-unit variance are independent, with the variance
  a scaled chi-square, so this generation is exact) — and
  the gate's own resampling machinery (the influence-
  function standard errors, the bootstrap-t / percentile
  regime rule, the boundary rule) runs on them unchanged.
  The simulation count is caller-settable (``n_sim``; a
  ``quick`` mode lowers the default count for interactive
  use); each design reports the Monte Carlo SE of its
  simulated decisive probability, and the output states
  the simulation runtime at the settings used. Designs
  below the gate's unit floor (A10) can never be decisive
  — the gate abstains there — so their decisive
  probability is 0 by construction and they are not
  simulated.

When no grid design reaches the target (v0.2.2), the planner
still returns the best design in the grid — the highest
conservative simulated decisive probability, with its Monte
Carlo SE — and a rough extrapolated (n x R) that would
reach the target: the analytic decisive curve at the
conservative ratio, calibrated so it reproduces the best
in-grid design's simulated probability, inverted at the
target and priced on an extended ladder. The status stays
"no recommendation": the best design is a report of what
the grid holds, and the extrapolated design is marked as an
extrapolation everywhere it appears — neither is a
recommendation. Whenever the recommended or best design
sits on the grid edge (the largest n or R in the grid), the
output says so.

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

#: Default simulation count per design (full mode), and the
#: smaller default under quick mode. Either way the count
#: actually used is printed in the output with the Monte
#: Carlo SEs it buys.
DEFAULT_N_SIM = 200
QUICK_N_SIM = 50

#: Default one-sided level of the conservative centre: the
#: decisive projection is centred at the end of the pilot's
#: interval for the log ratio closest to the nearest band
#: edge, at this level. Chosen and justified in
#: tests/recovery/RESULTS.md (planner fix validation,
#: v0.2.1) before that validation run. The v0.2.2 round
#: validated the 0.70 level alongside it under a decision
#: rule frozen in the same file before that run; the 0.70
#: level failed the decisive bar wherever 0.80 did, so the
#: rule kept the default at 0.80. Callers may pass another
#: level to plan_study.
CONSERVATIVE_LEVEL = 0.80
Z_CONSERVATIVE = float(stats.norm.ppf(CONSERVATIVE_LEVEL))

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
    "projection from a pilot, not a verdict. Two decisive-"
    "probability projections are reported. The point-based one "
    "is a normal approximation on the log scale centred at the "
    "pilot's estimated ratio, with analytic influence-function "
    "variances; in the v0.2.0 validation it was optimistic in "
    "both regimes (realised decisive rates 0.68 and 0.57 "
    "against projected 0.80 and 0.81 at M = 1000), and it is "
    "reported for comparison only. The conservative one — the "
    "basis of the recommended design — is simulated: studies "
    "are drawn from the pilot's fitted variance components, "
    "centred at the conservative ratio (the end of the pilot's "
    "interval for the log ratio closest to the nearest "
    "equivalence bound, at the stated one-sided level, 0.80 "
    "by default), and each is read with the shipped gate "
    "itself (its bootstrap interval, boundary rule, cut "
    "regimes and directional decision), so it prices the "
    "pilot's own sampling error and the gate's actual width, "
    "not an approximation of either. Each simulated "
    "probability carries its Monte Carlo SE. Validation "
    "(v0.2.1, VALIDATION.md): in the one regime where a "
    "design was recommended, the realised decisive rate at "
    "that design was 0.978 against the pre-written 0.75 bar "
    "— a pass that shows the recommendation was safe, not "
    "that the projection is well calibrated: the conservative "
    "centre there (0.73) sat below the band, so the design "
    "was sized for a refine, the truth (0.90) delivered "
    "accepts, and the realised rate overshot the 0.80 target "
    "by 0.18. In three of four regimes (pilots of 100-200 "
    "units per side) no grid design reached the 0.80 target "
    "on the conservative projection and no recommendation "
    "was made; since v0.2.2 the planner then reports the "
    "best design in the grid and a rough extrapolated size "
    "that would reach the target, marked as an extrapolation "
    "— neither is a recommendation. Validation (v0.2.2, "
    "VALIDATION.md): the decisive bar (realised rate at "
    "least 0.75 at the recommended design) FAILED in every "
    "regime where a design was recommended, at both the "
    "0.80 and the 0.70 level — realised rates 0.06 and 0.07 "
    "where a pilot had read -2.8 SEs past the far side of "
    "the band (small designs price as decisive at such a "
    "centre and are not decisive at the truth), and 0.64 "
    "and 0.43 where a pilot read -1.2 SEs the other way. "
    "The 0.70 level fell short wherever 0.80 did, so the "
    "default level stays 0.80 under the decision rule "
    "frozen before that run. Read a recommended design as "
    "the cheapest design this projection prices as "
    "decisive — a floor to plan around, not a promise: "
    "where the pilot's read may be far from the truth, the "
    "realised decisive rate can fall well short of the "
    "target. The "
    "projected CI widths are analytic (influence-function): "
    "validated from uniform-R pilots (within 5-9% of the "
    "realised mean width), and overstated by 18% from the "
    "one mixed-R pilot validated — outside the 12% bar, in "
    "the conservative direction. The "
    "pilot's variance components are themselves estimates, so "
    "every projection inherits the pilot's sampling "
    "uncertainty; a design that projects as decisive can "
    "still abstain.")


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
                            z: float = Z_CONSERVATIVE) -> float:
    """The conservative centre for the decisive projection.

    The end of the pilot's interval for the log ratio —
    theta +- z * se, z at the one-sided level (the default
    is CONSERVATIVE_LEVEL) — closest to the nearest
    equivalence-band edge. Pricing designs from that end,
    rather than from the pilot's point read, is what keeps a
    flattering pilot from shrinking the recommended design.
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
    a = rng.normal(0.0, np.sqrt(tau2), size=(c, n))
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


def _gate_read_frames(frames: dict, R: int, rng,
                      bounds=DEFAULT_BOUNDS) -> list:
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
    boot, boot_se = {}, {}
    for source in sides:
        boot[source], boot_se[source] = _bootstrap_frames(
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
    side's tau2 set so the population ratio is the conservative
    ratio. Studies are read in chunks sized to keep the
    resample arrays in memory.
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
            "n_simulated": int(n_sim)}


# ------------------------------------------------------------------
# Extrapolation beyond the grid (v0.2.2)
#
# When no grid design reaches the target, the planner reports
# a rough size that would: the analytic decisive curve at the
# conservative ratio (the closed form of _decisive_probability,
# centred at the conservative centre rather than the point
# read), calibrated to the simulation at the best in-grid
# design and inverted at the target. The calibration finds
# the SE at which the analytic curve reproduces the best
# design's simulated decisive probability; the ratio of that
# SE to the best design's analytic SE is the factor by which
# the shipped gate's decisiveness lags (or leads) the
# analytic curve at this pilot's centre, and it is carried
# to the target unchanged. The required SE is then priced on
# an extended ladder of (n, R) under the caller's cost
# model. Every step is an approximation stacked on the one
# before, so the result is labelled an extrapolation
# wherever it appears and is never the recommendation.
# ------------------------------------------------------------------

_EXTRAPOLATION_R_LADDER = (2, 3, 4, 5, 8, 10, 15, 20, 30, 40,
                           60)
_EXTRAPOLATION_N_CAP = 100_000


def _analytic_decisive(theta_log: float, se: float,
                       bounds=DEFAULT_BOUNDS) -> float:
    """Analytic decisive probability at a centre and an SE."""
    return _decisive_probability(theta_log, se,
                                 bounds=bounds)["decisive"]


def _se_for_decisive(theta_log: float, p: float,
                     se_ref: float,
                     bounds=DEFAULT_BOUNDS) -> float | None:
    """SE at which the analytic decisive curve crosses p.

    Scans a log ladder of SEs around se_ref for the first
    crossing of p from above (on the branch that matters for
    planning, the decisive probability falls as the SE
    grows) and refines the crossing with brentq. None when
    the ladder shows no crossing — the analytic curve's
    decisive probability never falls to p (it bottoms out
    near 0.10 at very large SEs), or never reaches p (a
    centre sitting on a band edge reaches only about 0.5
    however tight the interval).
    """
    from scipy.optimize import brentq

    mults = np.exp(np.linspace(np.log(0.02), np.log(60.0),
                               240))
    ses = se_ref * mults
    vals = [_analytic_decisive(theta_log, float(s), bounds)
            for s in ses]
    for i in range(len(ses) - 1):
        if vals[i] >= p > vals[i + 1]:
            return float(brentq(
                lambda s: _analytic_decisive(theta_log, s,
                                             bounds) - p,
                ses[i], ses[i + 1], xtol=1e-12))
    return None


def _extrapolated_design(comps: dict, best: dict,
                         theta_cons: float,
                         target: float,
                         cost_per_unit: float,
                         cost_per_draw: float,
                         bounds=DEFAULT_BOUNDS) -> dict | None:
    """Rough (n, R) beyond the grid that would reach the target.

    ``best`` is the best in-grid design dict. Returns the
    extrapolated design dict, or None when the target cannot
    be priced from this pilot's centre (no analytic crossing
    at the target, or the size needed passes the ladder
    cap). The construction is described in the section
    comment above; the returned dict is marked as an
    extrapolation in its fields and its basis.
    """
    se_best = float(best["se_log_ratio"])
    n_simulated = int(best["n_simulated_studies"])
    if n_simulated <= 0 or se_best <= 0:
        return None
    # A simulated read of exactly 0 in n_simulated studies is
    # priced at the half-count 0.5 / n_simulated, the standard
    # continuity read; the calibration below is rough either
    # way and says so.
    p_read = max(float(best["projected_decisive_probability"]),
                 0.5 / n_simulated)
    se_eff = _se_for_decisive(theta_cons, p_read, se_best,
                              bounds)
    se_tgt = _se_for_decisive(theta_cons, float(target),
                              se_best, bounds)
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
        "extrapolation: the analytic decisive curve at the "
        "conservative ratio, "
        + ("calibrated so it reproduces the best in-grid "
           "design's simulated decisive probability, "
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


def plan_study(df: pd.DataFrame, *,
               replicate_scope: str | None = None,
               bounds=DEFAULT_BOUNDS,
               target_decisive: float = 0.80,
               cost_per_unit: float = 1.0,
               cost_per_draw: float = 0.1,
               n_grid=None, r_grid=None,
               n_sim: int | None = None, quick: bool = False,
               level: float = CONSERVATIVE_LEVEL,
               seed: int = 20261205) -> dict:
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
    components, the pilot ratio and its conservative counterpart,
    and a table of candidate designs (n units per side x R draws
    per unit) with the projected 90% CI width for the log ratio
    (analytic, influence-function), two decisive probabilities —
    the point-based normal approximation at the pilot's ratio
    (reported for comparison) and the conservative simulated
    probability (studies simulated from the pilot's fitted
    components, centred at the conservative ratio, each read
    with the shipped gate; ``n_sim`` studies per design under
    ``seed``, Monte Carlo SE reported) — and a simple cost (both
    sides at the same design; cost = 2 * n * (cost_per_unit +
    R * cost_per_draw)). The cheapest design reaching
    ``target_decisive`` ON THE CONSERVATIVE SIMULATED
    probability is marked as the recommendation. When no grid
    design reaches the target, there is no recommendation: the
    document instead carries the best design in the grid (the
    highest conservative simulated probability, with its Monte
    Carlo SE) and a rough extrapolated (n x R) that would
    reach the target, marked as an extrapolation — neither is
    a recommendation. The conservative centre sits at the
    one-sided ``level`` (default 0.80). ``n_sim`` defaults to
    200 per design; ``quick=True`` lowers the default to 50
    for interactive use (an explicit ``n_sim`` always wins).
    This is a planning aid: it emits no verdict.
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
    if not (0.5 < float(level) < 1.0):
        raise Refusal("A5", "level must lie strictly between "
                            "0.5 and 1.0; it is the one-sided "
                            "level of the conservative centre, "
                            "and at or below 0.5 the centre is "
                            "the point read itself — the v0.2.0 "
                            "failure mode.")
    if n_sim is None:
        n_sim = QUICK_N_SIM if quick else DEFAULT_N_SIM
        simulation_mode = "quick" if quick else "full"
    else:
        simulation_mode = "full"
    if int(n_sim) < 20:
        raise Refusal("A5", "n_sim must be at least 20; a "
                            "simulated decisive probability from "
                            "fewer studies carries a Monte Carlo "
                            "SE too wide to price a design from.")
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
    # The pilot's own uncertainty on the log ratio, from the
    # sides' influence functions at the pilot's actual design —
    # the basis of the conservative centre.
    se_pilot = 0.5 * float(np.sqrt(
        _point_se_log_tau2(sides["real"]) ** 2
        + _point_se_log_tau2(sides["sim"]) ** 2))
    theta_cons = _conservative_log_ratio(
        theta, se_pilot, bounds=bounds,
        z=float(stats.norm.ppf(float(level))))
    ratio_cons = float(np.exp(theta_cons))
    # Simulated population: the real side at its fitted
    # components; the sim side's tau2 set so the population
    # ratio is the conservative ratio, its noise the pilot's
    # fitted sim noise.
    gen = {"real": (comps["real"]["tau2"],
                    comps["real"]["sigma2_per_draw"]),
           "sim": (comps["real"]["tau2"] * ratio_cons ** 2,
                   comps["sim"]["sigma2_per_draw"])}
    rng = np.random.default_rng(seed)
    designs = []
    sim_seconds = 0.0
    max_n, max_r = n_grid[-1], r_grid[-1]
    for n in n_grid:
        for r in r_grid:
            se = _log_ratio_se(comps, n, r)
            probs = _decisive_probability(theta, se, bounds=bounds,
                                          n_units=n)
            cost = 2.0 * n * (float(cost_per_unit)
                              + r * float(cost_per_draw))
            if probs["below_floor_A10"]:
                sim = {"accept": 0.0, "refine": 0.0, "decisive": 0.0,
                       "mc_se": 0.0, "n_simulated": 0}
            else:
                t0 = time.perf_counter()
                sim = _simulated_decisive(rng, n, r, gen, int(n_sim),
                                          bounds=bounds)
                sim_seconds += time.perf_counter() - t0
            designs.append({
                "n_units": int(n), "R": int(r),
                "se_log_ratio": se,
                "ci90_width_log": 2.0 * Z90 * se,
                "projected_decisive_probability": sim["decisive"],
                "projected_decisive_probability_mc_se":
                    sim["mc_se"],
                "projected_accept_probability": sim["accept"],
                "projected_refine_probability": sim["refine"],
                "n_simulated_studies": sim["n_simulated"],
                "projected_decisive_probability_point_based":
                    probs["decisive"],
                "projected_accept_probability_point_based":
                    probs["accept"],
                "projected_refine_probability_point_based":
                    probs["refine"],
                "below_floor_A10": probs["below_floor_A10"],
                "on_grid_edge": bool(n == max_n or r == max_r),
                "total_cost": float(cost),
                "reaches_target": bool(
                    sim["decisive"] >= float(target_decisive)),
            })
    reaching = [d for d in designs if d["reaches_target"]]
    recommended = None
    best_design = None
    extrapolated = None
    if reaching:
        best = min(reaching, key=lambda d: (d["total_cost"],
                                            d["n_units"], d["R"]))
        recommended = {"n_units": best["n_units"], "R": best["R"],
                       "total_cost": best["total_cost"],
                       "projected_decisive_probability":
                           best["projected_decisive_probability"],
                       "projected_decisive_probability_mc_se":
                           best["projected_decisive_probability_mc_se"],
                       "projected_decisive_probability_point_based":
                           best["projected_decisive_probability_point_based"],
                       "ci90_width_log": best["ci90_width_log"],
                       "on_grid_edge": best["on_grid_edge"],
                       "basis": "conservative simulated projection "
                                "(see projection_note)"}
    else:
        simulated = [d for d in designs
                     if not d["below_floor_A10"]] or designs
        top = max(simulated,
                  key=lambda d: (
                      d["projected_decisive_probability"],
                      -d["total_cost"], -d["n_units"], -d["R"]))
        best_design = {
            "n_units": top["n_units"], "R": top["R"],
            "total_cost": top["total_cost"],
            "projected_decisive_probability":
                top["projected_decisive_probability"],
            "projected_decisive_probability_mc_se":
                top["projected_decisive_probability_mc_se"],
            "projected_accept_probability":
                top["projected_accept_probability"],
            "projected_refine_probability":
                top["projected_refine_probability"],
            "ci90_width_log": top["ci90_width_log"],
            "on_grid_edge": top["on_grid_edge"],
            "basis": "best design in the grid by the "
                     "conservative simulated decisive "
                     "probability — not a recommendation: no "
                     "grid design reached the target"}
        extrapolated = _extrapolated_design(
            comps, top, theta_cons, float(target_decisive),
            float(cost_per_unit), float(cost_per_draw),
            bounds=bounds)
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
        "pilot_log_ratio_se": se_pilot,
        "conservative": {
            "level_one_sided": float(level),
            "log_ratio": theta_cons,
            "ratio": ratio_cons,
            "definition": "the end of the pilot's interval for "
                          "the log ratio (pilot estimate +- "
                          "z * influence-function SE, z at the "
                          "stated one-sided level) closest to "
                          "the nearest equivalence-band edge; "
                          "the simulated decisive projections "
                          "are centred here, not at the pilot's "
                          "point ratio"},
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
        "simulation": {
            "n_sim_per_design": int(n_sim),
            "mode": simulation_mode,
            "seed": int(seed),
            "gate_n_boot": _GATE_N_BOOT,
            "runtime_seconds": float(sim_seconds),
            "basis": "per design, n_sim studies simulated from "
                     "the pilot's fitted components, centred "
                     "at the conservative ratio, generated at "
                     "the unit level (unit means and noise "
                     "terms) and read with the shipped gate "
                     "(bootstrap interval, boundary rule, cut "
                     "regimes, A9/A10 screens, directional "
                     "decision); designs below the gate's unit "
                     "floor are not simulated — their decisive "
                     "probability is 0 by construction"},
        "designs": designs,
        "recommendation_status": ("recommended"
                                  if recommended is not None
                                  else "no_recommendation"),
        "recommended_design": recommended,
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
        out["best_design"] = best_design
        out["extrapolated_design"] = extrapolated
    return _round(out)


def render_planner_markdown(plan: dict) -> str:
    """Render a planner document as short markdown.

    Every number printed is exactly the (rounded) number in the
    JSON document, as with the report rendering.
    """
    def f(x):
        return str(x)

    cons = plan["conservative"]
    sim = plan["simulation"]
    lines = [
        "# spreadgate study planner",
        "",
        "## Pilot",
        f"pilot spread ratio (sim/real): {f(plan['pilot_ratio'])}",
        f"pilot log-ratio SE: {f(plan['pilot_log_ratio_se'])}",
        f"conservative ratio (one-sided level "
        f"{f(cons['level_one_sided'])}, the interval end nearest "
        f"the band edge): {f(cons['ratio'])}",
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
            "probability on the conservative simulated "
            "projection, so there is no recommendation; the "
            "best design in the grid and a rough extrapolated "
            "size follow, and neither is a recommendation.")
        bd = plan["best_design"]
        lines += [
            f"best design in the grid (not a recommendation): "
            f"n_units {f(bd['n_units'])} per side x R "
            f"{f(bd['R'])} draws per unit",
            f"its projected decisive probability (conservative, "
            f"simulated): "
            f"{f(bd['projected_decisive_probability'])} "
            f"(Monte Carlo SE "
            f"{f(bd['projected_decisive_probability_mc_se'])})",
            f"its projected 90% CI width (log ratio): "
            f"{f(bd['ci90_width_log'])}",
            f"its total cost: {f(bd['total_cost'])}",
        ]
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
                "conservative centre (the size needed passes "
                "the extrapolation ladder's cap, or the centre "
                "sits where no interval reaches the target); a "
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
            f"projected decisive probability (conservative, "
            f"simulated): "
            f"{f(rec['projected_decisive_probability'])} "
            f"(Monte Carlo SE "
            f"{f(rec['projected_decisive_probability_mc_se'])})",
            f"projected decisive probability (point-based, for "
            f"comparison): "
            f"{f(rec['projected_decisive_probability_point_based'])}",
            f"projected 90% CI width (log ratio): "
            f"{f(rec['ci90_width_log'])}",
            f"total cost: {f(rec['total_cost'])}",
        ]
        if rec["on_grid_edge"]:
            lines.append(
                "note: the recommended design sits on the grid "
                "edge (the largest n_units or R in the grid) — "
                "the grid, not the cost model, bounded this "
                "choice; pass wider n_grid / r_grid to look "
                "beyond it.")
    lines += [
        f"cost model: {f(plan['cost_model']['cost_per_unit'])} per "
        f"unit, {f(plan['cost_model']['cost_per_draw'])} per draw "
        "(both sides at the same design)",
        f"simulation: {f(sim['n_sim_per_design'])} studies per "
        f"design, seed {f(sim['seed'])}, gate bootstrap "
        f"{f(sim['gate_n_boot'])}, runtime "
        f"{f(sim['runtime_seconds'])} seconds, mode "
        f"{f(sim['mode'])}",
        "",
        "## Candidate designs",
    ]
    for d in plan["designs"]:
        lines.append(
            f"n_units {f(d['n_units'])}, R {f(d['R'])}: projected "
            f"decisive probability "
            f"{f(d['projected_decisive_probability'])} (accept "
            f"{f(d['projected_accept_probability'])}, refine "
            f"{f(d['projected_refine_probability'])}, Monte Carlo "
            f"SE {f(d['projected_decisive_probability_mc_se'])}, "
            f"point-based "
            f"{f(d['projected_decisive_probability_point_based'])}), "
            f"90% CI width (log) {f(d['ci90_width_log'])}, cost "
            f"{f(d['total_cost'])}")
    lines += ["", plan["projection_note"], "",
              plan["what_this_is_not"]]
    for w in plan["warnings"]:
        lines += ["", f"warning: {w}"]
    return "\n".join(lines) + "\n"
