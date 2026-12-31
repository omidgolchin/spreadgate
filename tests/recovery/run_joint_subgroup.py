"""Joint-rate subgroup/battery simulation.

Design frozen in JOINT_SUBGROUP_DESIGN.md (2026-12-30) before
any run. Sharded by regime, incremental JSONL logs, resumable:
completed (regime, rep) pairs are skipped on rerun.

Usage:
    PYTHONPATH=src python tests/recovery/run_joint_subgroup.py \
        [--workers 3] [--regimes id,id] [--reps-scale 1.0]
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from concurrent.futures import ProcessPoolExecutor, as_completed

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.join(os.path.dirname(__file__),
                                "..", "..", "src"))
import spreadgate as sg  # noqa: E402

LOG_DIR = os.path.join(os.path.dirname(__file__),
                       "joint_subgroup_logs")
R = 5
SEED_NOISE = 0.5

SUBGROUP_REGIMES = [
    # id, ns, ratios, sim_means
    ("sg_k2_n150_r100", [150] * 2, [1.0] * 2, [0.0] * 2),
    ("sg_k4_n150_r100", [150] * 4, [1.0] * 4, [0.0] * 4),
    ("sg_k8_n150_r100", [150] * 8, [1.0] * 8, [0.0] * 8),
    ("sg_k4_n300_r100", [300] * 4, [1.0] * 4, [0.0] * 4),
    ("sg_k4_n60_r100", [60] * 4, [1.0] * 4, [0.0] * 4),
    ("sg_k4_unbal_r100", [300, 300, 60, 60], [1.0] * 4,
     [0.0] * 4),
    ("sg_k4_n150_r080", [150] * 4, [0.80] * 4, [0.0] * 4),
    ("sg_k4_n300_r080", [300] * 4, [0.80] * 4, [0.0] * 4),
    ("sg_k8_n300_r080", [300] * 8, [0.80] * 8, [0.0] * 8),
    ("sg_k4_n150_r065", [150] * 4, [0.65] * 4, [0.0] * 4),
    ("sg_k4_n150_onebad", [150] * 4, [1.0, 1.0, 1.0, 0.65],
     [0.0] * 4),
    ("sg_k2_n300_masking", [300] * 2, [0.60] * 2, [-0.8, 0.8]),
]
BATTERY_REGIMES = [
    # id, bad_cell or None, ratio, correlated
    ("bat_4x4_r100", None, 1.0, False),
    ("bat_4x4_r080", None, 0.80, False),
    ("bat_4x4_onebad", (0, 0), 1.0, False),
    ("bat_4x4_r100_corr", None, 1.0, True),
]
SG_REPS = 600
BAT_REPS = 400


def _frame(ns, ratios, means, seed):
    rng = np.random.default_rng(seed)
    frames = []
    for src in ("real", "sim"):
        unit_id, segment, values = [], [], []
        for g, n in enumerate(ns):
            sd = 1.0 if src == "real" else ratios[g]
            mu = 0.0 if src == "real" else means[g]
            eff = rng.normal(mu, sd, size=(n, 1))
            vals = eff + rng.normal(0, SEED_NOISE, size=(n, R))
            unit_id += [f"g{g}u{u}" for u in range(n)] * 1
            segment += [f"g{g}"] * n
            values.append(vals)
        vals = np.vstack(values)
        frames.append(pd.DataFrame({
            "unit_id": np.repeat(unit_id, R),
            "source": src,
            "replicate": np.tile(np.arange(R), len(unit_id)),
            "value": vals.ravel(),
            "segment": np.repeat(segment, R)}))
    return pd.concat(frames, ignore_index=True)


def _battery_frame(bad_cell, ratio, correlated, seed):
    rng = np.random.default_rng(seed)
    n, k, items = 150, 4, 4
    frames = []
    for src in ("real", "sim"):
        for it in range(items):
            unit_id, segment, values = [], [], []
            for g in range(k):
                cell_ratio = ratio
                if src == "sim" and bad_cell == (it, g):
                    cell_ratio = 0.65
                sd = 1.0 if src == "real" else cell_ratio
                if correlated:
                    # Shared unit effect per (group, unit) is
                    # regenerated per item call below via a
                    # seeded sub-generator so items share it.
                    shared_rng = np.random.default_rng(
                        seed * 1000 + g + (0 if src == "real"
                                           else 500))
                    shared = shared_rng.normal(0, 1, size=(n, 1))
                    own = rng.normal(0, 1, size=(n, 1))
                    eff = sd * (np.sqrt(0.5) * shared
                                + np.sqrt(0.5) * own)
                else:
                    eff = rng.normal(0, sd, size=(n, 1))
                vals = eff + rng.normal(0, SEED_NOISE,
                                        size=(n, R))
                unit_id += [f"g{g}u{u}" for u in range(n)]
                segment += [f"g{g}"] * n
                values.append(vals)
            vals = np.vstack(values)
            frames.append(pd.DataFrame({
                "unit_id": np.repeat(unit_id, R),
                "source": src,
                "replicate": np.tile(np.arange(R), len(unit_id)),
                "value": vals.ravel(),
                "segment": np.repeat(segment, R),
                "item": f"item{it}"}))
    return pd.concat(frames, ignore_index=True)


def run_one(task):
    kind, regime_id, rep, spec = task
    regime_index = [r[0] for r in SUBGROUP_REGIMES
                    + BATTERY_REGIMES].index(regime_id)
    data_seed = 2026123000000 + regime_index * 100000 \
        + rep * 17
    boot_seed = 900000 + rep
    if kind == "sg":
        ns, ratios, means = spec
        df = _frame(ns, ratios, means, data_seed)
        report = sg.subgroup_report(
            df, by="segment", replicate_scope="seed_only",
            seed=boot_seed)
        cells = [{"subgroup": row["subgroup"],
                  "verdict": row["verdict"],
                  "ratio": row["ratio"]}
                 for row in report["summary"]]
        return {"regime": regime_id, "rep": rep,
                "data_seed": data_seed, "boot_seed": boot_seed,
                "pooled": report["pooled"]["verdict_block"]
                ["verdict"],
                "cells": cells}
    bad_cell, ratio, correlated = spec
    df = _battery_frame(bad_cell, ratio, correlated, data_seed)
    report = sg.battery_report(
        df, by="segment", replicate_scope="seed_only",
        seed=boot_seed)
    cells = [{"item": c["item"], "subgroup": c["subgroup"],
              "verdict": c["verdict"], "ratio": c["ratio"]}
             for c in report["cells"]]
    return {"regime": regime_id, "rep": rep,
            "data_seed": data_seed, "boot_seed": boot_seed,
            "pooled_by_item": {
                item: rep_["pooled"]["verdict_block"]["verdict"]
                for item, rep_ in report["items"].items()},
            "cells": cells}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=3)
    ap.add_argument("--regimes", default="")
    ap.add_argument("--reps-scale", type=float, default=1.0)
    args = ap.parse_args()
    os.makedirs(LOG_DIR, exist_ok=True)
    wanted = set(args.regimes.split(",")) if args.regimes else None

    tasks = []
    for regime_id, ns, ratios, means in SUBGROUP_REGIMES:
        if wanted and regime_id not in wanted:
            continue
        done = _done_reps(regime_id)
        reps = int(SG_REPS * args.reps_scale)
        tasks += [("sg", regime_id, rep, (ns, ratios, means))
                  for rep in range(reps) if rep not in done]
    for regime_id, bad, ratio, corr in BATTERY_REGIMES:
        if wanted and regime_id not in wanted:
            continue
        done = _done_reps(regime_id)
        reps = int(BAT_REPS * args.reps_scale)
        tasks += [("bat", regime_id, rep, (bad, ratio, corr))
                  for rep in range(reps) if rep not in done]
    print(f"{len(tasks)} replications to run", flush=True)

    handles = {}
    t0 = time.time()
    finished = 0
    with ProcessPoolExecutor(args.workers) as pool:
        futures = [pool.submit(run_one, t) for t in tasks]
        for fut in as_completed(futures):
            row = fut.result()
            regime = row["regime"]
            if regime not in handles:
                handles[regime] = open(
                    os.path.join(LOG_DIR, regime + ".jsonl"),
                    "a")
            handles[regime].write(json.dumps(row) + "\n")
            handles[regime].flush()
            finished += 1
            if finished % 100 == 0:
                print(f"{finished}/{len(tasks)} "
                      f"{time.time() - t0:.0f}s", flush=True)
    for h in handles.values():
        h.close()
    print(f"done {finished} in {time.time() - t0:.0f}s")


def _done_reps(regime_id):
    path = os.path.join(LOG_DIR, regime_id + ".jsonl")
    if not os.path.exists(path):
        return set()
    done = set()
    with open(path) as fh:
        for line in fh:
            line = line.strip()
            if line:
                done.add(json.loads(line)["rep"])
    return done


if __name__ == "__main__":
    main()
