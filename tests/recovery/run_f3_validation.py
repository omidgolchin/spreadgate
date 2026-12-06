"""F3 Wald interval validation runner (v0.1.1, implementation only).

Target: the true Var(y). Each replication draws a FRESH population
sample (not subsamples of one fixed sample): N = 1000 paired sim
units are drawn fresh, a calibration sample of size n is taken from
them, the PPI-style Wald interval from
``spreadgate.f3.rectified_variance`` (candidate interval) is
computed, and coverage against the true Var(y) is recorded.

Regimes: n in {50, 100, 300}, N = 1000, M = 2000 by default
(``--M`` parameterizable). Prints coverage + Monte Carlo SE per
regime. The interval ships only if ALL THREE regimes land in
[88%, 92%] (see VALIDATION.md).

DGP: a ~ N(0, 1); y = a + N(0, 0.5) so Var(y) = 1.25 exactly;
f = 0.8*a + N(0, 0.6).

Usage:
    python run_f3_validation.py [--M 2000] [--seed 20261206]
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "src"))

from spreadgate.f3 import rectified_variance  # noqa: E402

TRUE_VAR = 1.25
N_FULL = 1000
N_GRID = (50, 100, 300)


def run_regime(n_cal, M, seed):
    hits = 0
    for m in range(M):
        rng = np.random.default_rng(seed + 100000 * n_cal + m)
        # Fresh population draws per replication.
        a = rng.normal(0, 1.0, N_FULL)
        y = a + rng.normal(0, 0.5, N_FULL)
        f = 0.8 * a + rng.normal(0, 0.6, N_FULL)
        cal = rng.choice(N_FULL, size=n_cal, replace=False)
        rv = rectified_variance(y[cal], f[cal], f)
        lo, hi = rv["wald_interval_candidate"]
        if lo <= TRUE_VAR <= hi:
            hits += 1
    cov = hits / M if M else float("nan")
    mc_se = float(np.sqrt(cov * (1 - cov) / M)) if M else float("nan")
    return {"n_calibration": n_cal, "N": N_FULL, "M": M,
            "true_var": TRUE_VAR, "coverage": cov, "mc_se": mc_se,
            "hits": hits}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--M", type=int, default=2000)
    ap.add_argument("--seed", type=int, default=20261206)
    args = ap.parse_args()
    for n_cal in N_GRID:
        r = run_regime(n_cal, args.M, args.seed)
        print(f"n={r['n_calibration']} N={r['N']} M={r['M']} "
              f"coverage={r['coverage']:.4f} mc_se={r['mc_se']:.4f} "
              f"hits={r['hits']}", flush=True)


if __name__ == "__main__":
    main()
