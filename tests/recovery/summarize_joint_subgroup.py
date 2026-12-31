"""Summarize joint_subgroup_logs against JOINT_SUBGROUP_DESIGN.md."""
from __future__ import annotations

import json
import math
import os
from collections import Counter

HERE = os.path.dirname(__file__)
LOG_DIR = os.path.join(HERE, "joint_subgroup_logs")

# regime -> (true ratios per cell in log order, kind)
TRUTH = {
    "sg_k2_n150_r100": [1.0] * 2,
    "sg_k4_n150_r100": [1.0] * 4,
    "sg_k8_n150_r100": [1.0] * 8,
    "sg_k4_n300_r100": [1.0] * 4,
    "sg_k4_n60_r100": [1.0] * 4,
    "sg_k4_unbal_r100": [1.0] * 4,
    "sg_k4_n150_r080": [0.80] * 4,
    "sg_k4_n300_r080": [0.80] * 4,
    "sg_k8_n300_r080": [0.80] * 8,
    "sg_k4_n150_r065": [0.65] * 4,
    "sg_k4_n150_onebad": [1.0, 1.0, 1.0, 0.65],
    "sg_k2_n300_masking": [0.60] * 2,
    "bat_4x4_r100": [1.0] * 16,
    "bat_4x4_r080": [0.80] * 16,
    "bat_4x4_onebad": [0.65] + [1.0] * 15,
    "bat_4x4_r100_corr": [1.0] * 16,
}
BAD_CELL = {"sg_k4_n150_onebad": 3, "bat_4x4_onebad": 0}


def wilson(k, n, z=1.959964):
    if n == 0:
        return [None, None]
    p = k / n
    den = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / den
    half = z * math.sqrt(p * (1 - p) / n
                         + z * z / (4 * n * n)) / den
    return [max(0.0, centre - half), min(1.0, centre + half)]


def rate(k, n):
    return {"k": k, "n": n, "rate": k / n if n else None,
            "wilson95": wilson(k, n)}


def wrong(verdict, truth):
    if 0.80 < truth < 1.25:
        return verdict == "refine"
    if truth < 0.80 or truth > 1.25:
        return verdict == "accept"
    return False  # band edge: not labelled wrong


def summarize():
    out = {}
    for regime, truths in TRUTH.items():
        path = os.path.join(LOG_DIR, regime + ".jsonl")
        rows = []
        if os.path.exists(path):
            with open(path) as fh:
                rows = [json.loads(line) for line in fh
                        if line.strip()]
        rows.sort(key=lambda r: r["rep"])
        n = len(rows)
        cell_verdicts = Counter()
        wrong_cells = 0
        total_cells = 0
        any_wrong = any_refine = all_accept = any_accept = 0
        max_wrong = 0
        pooled = Counter()
        pooled_accept_any_refine = 0
        bad_refine = 0
        for row in rows:
            verdicts = [c["verdict"] for c in row["cells"]]
            assert len(verdicts) == len(truths), regime
            cell_verdicts.update(verdicts)
            w = sum(wrong(v, t)
                    for v, t in zip(verdicts, truths))
            wrong_cells += w
            total_cells += len(verdicts)
            max_wrong = max(max_wrong, w)
            any_wrong += w > 0
            any_refine += "refine" in verdicts
            any_accept += "accept" in verdicts
            all_accept += all(v == "accept" for v in verdicts)
            if "pooled" in row:
                pooled[row["pooled"]] += 1
                pooled_accept_any_refine += (
                    row["pooled"] == "accept"
                    and "refine" in verdicts)
            if regime in BAD_CELL:
                bad_refine += verdicts[BAD_CELL[regime]] \
                    == "refine"
        entry = {
            "reps": n,
            "cells_per_rep": len(truths),
            "per_cell_verdict_rates": {
                v: rate(c, total_cells)
                for v, c in sorted(cell_verdicts.items())},
            "per_cell_wrong": rate(wrong_cells, total_cells),
            "any_wrong": rate(any_wrong, n),
            "any_refine": rate(any_refine, n),
            "any_accept": rate(any_accept, n),
            "all_accept": rate(all_accept, n),
            "mean_wrong_cells": wrong_cells / n if n else None,
            "max_wrong_cells": max_wrong,
        }
        if pooled:
            entry["pooled_verdicts"] = {
                v: rate(c, n) for v, c in sorted(pooled.items())}
            entry["pooled_accept_any_refine"] = rate(
                pooled_accept_any_refine, n)
        if regime in BAD_CELL:
            entry["bad_cell_refine"] = rate(bad_refine, n)
        out[regime] = entry
    return out


if __name__ == "__main__":
    summary = summarize()
    dest = os.path.join(HERE, "joint_subgroup_summary.json")
    with open(dest, "w") as fh:
        json.dump(summary, fh, indent=1)
    for regime, e in summary.items():
        print(regime, "reps", e["reps"],
              "any_wrong", round(e["any_wrong"]["rate"], 4),
              "any_accept", round(e["any_accept"]["rate"], 4),
              "all_accept", round(e["all_accept"]["rate"], 4),
              "any_refine", round(e["any_refine"]["rate"], 4))
