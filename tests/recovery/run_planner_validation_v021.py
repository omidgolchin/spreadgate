"""Planner fix validation (v0.2.1): is the fixed planner honest?

Design and bars are frozen in RESULTS.md (section "Planner fix
validation (v0.2.1)"), committed before this script was run. Per
regime: draw one pilot, run plan_study with its defaults, take
the recommended design (chosen on the conservative simulated
projection), then simulate M = 1000 fresh datasets at that
design from the true population and read each with the shipped
F1 gating on the full table, exactly as run_recovery.run_regime
does (via run_planner_validation._gating_read).

Usage:
    python run_planner_validation_v021.py --pilot 0|1|2|3
    python run_planner_validation_v021.py --shard 0|1|2|3 --part 0|1
    python run_planner_validation_v021.py --summarize

--pilot writes the recommended design to
notes-internal/runs/planner_fix_rec_<j>.json. --shard runs 500
replications (part 0: m in [0, 500), part 1: [500, 1000)) and
appends one JSON line per replication to
notes-internal/runs/planner_fix_pop<j>_shard<part>.log, so a
restart loses nothing already computed. --summarize aggregates
the logs into planner_validation_results_v021.json next to
this script and prints the comparison table with the bars.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "src"))
sys.path.insert(0, str(HERE))

from run_planner_validation import _gating_read  # noqa: E402

from spreadgate import plan_study  # noqa: E402

RUNS = HERE.parents[1] / "notes-internal" / "runs"
BOUNDS = (0.80, 1.25)
M = 1000
TARGET = 0.80
DECISIVE_BAR = TARGET - 0.05
WIDTH_BAR = 0.12

POPULATIONS = [
    {"name": "planner_fix_balanced_borderline",
     "tau_real": 1.00, "sig_real": 1.00,
     "tau_sim": 0.90, "sig_sim": 1.00,
     "pilot_n": 200, "pilot_R": 5, "pilot_mixed_r": False,
     "true_ratio": 0.90},
    {"name": "planner_fix_high_seed_share",
     "tau_real": 1.00, "sig_real": 2.00,
     "tau_sim": 1.10, "sig_sim": 2.00,
     "pilot_n": 200, "pilot_R": 4, "pilot_mixed_r": False,
     "true_ratio": 1.10},
    {"name": "planner_fix_mixed_r_pilot",
     "tau_real": 1.00, "sig_real": 1.00,
     "tau_sim": 0.90, "sig_sim": 1.00,
     "pilot_n": 200, "pilot_R": None, "pilot_mixed_r": True,
     "true_ratio": 0.90},
    {"name": "planner_fix_pilot_ratio_off",
     "tau_real": 1.00, "sig_real": 1.50,
     "tau_sim": 1.15, "sig_sim": 1.50,
     "pilot_n": 100, "pilot_R": 5, "pilot_mixed_r": False,
     "true_ratio": 1.15},
]

PILOT_BASE = 20290101
SIM_BASE = 20290501


def _side_frame(rng, unit_ids, R, tau, sig, source):
    n = len(unit_ids)
    a = rng.normal(0, tau, n)
    vals = a[:, None] + rng.normal(0, sig, (n, R))
    return pd.DataFrame({
        "unit_id": np.repeat(unit_ids, R),
        "source": source,
        "replicate": np.tile(np.arange(R), n),
        "value": vals.ravel()})


def _df_uniform(rng, pop, n, R):
    frames = []
    for source, tau, sig in (("real", pop["tau_real"],
                              pop["sig_real"]),
                             ("sim", pop["tau_sim"],
                              pop["sig_sim"])):
        frames.append(_side_frame(rng, np.arange(n), R, tau, sig,
                                  source))
    return pd.concat(frames, ignore_index=True)


def _df_mixed_pilot(rng, pop):
    """Pilot with half the units at R = 1 and half at R = 5."""
    n = pop["pilot_n"]
    frames = []
    for source, tau, sig in (("real", pop["tau_real"],
                              pop["sig_real"]),
                             ("sim", pop["tau_sim"],
                              pop["sig_sim"])):
        frames.append(_side_frame(rng, np.arange(n // 2), 1, tau,
                                  sig, source))
        frames.append(_side_frame(rng, np.arange(n // 2, n), 5,
                                  tau, sig, source))
    return pd.concat(frames, ignore_index=True)


def run_pilot(j):
    pop = POPULATIONS[j]
    data_ss = np.random.SeedSequence(PILOT_BASE + 10000 * j) \
        .spawn(2)[0]
    rng = np.random.default_rng(data_ss)
    if pop["pilot_mixed_r"]:
        pilot = _df_mixed_pilot(rng, pop)
    else:
        pilot = _df_uniform(rng, pop, pop["pilot_n"], pop["pilot_R"])
    t0 = time.time()
    plan = plan_study(pilot, replicate_scope="seed_only")
    wall = time.time() - t0
    RUNS.mkdir(parents=True, exist_ok=True)
    rec = plan["recommended_design"]
    out = {"population": pop["name"],
           "true_ratio": pop["true_ratio"],
           "pilot_ratio": plan["pilot_ratio"],
           "pilot_log_ratio_se": plan["pilot_log_ratio_se"],
           "conservative_ratio": plan["conservative"]["ratio"],
           "conservative_level_one_sided":
               plan["conservative"]["level_one_sided"],
           "recommended_design": rec,
           "projected_decisive_conservative":
               rec["projected_decisive_probability"] if rec else None,
           "projected_decisive_conservative_mc_se":
               rec["projected_decisive_probability_mc_se"]
               if rec else None,
           "projected_decisive_point_based":
               rec["projected_decisive_probability_point_based"]
               if rec else None,
           "projected_ci90_width_log":
               rec["ci90_width_log"] if rec else None,
           "planner_simulation": plan["simulation"],
           "planner_wall_seconds": wall}
    (RUNS / f"planner_fix_rec_{j}.json").write_text(
        json.dumps(out, indent=2))
    print(json.dumps(out))


def run_shard(j, part):
    pop = POPULATIONS[j]
    rec = json.loads((RUNS / f"planner_fix_rec_{j}.json").read_text())
    design = rec["recommended_design"]
    log_path = RUNS / f"planner_fix_pop{j}_shard{part}.log"
    if design is None:
        print(f"shard skipped: regime {j} has no recommended design")
        return
    n_star, r_star = design["n_units"], design["R"]
    done = set()
    if log_path.exists():
        for line in log_path.read_text().splitlines():
            if line.strip():
                done.add(json.loads(line)["m"])
    with open(log_path, "a") as fh:
        for m in range(part * 500, (part + 1) * 500):
            if m in done:
                continue
            data_ss, boot_ss = np.random.SeedSequence(
                SIM_BASE + 10000 * j + m).spawn(2)
            rng = np.random.default_rng(data_ss)
            boot_seed = int(boot_ss.generate_state(1)[0])
            df = _df_uniform(rng, pop, n_star, r_star)
            verdict, width = _gating_read(df, boot_seed)
            fh.write(json.dumps({"m": m, "verdict": verdict,
                                 "ci90_width_log": width}) + "\n")
            fh.flush()
    print(f"shard done: regime {j} part {part}")


def summarize():
    summary = {}
    any_recommendation = False
    fallback = False
    for j, pop in enumerate(POPULATIONS):
        rec = json.loads(
            (RUNS / f"planner_fix_rec_{j}.json").read_text())
        entry = {"true_ratio": pop["true_ratio"],
                 "pilot_ratio": rec["pilot_ratio"],
                 "pilot_log_ratio_se": rec["pilot_log_ratio_se"],
                 "conservative_ratio": rec["conservative_ratio"],
                 "recommended_design": rec["recommended_design"],
                 "projected_decisive_conservative":
                     rec["projected_decisive_conservative"],
                 "projected_decisive_conservative_mc_se":
                     rec["projected_decisive_conservative_mc_se"],
                 "projected_decisive_point_based":
                     rec["projected_decisive_point_based"],
                 "projected_ci90_width_log":
                     rec["projected_ci90_width_log"]}
        if rec["recommended_design"] is None:
            entry.update(outcome="no recommendation (grid "
                                 "exhausted)")
            summary[pop["name"]] = entry
            continue
        any_recommendation = True
        rows = []
        for part in (0, 1):
            log_path = RUNS / f"planner_fix_pop{j}_shard{part}.log"
            if log_path.exists():
                rows += [json.loads(line) for line in
                         log_path.read_text().splitlines()
                         if line.strip()]
        verdicts = {}
        for r in rows:
            verdicts[r["verdict"]] = verdicts.get(r["verdict"], 0) + 1
        decisive = sum(1 for r in rows
                       if r["verdict"] in ("accept", "refine"))
        widths = [r["ci90_width_log"] for r in rows
                  if r["ci90_width_log"] is not None]
        realized_rate = decisive / len(rows) if rows else None
        realized_width = float(np.mean(widths)) if widths else None
        proj_width = rec["projected_ci90_width_log"]
        decisive_pass = (realized_rate is not None
                         and realized_rate >= DECISIVE_BAR)
        width_rel = (abs(realized_width - proj_width) / proj_width
                     if realized_width is not None else None)
        width_pass = width_rel is not None and width_rel <= WIDTH_BAR
        if not decisive_pass:
            fallback = True
        entry.update({
            "M_completed": len(rows),
            "realized_decisive_rate": realized_rate,
            "decisive_rate_mc_se":
                (float(np.sqrt(realized_rate * (1 - realized_rate)
                               / len(rows))) if rows else None),
            "decisive_bar_0.75": decisive_pass,
            "realized_mean_ci90_width_log": realized_width,
            "width_rel_diff": width_rel,
            "width_bar_0.12": width_pass,
            "verdicts": verdicts,
            "outcome": ("pass" if (decisive_pass and width_pass)
                        else "FAIL")})
        summary[pop["name"]] = entry
    if not any_recommendation:
        fallback = True
    summary["_fallback_triggered"] = fallback
    out_path = HERE / "planner_validation_results_v021.json"
    out_path.write_text(json.dumps(summary, indent=2))
    print(json.dumps(summary, indent=2))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pilot", type=int, default=None)
    ap.add_argument("--shard", type=int, default=None)
    ap.add_argument("--part", type=int, default=0)
    ap.add_argument("--summarize", action="store_true")
    args = ap.parse_args()
    if args.pilot is not None:
        run_pilot(args.pilot)
    elif args.shard is not None:
        run_shard(args.shard, args.part)
    elif args.summarize:
        summarize()


if __name__ == "__main__":
    main()
