"""Known-truth recovery suite for F1 (and the F3 interval check).

Reproducible: every regime has a fixed base seed and per-replication
seeds derived from it. Each regime runs M Monte Carlo replications;
in each, data are generated with a known true spread ratio, the
package's F1 is run end to end, and we record whether an interval
was produced, whether it covers the true log ratio, and what gate
verdict the directional table returns.

Pass standard: for a regime where intervals
are shipped, coverage of the nominal 90% interval must fall in
[88%, 92%] (+-2pp) among produced intervals, with a refusal rate
<= 5% and a wrong decisive verdict rate (accept when the truth is
outside the bounds, or refine when it is inside) <= 2%. A regime
that fails is CUT: the package refuses in that regime (detection
encoded in spreadgate.f1) and the suite verifies the refusal. Cut
regimes are also run in audit mode (apply_cuts=False) so the table
shows the coverage that justified the cut.

Usage:
    python run_recovery.py [--regimes a,b] [--M 1000] [--boot 1000]
                           [--audit] [--f3] [--write]
--write writes results.json and RESULTS.md next to this script.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "src"))

from spreadgate import Refusal, decide_gate, f1_corrected_spread  # noqa: E402
from spreadgate.report import FEW_UNITS_FLOOR, HEAVY_TAIL_KURTOSIS  # noqa: E402

BOUNDS = (0.80, 1.25)
NOMINAL = 0.90


# ------------------------------------------------------------------
# Data-generating processes. Each returns (df, true_ratio).
# ------------------------------------------------------------------

def _long(rows_a, rows_b):
    rows = {"unit_id": [], "source": [], "replicate": [], "value": []}
    for source, arr in (("real", rows_a), ("sim", rows_b)):
        n, R = arr.shape
        for i in range(n):
            for k in range(R):
                rows["unit_id"].append(i)
                rows["source"].append(source)
                rows["replicate"].append(k)
                rows["value"].append(float(arr[i, k]))
    return pd.DataFrame(rows)


def _normal_side(rng, n, R, tau, sig):
    a = rng.normal(0, tau, n)
    return a[:, None] + rng.normal(0, sig, (n, R))


def dgp_balanced(rng):
    return _long(_normal_side(rng, 200, 5, 1.0, 1.0),
                 _normal_side(rng, 200, 5, 0.85, 1.0)), 0.85


def dgp_crossed(rng):
    n, R = 150, 6
    out = []
    for tau in (1.0, 0.75):
        a = rng.normal(0, tau, n)
        c = rng.normal(0, 0.9, R)  # seed effects shared across units
        out.append(a[:, None] + c[None, :]
                   + rng.normal(0, 0.7, (n, R)))
    return _long(out[0], out[1]), 0.75


def _clipped_mean(m, s, lo, hi):
    a, b = (lo - m) / s, (hi - m) / s
    return (lo * stats.norm.cdf(a) + hi * (1 - stats.norm.cdf(b))
            + m * (stats.norm.cdf(b) - stats.norm.cdf(a))
            - s * (stats.norm.pdf(b) - stats.norm.pdf(a)))


def _bounded_truth(mu_r, tau_r, mu_s, tau_s, sig, lo=0.0, hi=10.0):
    grid = np.linspace(-6, 6, 4001)
    taus = []
    for mu, tau in ((mu_r, tau_r), (mu_s, tau_s)):
        a = grid * tau
        w = stats.norm.pdf(grid)
        ey = _clipped_mean(mu + a, sig, lo, hi)
        mean = np.trapezoid(ey * w, grid)
        var = np.trapezoid((ey - mean) ** 2 * w, grid)
        taus.append(var)
    return float(np.sqrt(taus[1] / taus[0]))


def dgp_bounded_shift(rng):
    n, R, sig = 200, 5, 1.5
    real = np.clip(7.5 + _normal_side(rng, n, R, 1.2, sig), 0, 10)
    sim = np.clip(9.0 + _normal_side(rng, n, R, 1.0, sig), 0, 10)
    return _long(real, sim), _bounded_truth(7.5, 1.2, 9.0, 1.0, sig)


def dgp_r2_high_share(rng):
    return _long(_normal_side(rng, 200, 2, 0.35, 2.0),
                 _normal_side(rng, 200, 2, 0.30, 2.0)), 0.30 / 0.35


def dgp_tau2_near_zero(rng):
    return _long(_normal_side(rng, 200, 5, 1.0, 1.0),
                 _normal_side(rng, 200, 5, np.sqrt(0.03), 1.0)), \
        np.sqrt(0.03)


def dgp_unbalanced(rng):
    return _unbalanced_impl(rng, 200), 0.85


def dgp_few_units(rng):
    return _long(_normal_side(rng, 20, 5, 1.0, 1.0),
                 _normal_side(rng, 20, 5, 0.9, 1.0)), 0.9


def dgp_many_units(rng):
    # True ratio 0.85, deliberately NOT on a gate bound: an earlier
    # version put the truth exactly on the 0.8 bound, where the
    # wrong-decisive rate measures the boundary, not error.
    return _long(_normal_side(rng, 500, 3, 1.0, 1.0),
                 _normal_side(rng, 500, 3, 0.85, 1.0)), 0.85


def dgp_heavy_tailed(rng):
    n, R = 200, 5
    sides = []
    for tau, sig in ((1.0, 1.0), (0.85, 1.0)):
        a = tau * rng.standard_t(3, n) / np.sqrt(3.0)
        e = sig * rng.standard_t(5, (n, R)) / np.sqrt(5.0 / 3.0)
        sides.append(a[:, None] + e)
    return _long(sides[0], sides[1]), 0.85


def dgp_seed_share_zero(rng):
    return _long(_normal_side(rng, 200, 5, 1.0, 0.1),
                 _normal_side(rng, 200, 5, 0.85, 0.1)), 0.85


def _likert_truth():
    # Population truth on the observed (rounded, clipped) scale via
    # one large seeded simulation: unit expected values are unit
    # means over 200 replicates for 20,000 units.
    rng = np.random.default_rng(20261205)
    taus = []
    for mu, tau in ((4.2, 0.7), (4.5, 0.6)):
        a = rng.normal(0, tau, 20000)
        vals = np.clip(np.round(mu + a[:, None]
                                + rng.normal(0, 0.8, (20000, 200))),
                       1, 5)
        m = vals.mean(axis=1)
        noise = vals.var(axis=1, ddof=1).mean() / 200
        taus.append(np.var(m, ddof=1) - noise)
    return float(np.sqrt(taus[1] / taus[0]))


_LIKERT_TRUTH = None


def dgp_likert(rng):
    global _LIKERT_TRUTH
    if _LIKERT_TRUTH is None:
        _LIKERT_TRUTH = _likert_truth()
    n, R = 200, 5
    real = np.clip(np.round(4.2 + _normal_side(rng, n, R, 0.7, 0.8)),
                   1, 5)
    sim = np.clip(np.round(4.5 + _normal_side(rng, n, R, 0.6, 0.8)),
                  1, 5)
    return _long(real, sim), _LIKERT_TRUTH


def dgp_cluster(rng):
    n, R, cs = 200, 4, 5
    sides = []
    for tau in (0.6, 0.5):
        cl = rng.normal(0, 0.8, n // cs)
        a = np.repeat(cl, cs) + rng.normal(0, tau, n)
        sides.append(a[:, None] + rng.normal(0, 0.8, (n, R)))
    truth = np.sqrt((0.5 ** 2 + 0.8 ** 2) / (0.6 ** 2 + 0.8 ** 2))
    return _long(sides[0], sides[1]), float(truth)


def dgp_paired_units(rng):
    """Same physical units on both sides (paired F1 path).

    Real unit effects a_i (tau = 1); sim unit effects share the
    unit trait (correlation 0.6) with tau = 0.85. Both sides carry
    R = 5 replicates with unit-level noise 1.0. True ratio 0.85.
    The percentile interval here is the paired unit-resampling
    path (one shared unit draw for both sides).
    """
    n, R = 200, 5
    a = rng.normal(0, 1.0, n)
    z = rng.normal(0, 1.0, n)
    a_sim = 0.85 * (0.6 * a + 0.8 * z)
    real = a[:, None] + rng.normal(0, 1.0, (n, R))
    sim = a_sim[:, None] + rng.normal(0, 1.0, (n, R))
    return _long(real, sim), 0.85


def dgp_reference_summary(rng):
    """Reference-summary F1 path (the Keough demo's mode).

    The real side exists only as a published summary: a sample of
    n_ref = 400 draws from the reference population (SD 1.0) whose
    sample SD and n are passed to F1. The sim side is rows with
    replicates (n = 200, R = 5, tau = 0.85, noise 1.0). Returns
    (df_sim_only, true_ratio, reference_sd, reference_n); the true
    ratio is against the reference population SD, 0.85 / 1.0.
    """
    n_ref = 400
    ref_sample = rng.normal(0, 1.0, n_ref)
    reference_sd = float(np.std(ref_sample, ddof=1))
    sim = _normal_side(rng, 200, 5, 0.85, 1.0)
    n, R = sim.shape
    rows = {"unit_id": [], "source": [], "replicate": [], "value": []}
    for i in range(n):
        for k in range(R):
            rows["unit_id"].append(i)
            rows["source"].append("sim")
            rows["replicate"].append(k)
            rows["value"].append(float(sim[i, k]))
    return pd.DataFrame(rows), 0.85, reference_sd, n_ref


def dgp_boundary_large_n(rng):
    # Boundary zone at large n: both sides' tau2 (1.0, 0.72) sit
    # below the seed-noise floor (sigma^2/R = 4/3) at R = 3, but
    # n = 1000 makes the estimates precise. The blanket boundary
    # rule refused every such dataset; the precision-based rule
    # ships. Truth 0.85.
    return _long(_normal_side(rng, 1000, 3, 1.0, 2.0),
                 _normal_side(rng, 1000, 3, 0.85, 2.0)), 0.85


def dgp_boundary_moderate_n(rng):
    # The same boundary design at n = 300: the estimates are not
    # precise enough to resolve the boundary, and with the rule
    # off the interval under-covers (~78-83%). The precision-based
    # rule refuses. Truth 0.85.
    return _long(_normal_side(rng, 300, 3, 1.0, 2.0),
                 _normal_side(rng, 300, 3, 0.85, 2.0)), 0.85


def dgp_near_bound_low(rng):
    # Near-bound truth 0.78 (just outside the 0.80 bound),
    # n = 200, R = 5. False accepts are read against the nominal
    # 5% TOST size, not the 2% standard-distance bar (see
    # VALIDATION.md).
    return _long(_normal_side(rng, 200, 5, 1.0, 1.0),
                 _normal_side(rng, 200, 5, 0.78, 1.0)), 0.78


def dgp_near_bound_low_n500(rng):
    return _long(_normal_side(rng, 500, 5, 1.0, 1.0),
                 _normal_side(rng, 500, 5, 0.78, 1.0)), 0.78


def dgp_near_bound_high(rng):
    # Near-bound truth 1.30 (just outside the 1.25 bound).
    return _long(_normal_side(rng, 200, 5, 1.0, 1.0),
                 _normal_side(rng, 200, 5, 1.30, 1.0)), 1.30


# --- v0.1.1 confirmatory regimes (frozen list, added before the run)

def dgp_at_bound_low(rng):
    # Truth exactly ON the 0.80 bound, n = 200, R = 5. Accept
    # rates here are read against the nominal 5% TOST size, not
    # the 2% standard-distance bar.
    return _long(_normal_side(rng, 200, 5, 1.0, 1.0),
                 _normal_side(rng, 200, 5, 0.80, 1.0)), 0.80


def dgp_at_bound_high(rng):
    # Truth exactly ON the 1.25 bound, n = 200, R = 5.
    return _long(_normal_side(rng, 200, 5, 1.0, 1.0),
                 _normal_side(rng, 200, 5, 1.25, 1.0)), 1.25


def dgp_units_n60(rng):
    # Evidence for the 100-unit gate floor (A10 abstains here).
    return _long(_normal_side(rng, 60, 5, 1.0, 1.0),
                 _normal_side(rng, 60, 5, 0.85, 1.0)), 0.85


def dgp_units_n80(rng):
    return _long(_normal_side(rng, 80, 5, 1.0, 1.0),
                 _normal_side(rng, 80, 5, 0.85, 1.0)), 0.85


def dgp_lognormal(rng):
    # Lognormal unit effects, sigma_log = 0.5, standardised to
    # SD = tau; n = 200, R = 5, noise sigma = 1.0. Truth 0.85.
    s = 0.5
    sd = np.sqrt((np.exp(s ** 2) - 1.0) * np.exp(s ** 2))
    sides = []
    for tau in (1.0, 0.85):
        z = rng.normal(0, 1.0, 200)
        a = tau * (np.exp(s * z) - np.exp(s ** 2 / 2.0)) / sd
        sides.append(a[:, None] + rng.normal(0, 1.0, (200, 5)))
    return _long(sides[0], sides[1]), 0.85


def dgp_boundary_n600_r4(rng):
    # Boundary design at a new size: n = 600, R = 4, sigma = 2.0.
    return _long(_normal_side(rng, 600, 4, 1.0, 2.0),
                 _normal_side(rng, 600, 4, 0.85, 2.0)), 0.85


def dgp_unbalanced_n150(rng):
    return _unbalanced_impl(rng, 150), 0.85


def _unbalanced_impl(rng, n):
    sides = []
    for tau, sig0 in ((1.0, 0.6), (0.85, 1.4)):
        a = rng.normal(0, tau, n)
        vals = []
        for i in range(n):
            R = int(rng.integers(2, 11))
            sig_i = sig0 * (0.5 + (i % 5) / 4.0)
            vals.append(a[i] + rng.normal(0, sig_i, R))
        sides.append(vals)
    rows = {"unit_id": [], "source": [], "replicate": [],
            "value": []}
    for source, side in (("real", sides[0]), ("sim", sides[1])):
        for i, v in enumerate(side):
            for k, x in enumerate(v):
                rows["unit_id"].append(i)
                rows["source"].append(source)
                rows["replicate"].append(k)
                rows["value"].append(float(x))
    return pd.DataFrame(rows)


# --- v0.1.2 mixed-R regimes (frozen before the run; see RESULTS.md)

def _mixed_r_impl(rng, sig):
    # 200 units per side; half the units have R = 1 (the
    # imputation path), half R = 5. True ratio 0.85.
    rows = {"unit_id": [], "source": [], "replicate": [],
            "value": []}
    for source, tau in (("real", 1.0), ("sim", 0.85)):
        a = rng.normal(0, tau, 200)
        for i in range(200):
            R = 1 if i < 100 else 5
            for k, x in enumerate(a[i] + rng.normal(0, sig, R)):
                rows["unit_id"].append(i)
                rows["source"].append(source)
                rows["replicate"].append(k)
                rows["value"].append(float(x))
    return pd.DataFrame(rows), 0.85


def dgp_mixed_r_normal(rng):
    return _mixed_r_impl(rng, 1.0)


def dgp_mixed_r_high_noise(rng):
    return _mixed_r_impl(rng, 1.5)


REGIMES = {
    # Riskiest first.
    "crossed_seeds": dgp_crossed,
    "bounded_outcome_mean_shift": dgp_bounded_shift,
    "r2_at_high_seed_share": dgp_r2_high_share,
    "tau2_near_zero": dgp_tau2_near_zero,
    # Remaining regimes.
    "balanced_normal": dgp_balanced,
    "unbalanced_heteroscedastic": dgp_unbalanced,
    "few_units_n20": dgp_few_units,
    "many_units_n500": dgp_many_units,
    "heavy_tailed": dgp_heavy_tailed,
    "seed_share_zero": dgp_seed_share_zero,
    "likert_ceiling_piled": dgp_likert,
    "cluster_correlated_units": dgp_cluster,
    # Percentile-path regimes (added in a follow-up run): the
    # percentile interval is also shipped on these two paths,
    # which were not named suite regimes in the first run.
    "paired_units_percentile": dgp_paired_units,
    "reference_summary_percentile": dgp_reference_summary,
    # v0.1.0 additions: the boundary rule at two sample sizes
    # (fix: the rule must depend on precision, not only on the
    # floor) and near-bound truths for the decisive-error bar.
    "boundary_large_n": dgp_boundary_large_n,
    "boundary_moderate_n": dgp_boundary_moderate_n,
    "near_bound_low_078": dgp_near_bound_low,
    "near_bound_low_078_n500": dgp_near_bound_low_n500,
    "near_bound_high_130": dgp_near_bound_high,
    # v0.1.1 confirmatory additions (frozen before the run).
    "at_bound_low_080": dgp_at_bound_low,
    "at_bound_high_125": dgp_at_bound_high,
    "units_n60": dgp_units_n60,
    "units_n80": dgp_units_n80,
    "lognormal_unit_effects": dgp_lognormal,
    "boundary_n600_r4": dgp_boundary_n600_r4,
    "unbalanced_n150": dgp_unbalanced_n150,
    # v0.1.2 mixed-R additions (frozen before the run).
    "mixed_r_normal": dgp_mixed_r_normal,
    "mixed_r_high_noise": dgp_mixed_r_high_noise,
}

#: Regimes whose F1 call needs non-default arguments.
REGIME_MODES = {
    "paired_units_percentile": "paired",
    "reference_summary_percentile": "reference",
}

# v0.1.1 confirmatory run: FRESH base seeds (the 20261205 series
# tuned the frozen cut-offs and is not reused), and separate
# random streams for the data generator and the package bootstrap:
# per replication, SeedSequence(base + m).spawn(2) gives the data
# stream and the bootstrap stream independently.
BASE_SEEDS = {name: 20270101 + 1000 * (i + 1)
              for i, name in enumerate(REGIMES)}


def run_regime(name, M, n_boot, audit=False, base_seed=None):
    dgp = REGIMES[name]
    base = BASE_SEEDS[name] if base_seed is None else base_seed
    truth = None
    produced = covered = refused = wrong_decisive = 0
    gated = covered_gated = 0
    verdicts = {}
    methods = {}
    mode = REGIME_MODES.get(name, "standard")
    for m in range(M):
        data_ss, boot_ss = np.random.SeedSequence(base + m).spawn(2)
        rng = np.random.default_rng(data_ss)
        boot_seed = int(boot_ss.generate_state(1)[0])
        extra = {}
        if mode == "reference":
            df, truth, ref_sd, ref_n = dgp(rng)
            extra = {"reference_sd": ref_sd, "reference_n": ref_n}
        else:
            df, truth = dgp(rng)
        if mode == "paired":
            extra = {"paired": True}
        log_truth = np.log(truth)
        try:
            out = f1_corrected_spread(
                df, replicate_scope="seed_only", n_boot=n_boot,
                seed=boot_seed, apply_cuts=not audit,
                boundary_rule=not audit, **extra)
        except Refusal:
            refused += 1
            verdicts["refused_exception"] = \
                verdicts.get("refused_exception", 0) + 1
            continue
        if out["status"] == "refused":
            refused += 1
            code = out["refusal"]["code"]
            verdicts[f"refused_{code}"] = verdicts.get(
                f"refused_{code}", 0) + 1
            continue
        produced += 1
        lo, hi = out["ci90_log"]
        is_covered = lo <= log_truth <= hi
        if is_covered:
            covered += 1
        methods[out["interval_method"]] = methods.get(
            out["interval_method"], 0) + 1
        comps = out["components"]
        if out.get("crossed_unresolved"):
            v = "abstain_A4"  # shipped gating: A4 abstention
            verdicts[v] = verdicts.get(v, 0) + 1
            continue
        kurt = out.get("unit_mean_excess_kurtosis") or {}
        if any(v is not None and v > HEAVY_TAIL_KURTOSIS
               for v in kurt.values()):
            v = "abstain_A9"  # shipped gating: heavy-tail screen
            verdicts[v] = verdicts.get(v, 0) + 1
            continue
        if min(comps["real"]["n_units"],
               comps["sim"]["n_units"]) < FEW_UNITS_FLOOR:
            v = "abstain_A10"  # shipped gating: few-units floor
            verdicts[v] = verdicts.get(v, 0) + 1
            continue
        gated += 1
        if is_covered:
            covered_gated += 1
        dec = decide_gate(out["ratio"], out["ci90_log"], bounds=BOUNDS,
                          real_corrected=comps["real"]["corrected"],
                          sim_corrected=comps["sim"]["corrected"])
        v = dec["verdict"]
        verdicts[v] = verdicts.get(v, 0) + 1
        inside = BOUNDS[0] <= truth <= BOUNDS[1]
        if (v == "accept" and not inside) or (v == "refine" and inside):
            wrong_decisive += 1
    def _se(p, denom):
        return (float(np.sqrt(p * (1 - p) / denom))
                if p is not None and denom else None)

    cov_p = covered / produced if produced else None
    wd_p = wrong_decisive / M
    ref_p = refused / M
    return {
        "regime": name, "M": M, "audit_mode": audit,
        "true_ratio": truth,
        "produced": produced, "refused": refused,
        "refusal_rate": ref_p, "refusal_mc_se": _se(ref_p, M),
        "coverage_among_produced": cov_p,
        "coverage_mc_se": _se(cov_p, produced),
        "wrong_decisive_mc_se": _se(wd_p, M),
        "coverage_among_gated": (covered_gated / gated
                                 if gated else None),
        "gated": gated,
        "coverage_counting_refusals_as_misses": covered / M,
        "wrong_decisive_rate": wrong_decisive / M,
        "verdicts": verdicts, "interval_methods": methods,
    }


def f3_validation(M=500, n_units=300, n_cal=100):
    """Coverage of the shipped F3 interval construction at n_cal.

    The construction is spreadgate.f3.outer_bootstrap_interval
    (outer unit bootstrap of the curve point; the curve point is
    the mean over single calibration draws of the bias-corrected
    rectified variance). DGP: paired units, y = a + noise
    (Var(y) = 1.25 exactly), f = 0.8 a + noise. The curve ships
    the interval only if this check lands in [88%, 92%] in both
    regimes (see spreadgate.f3.F3_INTERVALS_VALIDATED).
    """
    from spreadgate.f3 import outer_bootstrap_interval
    true_var = 1.25
    hits = done = 0
    for m in range(M):
        rng = np.random.default_rng(777000 + m)
        a = rng.normal(0, 1.0, n_units)
        y = a + rng.normal(0, 0.5, n_units)
        f = 0.8 * a + rng.normal(0, 0.6, n_units)
        lo, hi = outer_bootstrap_interval(y, f, n_cal, rng)
        done += 1
        if lo <= true_var <= hi:
            hits += 1
    return {"regime": "f3_outer_bootstrap_interval",
            "M": done, "n_units": n_units, "n_calibration": n_cal,
            "true_variance": true_var,
            "coverage": hits / done if done else None,
            "shipped_intervals": "validated_only_if_in_band"}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--regimes", default=None)
    ap.add_argument("--M", type=int, default=1000)
    ap.add_argument("--boot", type=int, default=1000)
    ap.add_argument("--audit", action="store_true",
                    help="run selected regimes with cuts disabled")
    ap.add_argument("--f3", action="store_true")
    ap.add_argument("--f3-M", type=int, default=500)
    ap.add_argument("--write", action="store_true")
    ap.add_argument("--base-seed", type=int, default=None,
                    help="override the regime base seed (fresh-seed "
                         "label runs; see RESULTS.md)")
    ap.add_argument("--out", default=None,
                    help="write results JSON to this path instead "
                         "of results.json")
    args = ap.parse_args()
    names = (args.regimes.split(",") if args.regimes
             else list(REGIMES))
    results = []
    for name in names:
        t0 = time.time()
        r = run_regime(name, args.M, args.boot, audit=args.audit,
                       base_seed=args.base_seed)
        if args.base_seed is not None:
            r["base_seed"] = args.base_seed
        r["seconds"] = round(time.time() - t0, 1)
        results.append(r)
        print(json.dumps(r), flush=True)
    if args.f3:
        # Two named regimes: the regime of the original failed
        # check (paired n = 300, calibration n = 100) and a small-
        # calibration regime (paired n = 300, calibration n = 50).
        for n_cal in (100, 50):
            t0 = time.time()
            r = f3_validation(M=args.f3_M, n_units=300, n_cal=n_cal)
            r["seconds"] = round(time.time() - t0, 1)
            results.append(r)
            print(json.dumps(r), flush=True)
    if args.write or args.out:
        out_path = Path(args.out) if args.out else HERE / "results.json"
        out_path.write_text(json.dumps(
            {"generated_by": "run_recovery.py", "results": results},
            indent=2))
        print(f"wrote {out_path}")


if __name__ == "__main__":
    main()
