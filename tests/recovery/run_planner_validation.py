"""Planner validation (v0.2.0): are plan_study's projections honest?

Design and bars are frozen in RESULTS.md (section "Planner
validation (v0.2.0)") before this script is run. Per population:
draw one pilot, run plan_study with defaults, take the
recommended design, then simulate M = 1000 fresh datasets at
that design from the true population and read each with the
shipped F1 gating exactly as run_recovery.run_regime does.

Usage:
    python run_planner_validation.py --pilot 0|1
    python run_planner_validation.py --shard 0|1 --part 0|1
    python run_planner_validation.py --summarize

--pilot writes the recommended design to
notes-internal/runs/planner_rec_<j>.json. --shard runs 500
replications (part 0: m in [0, 500), part 1: [500, 1000)) and
appends one JSON line per replication to
notes-internal/runs/planner_pop<j>_shard<part>.log, so a
restart loses nothing already computed. --summarize aggregates
the logs into planner_validation_results.json next to this
script and prints the comparison table.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "src"))
sys.path.insert(0, str(HERE))

from run_recovery import _long, _normal_side  # noqa: E402

from spreadgate import Refusal, decide_gate, f1_corrected_spread  # noqa: E402
from spreadgate import plan_study  # noqa: E402
from spreadgate.report import FEW_UNITS_FLOOR, HEAVY_TAIL_KURTOSIS  # noqa: E402

RUNS = HERE.parents[1] / "notes-internal" / "runs"
BOUNDS = (0.80, 1.25)
M = 1000

POPULATIONS = [
    {"name": "planner_balanced_borderline",
     "tau_real": 1.00, "sig_real": 1.00,
     "tau_sim": 0.90, "sig_sim": 1.00,
     "pilot_n": 200, "pilot_R": 5, "true_ratio": 0.90},
    {"name": "planner_high_seed_share",
     "tau_real": 1.00, "sig_real": 2.00,
     "tau_sim": 1.10, "sig_sim": 2.00,
     "pilot_n": 200, "pilot_R": 4, "true_ratio": 1.10},
]

PILOT_BASE = 20280101
SIM_BASE = 20280501


def _df(rng, pop, n, R):
    return _long(_normal_side(rng, n, R, pop["tau_real"],
                              pop["sig_real"]),
                 _normal_side(rng, n, R, pop["tau_sim"],
                              pop["sig_sim"]))


def run_pilot(j):
    pop = POPULATIONS[j]
    data_ss = np.random.SeedSequence(PILOT_BASE + 10000 * j).spawn(2)[0]
    rng = np.random.default_rng(data_ss)
    pilot = _df(rng, pop, pop["pilot_n"], pop["pilot_R"])
    plan = plan_study(pilot, replicate_scope="seed_only")
    RUNS.mkdir(parents=True, exist_ok=True)
    rec = plan["recommended_design"]
    out = {"population": pop["name"], "true_ratio": pop["true_ratio"],
           "pilot_ratio": plan["pilot_ratio"],
           "recommended_design": rec,
           "projected_decisive_probability":
               rec["projected_decisive_probability"] if rec else None,
           "projected_ci90_width_log":
               rec["ci90_width_log"] if rec else None}
    (RUNS / f"planner_rec_{j}.json").write_text(json.dumps(out, indent=2))
    print(json.dumps(out))


def _gating_read(df, boot_seed):
    """The shipped F1 gating read, mirroring run_recovery.run_regime."""
    try:
        out = f1_corrected_spread(df, replicate_scope="seed_only",
                                  n_boot=1000, seed=boot_seed)
    except Refusal:
        return "refused_exception", None
    if out["status"] == "refused":
        return f"refused_{out['refusal']['code']}", None
    width = float(out["ci90_log"][1] - out["ci90_log"][0])
    comps = out["components"]
    if out.get("crossed_unresolved"):
        return "abstain_A4", width
    kurt = out.get("unit_mean_excess_kurtosis") or {}
    if any(v is not None and v > HEAVY_TAIL_KURTOSIS
           for v in kurt.values()):
        return "abstain_A9", width
    if min(comps["real"]["n_units"],
           comps["sim"]["n_units"]) < FEW_UNITS_FLOOR:
        return "abstain_A10", width
    dec = decide_gate(out["ratio"], out["ci90_log"], bounds=BOUNDS,
                      real_corrected=comps["real"]["corrected"],
                      sim_corrected=comps["sim"]["corrected"])
    return dec["verdict"], width


def run_shard(j, part):
    pop = POPULATIONS[j]
    rec = json.loads((RUNS / f"planner_rec_{j}.json").read_text())
    design = rec["recommended_design"]
    n_star, r_star = design["n_units"], design["R"]
    log_path = RUNS / f"planner_pop{j}_shard{part}.log"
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
            df = _df(rng, pop, n_star, r_star)
            verdict, width = _gating_read(df, boot_seed)
            fh.write(json.dumps({"m": m, "verdict": verdict,
                                 "ci90_width_log": width}) + "\n")
            fh.flush()
    print(f"shard done: pop {j} part {part}")


def summarize():
    summary = {}
    for j, pop in enumerate(POPULATIONS):
        rec = json.loads((RUNS / f"planner_rec_{j}.json").read_text())
        rows = []
        for part in (0, 1):
            log_path = RUNS / f"planner_pop{j}_shard{part}.log"
            if log_path.exists():
                rows += [json.loads(line) for line in
                         log_path.read_text().splitlines() if line.strip()]
        verdicts = {}
        for r in rows:
            verdicts[r["verdict"]] = verdicts.get(r["verdict"], 0) + 1
        decisive = sum(1 for r in rows
                       if r["verdict"] in ("accept", "refine"))
        widths = [r["ci90_width_log"] for r in rows
                  if r["ci90_width_log"] is not None]
        realized_rate = decisive / len(rows) if rows else None
        realized_width = float(np.mean(widths)) if widths else None
        proj_rate = rec["projected_decisive_probability"]
        proj_width = rec["projected_ci90_width_log"]
        summary[pop["name"]] = {
            "true_ratio": pop["true_ratio"],
            "pilot_ratio": rec["pilot_ratio"],
            "recommended_design": rec["recommended_design"],
            "M_completed": len(rows),
            "projected_decisive_probability": proj_rate,
            "realized_decisive_rate": realized_rate,
            "decisive_rate_abs_diff":
                (abs(realized_rate - proj_rate)
                 if realized_rate is not None else None),
            "decisive_rate_mc_se":
                (float(np.sqrt(realized_rate * (1 - realized_rate)
                               / len(rows))) if rows else None),
            "decisive_bar_0.06":
                (abs(realized_rate - proj_rate) <= 0.06
                 if realized_rate is not None else None),
            "projected_ci90_width_log": proj_width,
            "realized_mean_ci90_width_log": realized_width,
            "width_rel_diff":
                (abs(realized_width - proj_width) / proj_width
                 if realized_width is not None else None),
            "width_bar_0.12":
                (abs(realized_width - proj_width) / proj_width <= 0.12
                 if realized_width is not None else None),
            "verdicts": verdicts,
        }
    out_path = HERE / "planner_validation_results.json"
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
