"""Planner fix validation (v0.5.0): is the assurance
planner honest over pilot draws?

Design, bars and rules are frozen in RESULTS.md (section
"Planner fix validation (v0.5.0)"), committed locally
(fc4ad11) and pushed to GitHub on their own (0516ccb) before
any implementation or run. The estimand is the whole
pipeline over pilot draws. Per regime x replication:

1. draw a FRESH PILOT from the regime's population;
2. plan from it (assurance planner, validation settings:
   grid n in (100, 250, 600, 1500), R in (4, 10); assurance
   draws = 12, studies per draw = 20; gate bootstrap 500 as
   shipped in the planner);
3. ONE-STAGE: run the recommended study from the TRUE
   population and read it with the shipped F1 gate
   (full-table read, n_boot = 1000, via _gating_read);
4. TWO-STAGE: run stage 1 at the plan's stage-1 design,
   re-plan on the stage-1 data with plan_stage2 (refit
   variant per --refit), run stage 2 at the re-plan's
   design, combine all data, read with the shipped gate.

Record the verdict, its correctness against the TRUE ratio
(all six truths sit inside the band, so a refine is a wrong
verdict and an accept a correct one), and the realised CI
width. M = 500 replications per regime x pipeline.

Seeds (frozen bases): pilot base 20510101, study base
20510501. Per (regime j, replication m): the pilot chain is
SeedSequence(20510101 + 100000*j + m).spawn(3) — [0] pilot
data, [1] the plan's seed, [2] the re-plan's seed; the
study chain is SeedSequence(20510501 + 100000*j +
m).spawn(2) — [0] study data (the one-stage study, then
stage 1, then stage 2, drawn sequentially), [1] the
bootstrap seed of the realised full reads. No seed series
used before (2027x-2041x) is reused.

Usage:
    python run_planner_validation_v030.py --regime J \
        --m-start A --m-end B [--refit full|nuisance|none] \
        [--centre pilot|conservative]
    python run_planner_validation_v030.py --summarize

Each (regime, variant) appends one JSON line per
replication to notes-internal/runs/planner_v050_reg<J>_
<variant>.log, so a restart loses nothing computed.
--summarize aggregates every log present into
planner_validation_results_v050.json and applies the
frozen bars.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats as _stats

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "src"))
sys.path.insert(0, str(HERE))

from run_planner_validation import _gating_read  # noqa: E402

from spreadgate import plan_stage2, plan_study  # noqa: E402
from spreadgate.planner import (  # noqa: E402
    _conservative_log_ratio, _pilot_fit, _pilot_log_ratio)

RUNS = HERE.parents[1] / "notes-internal" / "runs"
BOUNDS = (0.80, 1.25)
M = 500
TARGET = 0.80
WRONG_BAR = 0.08
WIDTH_BAR = 0.12
DECISIVE_SLACK = 0.05
JUDGED_MIN = 50

PLAN_KW = {}  # shipped defaults exactly (frozen v0.5.0)

REGIMES = [
    {"name": "balanced", "tau_real": 1.00, "sig_real": 1.00,
     "tau_sim": 0.90, "sig_sim": 1.00,
     "pilot_n": 200, "pilot_R": 5, "pilot_mixed_r": False,
     "true_ratio": 0.90},
    {"name": "high_seed_share", "tau_real": 1.00,
     "sig_real": 2.00, "tau_sim": 1.10, "sig_sim": 2.00,
     "pilot_n": 200, "pilot_R": 4, "pilot_mixed_r": False,
     "true_ratio": 1.10},
    {"name": "mixed_r", "tau_real": 1.00, "sig_real": 1.00,
     "tau_sim": 0.90, "sig_sim": 1.00,
     "pilot_n": 200, "pilot_R": None, "pilot_mixed_r": True,
     "true_ratio": 0.90},
    {"name": "near_edge", "tau_real": 1.00, "sig_real": 1.00,
     "tau_sim": 1.22, "sig_sim": 1.00,
     "pilot_n": 200, "pilot_R": 5, "pilot_mixed_r": False,
     "true_ratio": 1.22},
    {"name": "opposite_side", "tau_real": 1.00,
     "sig_real": 1.00, "tau_sim": 0.85, "sig_sim": 1.00,
     "pilot_n": 120, "pilot_R": None, "pilot_mixed_r": True,
     "true_ratio": 0.85},
    {"name": "pilot_error", "tau_real": 1.00, "sig_real": 1.50,
     "tau_sim": 1.15, "sig_sim": 1.50,
     "pilot_n": 100, "pilot_R": 5, "pilot_mixed_r": False,
     "true_ratio": 1.15},
]

PILOT_BASE = 20710101
STUDY_BASE = 20710501


def _side_frame(rng, n, R, tau, sig, source, offset=0):
    a = rng.normal(0, tau, n)
    vals = a[:, None] + rng.normal(0, sig, (n, R))
    return pd.DataFrame({
        "unit_id": np.repeat(np.arange(offset, offset + n), R),
        "source": source,
        "replicate": np.tile(np.arange(R), n),
        "value": vals.ravel()})


def _df_uniform(rng, pop, n, R, offset=0):
    frames = []
    for source, tau, sig in (("real", pop["tau_real"],
                              pop["sig_real"]),
                             ("sim", pop["tau_sim"],
                              pop["sig_sim"])):
        frames.append(_side_frame(rng, n, R, tau, sig, source,
                                  offset=offset))
    return pd.concat(frames, ignore_index=True)


def _df_mixed_pilot(rng, pop):
    n = pop["pilot_n"]
    frames = []
    for source, tau, sig in (("real", pop["tau_real"],
                              pop["sig_real"]),
                             ("sim", pop["tau_sim"],
                              pop["sig_sim"])):
        frames.append(_side_frame(rng, n // 2, 1, tau, sig,
                                  source))
        frames.append(_side_frame(rng, n // 2, 5, tau, sig,
                                  source, offset=n // 2))
    return pd.concat(frames, ignore_index=True)


def _draw_pilot(rng, pop):
    if pop["pilot_mixed_r"]:
        return _df_mixed_pilot(rng, pop)
    return _df_uniform(rng, pop, pop["pilot_n"], pop["pilot_R"])


def _wrong(verdict, true_ratio):
    inside = BOUNDS[0] <= true_ratio <= BOUNDS[1]
    return bool((verdict == "refine" and inside)
                or (verdict == "accept" and not inside))


def run_rep(j, m, refit="full", centre="pilot"):
    """One replication of regime j; returns the log record."""
    pop = REGIMES[j]
    pilot_children = np.random.SeedSequence(
        PILOT_BASE + 100000 * j + m).spawn(3)
    study_children = np.random.SeedSequence(
        STUDY_BASE + 100000 * j + m).spawn(2)
    pilot_rng = np.random.default_rng(pilot_children[0])
    plan_seed = int(pilot_children[1].generate_state(1)[0])
    replan_seed = int(pilot_children[2].generate_state(1)[0])
    study_rng = np.random.default_rng(study_children[0])
    boot_seed = int(study_children[1].generate_state(1)[0])

    pilot = _draw_pilot(pilot_rng, pop)
    t0 = time.time()
    plan_kw = dict(PLAN_KW)
    if centre == "conservative":
        sides, comps, _, _ = _pilot_fit(pilot, "seed_only")
        _, theta, se_pilot = _pilot_log_ratio(sides, comps)
        plan_kw["draw_centre"] = _conservative_log_ratio(
            theta, se_pilot, bounds=BOUNDS,
            z=float(_stats.norm.ppf(0.80)))
    plan = plan_study(pilot, replicate_scope="seed_only",
                      seed=plan_seed, **plan_kw)
    plan_seconds = time.time() - t0
    rec = plan["recommended_design"]
    best = plan.get("best_design")
    record = {
        "m": m, "regime": pop["name"],
        "true_ratio": pop["true_ratio"],
        "pilot_ratio": plan["pilot_ratio"],
        "pilot_log_ratio_se": plan["pilot_log_ratio_se"],
        "plan_status": plan["recommendation_status"],
        "plan_runtime_seconds": plan_seconds,
        "recommended": (
            {"n_units": rec["n_units"], "R": rec["R"],
             "assurance": rec["assurance"],
             "assurance_mc_se": rec["assurance_mc_se"],
             "wrong_verdict_probability":
                 rec["wrong_verdict_probability"],
             "projected_width": rec["ci90_width_log"]}
            if rec is not None else None),
        "best": (
            {"n_units": best["n_units"], "R": best["R"],
             "assurance": best["assurance"]}
            if best is not None else None),
        "stage1_design": plan["stage1_design"],
        "band_edge_warning": plan.get("band_edge_warning") is not None,
        "band_edge_gate_triggered": bool((plan.get("band_edge_gate") or {}).get("triggered")),
        "unconfirmed_pick": bool(plan.get("unconfirmed_pick")),
        "onestage": None, "twostage": None}

    # One-stage pipeline: the recommended study, read shipped.
    if rec is not None:
        df = _df_uniform(study_rng, pop, rec["n_units"],
                         rec["R"])
        verdict, width = _gating_read(df, boot_seed)
        record["onestage"] = {
            "verdict": verdict, "width": width,
            "decisive": verdict in ("accept", "refine"),
            "wrong": _wrong(verdict, pop["true_ratio"])}

    # Two-stage pipeline: stage 1, re-plan, stage 2, combined
    # read. The stage data draws continue the study stream.
    s1 = plan["stage1_design"]
    if s1 is not None:
        stage1_df = _df_uniform(study_rng, pop, s1["n_units"],
                                s1["R"])
        replan = plan_stage2(
            stage1_df, replicate_scope="seed_only",
            original_plan=plan, refit=refit, seed=replan_seed,
            **PLAN_KW)
        add = replan["stage2_additional_design"]
        combined = stage1_df
        if add["additional_units_per_side"] > 0:
            stage2_df = _df_uniform(
                study_rng, pop,
                add["additional_units_per_side"], add["R"],
                offset=s1["n_units"])
            combined = pd.concat([stage1_df, stage2_df],
                                 ignore_index=True)
        verdict, width = _gating_read(combined, boot_seed)
        record["twostage"] = {
            "refit": refit,
            "replan_status": replan["recommendation_status"],
            "additional_units": add["additional_units_per_side"],
            "stage2_R": add["R"],
            "verdict": verdict, "width": width,
            "decisive": verdict in ("accept", "refine"),
            "wrong": _wrong(verdict, pop["true_ratio"])}
    return record


def variant_name(refit, centre):
    if centre == "conservative":
        return "diag_conservative"
    return {"full": "main_full", "nuisance": "var_nuisance",
            "none": "var_none"}[refit]


def run_shard(j, m_start, m_end, refit, centre):
    name = variant_name(refit, centre)
    log_path = RUNS / f"planner_v050_reg{j}_{name}.log"
    RUNS.mkdir(parents=True, exist_ok=True)
    done = set()
    if log_path.exists():
        for line in log_path.read_text().splitlines():
            if line.strip():
                done.add(json.loads(line)["m"])
    with open(log_path, "a") as fh:
        for m in range(m_start, m_end):
            if m in done:
                continue
            rec = run_rep(j, m, refit=refit, centre=centre)
            fh.write(json.dumps(rec) + "\n")
            fh.flush()
            print(f"regime {j} ({REGIMES[j]['name']}) m={m} "
                  f"[{name}] plan={rec['plan_status']} "
                  f"1stage={rec['onestage']} "
                  f"2stage_verdict="
                  f"{(rec['twostage'] or {}).get('verdict')} "
                  f"plan_t={rec['plan_runtime_seconds']:.0f}s",
                  flush=True)
    print(f"shard done: regime {j} [{name}] m in "
          f"[{m_start}, {m_end})")


def _se(p, n):
    return float(np.sqrt(p * (1.0 - p) / n)) if n else None


def _cell(rows, pipeline):
    """Bar arithmetic for one regime x pipeline cell."""
    n_total = len(rows)
    rec_rows = [r for r in rows if r["recommended"] is not None]
    n_rec = len(rec_rows)
    judged = n_rec >= JUDGED_MIN
    out = {"M": n_total, "n_recommended": n_rec,
           "recommendation_rate": n_rec / n_total if n_total
           else None,
           "judged": judged}
    wrong = [bool((r[pipeline] or {}).get("wrong"))
             for r in rows]
    wrong_rate = float(np.mean(wrong)) if rows else None
    out["wrong_verdict_rate"] = wrong_rate
    out["wrong_verdict_rate_se"] = _se(wrong_rate, n_total) \
        if wrong_rate is not None else None
    out["wrong_bar_pass"] = (wrong_rate is not None
                             and wrong_rate <= WRONG_BAR)
    if pipeline == "onestage":
        dec_rows = [r for r in rec_rows
                    if r["onestage"] is not None]
    else:
        dec_rows = rec_rows
    if dec_rows:
        dec = [bool((r[pipeline] or {}).get("decisive"))
               for r in dec_rows]
        rate = float(np.mean(dec))
        mean_assurance = float(np.mean(
            [r["recommended"]["assurance"] for r in dec_rows]))
        out["mean_reported_assurance"] = mean_assurance
        out["realised_decisive_rate"] = rate
        out["realised_decisive_rate_se"] = _se(rate,
                                               len(dec_rows))
        out["decisive_bar_pass"] = (
            rate >= mean_assurance - DECISIVE_SLACK) if judged \
            else None
        widths_r = [(r[pipeline] or {}).get("width")
                    for r in dec_rows]
        widths_p = [r["recommended"]["projected_width"]
                    for r in dec_rows]
        pairs = [(a, b) for a, b in zip(widths_r, widths_p)
                 if a is not None]
        if pairs:
            mr = float(np.mean([a for a, _ in pairs]))
            mp = float(np.mean([b for _, b in pairs]))
            out["mean_realised_width"] = mr
            out["mean_projected_width"] = mp
            out["width_rel_diff"] = abs(mr - mp) / mp
            out["width_bar_pass"] = out["width_rel_diff"] \
                <= WIDTH_BAR
    return out


def summarize():
    summary = {"M_per_cell": M, "variants": {}}
    # Group the per-regime log files by variant first: each
    # regime writes its own file, so the cells must be
    # merged across files, not overwritten per file (the
    # first version of this function overwrote the variant
    # entry once per file and only the last regime's cells
    # survived -- caught on the completed main run, whose
    # per-replication logs are unchanged).
    paths_by_variant = {}
    for path in sorted(RUNS.glob("planner_v050_reg*.log")):
        variant = path.name[len("planner_v030_"):-4].split(
            "_", 1)[1]
        paths_by_variant.setdefault(variant, []).append(path)
    for variant, paths in paths_by_variant.items():
        rows_by_regime = {}
        for path in paths:
            for line in path.read_text().splitlines():
                if line.strip():
                    r = json.loads(line)
                    rows_by_regime.setdefault(
                        r["regime"], []).append(r)
        cells = {}
        for regime, rows in rows_by_regime.items():
            # Dedupe by m (concurrent-shard races can append a
            # replication twice); duplicates must be identical.
            by_m = {}
            for r in rows:
                if r["m"] in by_m:
                    assert by_m[r["m"]] == r, (
                        f"conflicting duplicate records for "
                        f"m={r['m']} in {regime}")
                by_m[r["m"]] = r
            rows = [by_m[m] for m in sorted(by_m)]
            cells[regime] = {
                "onestage": _cell(rows, "onestage"),
                "twostage": _cell(rows, "twostage")}
        summary["variants"][variant] = cells
    for variant, cells in summary["variants"].items():
        for regime, cell in cells.items():
            rows=[]
            for path in sorted(RUNS.glob("planner_v050_reg*.log")):
                for line in path.read_text().splitlines():
                    if line.strip():
                        r=json.loads(line)
                        if r["regime"]==regime: rows.append(r)
            by_m={}
            for r in rows: by_m[r["m"]]=r
            rows=list(by_m.values())
            if rows:
                cell["diagnostics"]={
                 "warning_rate": sum(r.get("band_edge_warning",False) for r in rows)/len(rows),
                 "gate_trigger_rate": sum(r.get("band_edge_gate_triggered",False) for r in rows)/len(rows),
                 "unconfirmed_pick_rate": sum(r.get("unconfirmed_pick",False) for r in rows)/len(rows)}
    main = summary["variants"].get("main_full", {})
    judged = [(reg, pipe, c[pipe]) for reg, c in main.items()
              for pipe in ("onestage", "twostage")
              if c[pipe]["judged"]]
    failed = [(reg, pipe) for reg, pipe, cell in judged
              if cell.get("decisive_bar_pass") is False
              or cell.get("wrong_bar_pass") is False
              or cell.get("width_bar_pass") is False]
    summary["fallback"] = {
        "rule": "experimental label stays if any judged cell "
                "fails any bar (frozen v0.5.0 + addendum)",
        "judged_cells": [[r, p] for r, p, _ in judged],
        "failed_cells": [[r, p] for r, p in failed],
        "experimental_stays": bool(failed)}
    out_path = HERE / "planner_validation_results_v050.json"
    out_path.write_text(json.dumps(summary, indent=2))
    print(json.dumps(summary, indent=2))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--regime", type=int, default=None)
    ap.add_argument("--m-start", type=int, default=0)
    ap.add_argument("--m-end", type=int, default=M)
    ap.add_argument("--refit", default="full",
                    choices=("full", "nuisance", "none"))
    ap.add_argument("--centre", default="pilot",
                    choices=("pilot", "conservative"))
    ap.add_argument("--summarize", action="store_true")
    args = ap.parse_args()
    if args.summarize:
        summarize()
    elif args.regime is not None:
        run_shard(args.regime, args.m_start, args.m_end,
                  args.refit, args.centre)


if __name__ == "__main__":
    main()
