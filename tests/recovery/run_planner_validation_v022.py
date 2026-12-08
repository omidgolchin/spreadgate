"""Planner round validation (v0.2.2): is the widened,
level-parameterised planner honest?

Design and bars are frozen in RESULTS.md (section "Planner
round validation (v0.2.2)"), committed on their own and
pushed to GitHub on their own before this script was run.
Per regime: draw one pilot, run plan_study with its
defaults at BOTH conservative levels (0.80 and 0.70) on
that same pilot, take each level's recommended design —
or, if none, the best design the v0.2.2 output returns —
then simulate M = 1000 fresh datasets at that design from
the true population and read each with the shipped F1
gating on the full table, exactly as run_recovery.run_regime
does (via run_planner_validation._gating_read).

Usage:
    python run_planner_validation_v022.py --pilot 0|1|2
    python run_planner_validation_v022.py --shard J --level 0|1 --part 0|1
    python run_planner_validation_v022.py --summarize

--pilot writes both levels' designs to
notes-internal/runs/planner_v022_rec_<j>.json. --shard
runs 500 replications (part 0: m in [0, 500), part 1:
[500, 1000)) and appends one JSON line per replication to
notes-internal/runs/planner_v022_pop<j>_lvl<li>_shard<part>.log,
so a restart loses nothing already computed. --summarize
aggregates the logs into planner_validation_results_v022.json
next to this script and applies the frozen bars, including
the level decision rule.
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
LEVELS = (0.80, 0.70)

POPULATIONS = [
    {"name": "planner_v022_opposite_side",
     "tau_real": 1.00, "sig_real": 1.00,
     "tau_sim": 0.85, "sig_sim": 1.00,
     "pilot_n": 120, "pilot_R": None, "pilot_mixed_r": True,
     "true_ratio": 0.85},
    {"name": "planner_v022_near_edge",
     "tau_real": 1.00, "sig_real": 1.00,
     "tau_sim": 1.22, "sig_sim": 1.00,
     "pilot_n": 200, "pilot_R": 5, "pilot_mixed_r": False,
     "true_ratio": 1.22},
    {"name": "planner_v022_pilot_error",
     "tau_real": 1.00, "sig_real": 1.50,
     "tau_sim": 1.15, "sig_sim": 1.50,
     "pilot_n": 100, "pilot_R": 5, "pilot_mixed_r": False,
     "true_ratio": 1.15},
]

PILOT_BASE = 20410101
SIM_BASE = 20410501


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


def _draw_pilot(j):
    pop = POPULATIONS[j]
    data_ss = np.random.SeedSequence(PILOT_BASE + 100000 * j) \
        .spawn(2)[0]
    rng = np.random.default_rng(data_ss)
    if pop["pilot_mixed_r"]:
        return _df_mixed_pilot(rng, pop)
    return _df_uniform(rng, pop, pop["pilot_n"], pop["pilot_R"])


def run_pilot(j):
    pop = POPULATIONS[j]
    pilot = _draw_pilot(j)
    out = {"population": pop["name"],
           "true_ratio": pop["true_ratio"], "levels": {}}
    for li, level in enumerate(LEVELS):
        t0 = time.time()
        plan = plan_study(pilot, replicate_scope="seed_only",
                          level=level)
        wall = time.time() - t0
        rec = plan["recommended_design"]
        best = plan.get("best_design")
        chosen = rec if rec is not None else best
        out["levels"][str(li)] = {
            "level": level,
            "pilot_ratio": plan["pilot_ratio"],
            "pilot_log_ratio_se": plan["pilot_log_ratio_se"],
            "conservative_ratio": plan["conservative"]["ratio"],
            "recommendation_status":
                plan["recommendation_status"],
            "recommended_design": rec,
            "best_design": best,
            "extrapolated_design": plan.get("extrapolated_design"),
            "measured_design": (
                {"n_units": chosen["n_units"], "R": chosen["R"],
                 "total_cost": chosen["total_cost"],
                 "projected_decisive_conservative":
                     chosen["projected_decisive_probability"],
                 "projected_decisive_conservative_mc_se":
                     chosen["projected_decisive_probability_mc_se"],
                 "projected_ci90_width_log":
                     chosen["ci90_width_log"],
                 "on_grid_edge": chosen["on_grid_edge"],
                 "status": ("recommended" if rec is not None
                            else "best_no_recommendation")}
                if chosen is not None else None),
            "planner_simulation": plan["simulation"],
            "planner_wall_seconds": wall}
        print(f"regime {j} level {level}: "
              f"status={plan['recommendation_status']} "
              f"design={out['levels'][str(li)]['measured_design']} "
              f"wall={wall:.0f}s", flush=True)
    RUNS.mkdir(parents=True, exist_ok=True)
    (RUNS / f"planner_v022_rec_{j}.json").write_text(
        json.dumps(out, indent=2))
    print(f"regime {j} pilot done")


def run_shard(j, li, part):
    pop = POPULATIONS[j]
    rec = json.loads((RUNS / f"planner_v022_rec_{j}.json")
                     .read_text())
    design = rec["levels"][str(li)]["measured_design"]
    log_path = (RUNS / f"planner_v022_pop{j}_lvl{li}"
                f"_shard{part}.log")
    if design is None:
        print(f"shard skipped: regime {j} level {li} has no "
              "design to measure")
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
                SIM_BASE + 100000 * j + 1000 * li + m).spawn(2)
            rng = np.random.default_rng(data_ss)
            boot_seed = int(boot_ss.generate_state(1)[0])
            df = _df_uniform(rng, pop, n_star, r_star)
            verdict, width = _gating_read(df, boot_seed)
            fh.write(json.dumps({"m": m, "verdict": verdict,
                                 "ci90_width_log": width}) + "\n")
            fh.flush()
    print(f"shard done: regime {j} level {li} part {part}")


def summarize():
    summary = {}
    level_outcome = {str(li): {"recommended_regimes": [],
                               "decisive_bar_failures": []}
                     for li in range(len(LEVELS))}
    for j, pop in enumerate(POPULATIONS):
        rec = json.loads(
            (RUNS / f"planner_v022_rec_{j}.json").read_text())
        entry = {"true_ratio": pop["true_ratio"], "levels": {}}
        for li, level in enumerate(LEVELS):
            lv = rec["levels"][str(li)]
            design = lv["measured_design"]
            e = {"level": level,
                 "pilot_ratio": lv["pilot_ratio"],
                 "pilot_log_ratio_se": lv["pilot_log_ratio_se"],
                 "conservative_ratio": lv["conservative_ratio"],
                 "recommendation_status":
                     lv["recommendation_status"],
                 "measured_design": design,
                 "extrapolated_design": lv["extrapolated_design"]}
            if design is None:
                e.update(outcome="no design to measure")
                entry["levels"][str(li)] = e
                continue
            rows = []
            for part in (0, 1):
                log_path = (RUNS / f"planner_v022_pop{j}_lvl{li}"
                            f"_shard{part}.log")
                if log_path.exists():
                    rows += [json.loads(line) for line in
                             log_path.read_text().splitlines()
                             if line.strip()]
            verdicts = {}
            for r in rows:
                verdicts[r["verdict"]] = \
                    verdicts.get(r["verdict"], 0) + 1
            n_acc = sum(v for k, v in verdicts.items()
                        if k == "accept")
            n_ref = sum(v for k, v in verdicts.items()
                        if k == "refine")
            decisive = n_acc + n_ref
            widths = [r["ci90_width_log"] for r in rows
                      if r["ci90_width_log"] is not None]
            realized_rate = decisive / len(rows) if rows else None
            realized_width = (float(np.mean(widths))
                              if widths else None)
            proj_width = design["projected_ci90_width_log"]
            width_rel = (abs(realized_width - proj_width)
                         / proj_width
                         if realized_width is not None else None)
            width_pass = (width_rel is not None
                          and width_rel <= WIDTH_BAR)
            decisive_pass = (realized_rate is not None
                             and realized_rate >= DECISIVE_BAR)
            recommended = design["status"] == "recommended"
            if recommended:
                level_outcome[str(li)]["recommended_regimes"] \
                    .append(pop["name"])
                if not decisive_pass:
                    level_outcome[str(li)]["decisive_bar_failures"] \
                        .append(pop["name"])
            e.update({
                "M_completed": len(rows),
                "realized_decisive_rate": realized_rate,
                "decisive_rate_mc_se":
                    (float(np.sqrt(realized_rate
                                   * (1 - realized_rate)
                                   / len(rows)))
                     if rows else None),
                "accept_count": n_acc, "refine_count": n_ref,
                "decisive_split": {"accept": n_acc,
                                   "refine": n_ref},
                "oversizing": (realized_rate - TARGET
                               if realized_rate is not None
                               else None),
                "decisive_bar_0.75": decisive_pass,
                "bar_applies": recommended,
                "realized_mean_ci90_width_log": realized_width,
                "width_rel_diff": width_rel,
                "width_bar_0.12": width_pass,
                "verdicts": verdicts,
                "outcome": ("pass" if (decisive_pass and width_pass)
                            else "FAIL")})
            entry["levels"][str(li)] = e
        summary[pop["name"]] = entry
    l80, l70 = level_outcome["0"], level_outcome["1"]
    change_default = bool(
        l80["decisive_bar_failures"]
        and not l70["decisive_bar_failures"]
        and l70["recommended_regimes"])
    summary["_level_decision"] = {
        "rule": "default changes 0.80 -> 0.70 only if 0.80 "
                "fails the decisive bar in >= 1 regime where "
                "it recommended AND 0.70 passes in every "
                "regime where it recommended",
        "level_0.80": l80, "level_0.70": l70,
        "default_changes_to_0.70": change_default,
        "shipped_default_level": 0.70 if change_default else 0.80}
    out_path = HERE / "planner_validation_results_v022.json"
    out_path.write_text(json.dumps(summary, indent=2))
    print(json.dumps(summary, indent=2))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pilot", type=int, default=None)
    ap.add_argument("--shard", type=int, default=None)
    ap.add_argument("--level", type=int, default=0)
    ap.add_argument("--part", type=int, default=0)
    ap.add_argument("--summarize", action="store_true")
    args = ap.parse_args()
    if args.pilot is not None:
        run_pilot(args.pilot)
    elif args.shard is not None:
        run_shard(args.shard, args.level, args.part)
    elif args.summarize:
        summarize()


if __name__ == "__main__":
    main()
