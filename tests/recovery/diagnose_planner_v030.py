"""Diagnosis of the v0.3.0 planner assurance gaps (0.5.0 round).

Reuses the v0.3.0 regimes and frozen seeds so every pilot is
the exact pilot the validation planned from, and the logged
per-replication records in notes-internal/runs/ supply the
reported assurance and realised verdicts. For each pilot that
got a recommendation, this script computes, at the recommended
design and the validation simulation shape (12 draws; studies
per draw halved to 10 for the re-pricing, which keeps regime
mean gaps precise while halving cost):

- fresh assurance: same pilot fit, fresh draws and studies.
  reported - fresh prices Monte Carlo noise in the pick
  (winner's curse: the cheapest design over 0.80 was chosen
  partly because its estimate came out high).
- truth-centred assurance: draws centred at the TRUE log
  ratio with the pilot's SE, components at the pilot fit.
  fresh - truth-centred prices pilot error / selection on a
  lucky pilot; truth-centred - oracle prices the estimand
  gap (assurance averages over pilot uncertainty, the bar
  reads one fixed truth).
- oracle decisive probability: studies simulated at the TRUE
  components and true ratio, read with the shipped gate
  (per regime x design, 1000 studies, mapped back to pilots).
- components-drawn assurance (opposite_side, pilot_error,
  near_edge, mixed_r): parametric bootstrap of the whole
  pilot fit — each draw simulates a pilot from the fitted
  population, refits, and prices studies at the refit
  components and ratio. components-drawn - fresh prices
  holding variance components fixed.

Pilot SE coverage (hypothesis: IF SE too small) needs no
simulation: it is read off the logged pilot ratios and SEs.

Usage:
    python diagnose_planner_v030.py --regime J
    python diagnose_planner_v030.py --oracle
    python diagnose_planner_v030.py --summarize

Appends one JSON line per pilot to
notes-internal/runs/planner_diag_reg<J>.log; restart-safe.
"""
from __future__ import annotations

import argparse
import glob
import json
import math
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "src"))
sys.path.insert(0, str(HERE))

from run_planner_validation_v030 import (  # noqa: E402
    PILOT_BASE, REGIMES, _df_mixed_pilot, _df_uniform,
    _draw_pilot)

from spreadgate.planner import (  # noqa: E402
    _assurance_simulation, _pilot_fit, _pilot_log_ratio,
    _simulated_decisive)

RUNS = HERE.parents[1] / "notes-internal" / "runs"
N_DRAWS = 12
STUDIES = 10
H3_REGIMES = {"opposite_side", "pilot_error", "near_edge",
              "mixed_r"}
DIAG_BASE = 20610101


def _logged():
    rows = []
    for p in sorted(glob.glob(
            str(RUNS / "planner_v030_reg*_main_full.log"))):
        for line in open(p):
            if line.strip():
                rows.append(json.loads(line))
    return rows


def _pilot_pop_from_comps(pop, comps, theta):
    """Population dict matching the pilot fit, for resampling
    pilots of the regime's shape."""
    return {
        "tau_real": math.sqrt(comps["real"]["tau2"]),
        "sig_real": math.sqrt(comps["real"]["sigma2_per_draw"]),
        "tau_sim": math.sqrt(comps["real"]["tau2"])
        * math.exp(theta),
        "sig_sim": math.sqrt(comps["sim"]["sigma2_per_draw"]),
        "pilot_n": pop["pilot_n"], "pilot_R": pop["pilot_R"],
        "pilot_mixed_r": pop["pilot_mixed_r"]}


def _components_drawn_assurance(rng, pop, comps, theta,
                                n_units, R):
    """Assurance with the whole pilot fit bootstrapped."""
    boot_pop = _pilot_pop_from_comps(pop, comps, theta)
    shares = []
    for _ in range(N_DRAWS):
        pilot_star = _draw_pilot(rng, boot_pop)
        try:
            sides, comps_star, _, _ = _pilot_fit(
                pilot_star, "seed_only")
            _, theta_star, _ = _pilot_log_ratio(sides,
                                                comps_star)
        except Exception:
            continue
        gen = {
            "real": (comps_star["real"]["tau2"],
                     comps_star["real"]["sigma2_per_draw"]),
            "sim": (comps_star["real"]["tau2"]
                    * math.exp(2 * theta_star),
                    comps_star["sim"]["sigma2_per_draw"])}
        res = _simulated_decisive(rng, n_units, R, gen, STUDIES)
        shares.append(res["decisive"])
    if not shares:
        return None
    return float(np.mean(shares))


def diagnose_regime(j):
    pop = REGIMES[j]
    logged = {r["m"]: r for r in _logged()
              if r["regime"] == pop["name"]}
    log_path = RUNS / f"planner_diag_reg{j}.log"
    done = set()
    if log_path.exists():
        for line in log_path.read_text().splitlines():
            if line.strip():
                done.add(json.loads(line)["m"])
    with open(log_path, "a") as fh:
        for m in sorted(logged):
            if m in done:
                continue
            rec = logged[m]
            if rec["recommended"] is None:
                continue
            t0 = time.time()
            children = np.random.SeedSequence(
                PILOT_BASE + 100000 * j + m).spawn(3)
            pilot = _draw_pilot(
                np.random.default_rng(children[0]), pop)
            sides, comps, _, _ = _pilot_fit(pilot, "seed_only")
            ratio, theta, se = _pilot_log_ratio(sides, comps)
            assert abs(ratio - rec["pilot_ratio"]) < 1e-5, (
                j, m, ratio, rec["pilot_ratio"])
            n_units = rec["recommended"]["n_units"]
            R = rec["recommended"]["R"]
            rng = np.random.default_rng(np.random.SeedSequence(
                DIAG_BASE + 100000 * j + m))
            fresh = _assurance_simulation(
                rng, n_units, R, comps,
                rng.normal(theta, se, N_DRAWS), STUDIES)
            truth = _assurance_simulation(
                rng, n_units, R, comps,
                rng.normal(math.log(pop["true_ratio"]), se,
                           N_DRAWS), STUDIES)
            comp_drawn = None
            if pop["name"] in H3_REGIMES:
                comp_drawn = _components_drawn_assurance(
                    rng, pop, comps, theta, n_units, R)
            out = {
                "m": m, "regime": pop["name"],
                "true_ratio": pop["true_ratio"],
                "pilot_ratio": ratio, "pilot_se": se,
                "n_units": n_units, "R": R,
                "reported_assurance":
                    rec["recommended"]["assurance"],
                "fresh_assurance": fresh["assurance"],
                "truth_centred_assurance": truth["assurance"],
                "components_drawn_assurance": comp_drawn,
                "realised_decisive":
                    bool((rec["onestage"] or {}).get(
                        "decisive")),
                "seconds": round(time.time() - t0, 1)}
            fh.write(json.dumps(out) + "\n")
            fh.flush()
            print(f"{pop['name']} m={m} rep="
                  f"{out['reported_assurance']:.3f} fresh="
                  f"{out['fresh_assurance']:.3f} truth="
                  f"{out['truth_centred_assurance']:.3f} "
                  f"comp={comp_drawn} [{out['seconds']}s]",
                  flush=True)
    print(f"shard done: regime {j} ({pop['name']})")


def oracle():
    """Decisive probability at true components, per regime x
    recommended design, 1000 studies each."""
    rows = _logged()
    cells = sorted({(r["regime"],
                     r["recommended"]["n_units"],
                     r["recommended"]["R"])
                    for r in rows if r["recommended"]})
    out_path = RUNS / "planner_diag_oracle.json"
    done = {}
    if out_path.exists():
        done = json.loads(out_path.read_text())
    pops = {p["name"]: p for p in REGIMES}
    for name, n_units, R in cells:
        key = f"{name}|{n_units}|{R}"
        if key in done:
            continue
        pop = pops[name]
        gen = {"real": (pop["tau_real"] ** 2,
                        pop["sig_real"] ** 2),
               "sim": (pop["tau_sim"] ** 2,
                       pop["sig_sim"] ** 2)}
        rng = np.random.default_rng(np.random.SeedSequence(
            DIAG_BASE + 500000 + len(done)))
        t0 = time.time()
        res = _simulated_decisive(rng, n_units, R, gen, 1000)
        done[key] = {"decisive": res["decisive"],
                     "accept": res["accept"],
                     "refine": res["refine"],
                     "mc_se": res["mc_se"]}
        out_path.write_text(json.dumps(done, indent=2))
        print(f"oracle {key}: decisive={res['decisive']:.3f} "
              f"[{time.time() - t0:.0f}s]", flush=True)
    print("oracle done")


def summarize():
    rows = []
    for p in sorted(glob.glob(
            str(RUNS / "planner_diag_reg*.log"))):
        for line in open(p):
            if line.strip():
                rows.append(json.loads(line))
    oracle_map = json.loads(
        (RUNS / "planner_diag_oracle.json").read_text())
    logged = _logged()
    summary = {}
    for pop in REGIMES:
        name = pop["name"]
        rs = [r for r in rows if r["regime"] == name]
        all_pilots = [r for r in logged
                      if r["regime"] == name]
        z = np.array([(math.log(r["pilot_ratio"])
                       - math.log(pop["true_ratio"]))
                      / r["pilot_log_ratio_se"]
                      for r in all_pilots])
        entry = {
            "n_pilots": len(all_pilots),
            "n_recommended": len(rs),
            "pilot_z_mean": float(z.mean()),
            "pilot_z_sd": float(z.std()),
            "pilot_cov90": float(np.mean(np.abs(z) <= 1.645)),
            "pilot_cov95": float(np.mean(np.abs(z) <= 1.96))}
        if rs:
            rep = np.mean([r["reported_assurance"] for r in rs])
            fresh = np.mean([r["fresh_assurance"] for r in rs])
            truth = np.mean(
                [r["truth_centred_assurance"] for r in rs])
            orc = np.mean([
                oracle_map[f"{name}|{r['n_units']}|{r['R']}"]
                ["decisive"] for r in rs])
            realised = np.mean(
                [r["realised_decisive"] for r in rs])
            entry.update({
                "mean_reported": float(rep),
                "mean_fresh": float(fresh),
                "mean_truth_centred": float(truth),
                "mean_oracle": float(orc),
                "realised_decisive": float(realised),
                "gap_mc_noise": float(rep - fresh),
                "gap_pilot_error_selection":
                    float(fresh - truth),
                "gap_estimand": float(truth - orc),
                "gap_total": float(rep - orc)})
            comp = [r["components_drawn_assurance"]
                    for r in rs
                    if r["components_drawn_assurance"]
                    is not None]
            if comp:
                entry["mean_components_drawn"] = float(
                    np.mean(comp))
                entry["gap_components_fixed"] = float(
                    np.mean(comp) - fresh)
        summary[name] = entry
        print(name, json.dumps(entry, indent=1))
    (RUNS / "planner_diag_summary.json").write_text(
        json.dumps(summary, indent=2))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--regime", type=int, default=None)
    ap.add_argument("--oracle", action="store_true")
    ap.add_argument("--summarize", action="store_true")
    args = ap.parse_args()
    if args.oracle:
        oracle()
    elif args.summarize:
        summarize()
    elif args.regime is not None:
        diagnose_regime(args.regime)


if __name__ == "__main__":
    main()
