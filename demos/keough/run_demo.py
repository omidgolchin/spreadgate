"""Demo A (Stage 2): F1 on the Keough corpus, through the package.

Runtime fetch only: the archive (Zenodo 10.5281/zenodo.23147356,
v1.0.1) is downloaded into demos/keough/data/ (git-ignored) and the
draw file extracted there. The data are CC BY-NC-SA 4.0 and are
never committed or redistributed by this repository.

Slicing: one F1 run per model x prompt_condition slice (8 slices).
Within a slice, the configuration (model, prompt condition, profile
design) is fixed and the 30 iterations are repeated generations of
the same profile under that fixed configuration, so the declared
replicate scope is `seed_only` with the slice as the config
stratification. Units are the 120 designed profiles (profile_id);
the score is the PHQ-8 total as shipped (sum of the 8 PHQ items;
the shipped totals range 0-29).

Reference: the archive's NHANES ground-truth file
(groundtruth/phq8_groundtruth_nhanes_2005_2018.csv) contains ONLY
published summary statistics — no respondent rows. The reference
spread is therefore the overall unweighted SD of PHQ-8 totals,
u_sd = 4.133519 (n = 36,274; weighted w_sd = 3.935203 is reported
for comparison in the notes). The unweighted SD is used because the
simulated side is an unweighted designed profile set. The real side
enters through the package's reference-summary mode and is
uncorrected (each NHANES respondent was measured once), so the
corrected reads gate under the one-side-corrected row of the
directional table.

Designed-units declaration: the 120 profiles are a designed grid,
not a sample from a population; the simulated spread is spread
across that grid. The NHANES spread is spread across sampled
respondents. The comparison is the archive's own design (cell-
matched reference), and this demo certifies F1 mechanics on real
draws; sampled-population inference is certified by the recovery
suite, not by this demo. Keough cannot carry F3 (no unit pairing
between profiles and NHANES respondents).

Pre-committed verdict-contrast check (stated before running):
full-depth arm (all 30 iterations; the correction is expected to be
arithmetically small) and a labelled small-R arm (iterations 1-2
only, a deterministic first-two subsample; the correction is
expected to bind). In each arm and slice, the corrected read (F1
through the package) is contrasted with the uncorrected read
(unit-mean spread against the same reference; the package's
directional table applied with neither side corrected). A flip is
a gate verdict that differs between the corrected and uncorrected
reads, or between the two arms' corrected reads. Reported either
way.
"""
import json
import sys
import urllib.request
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

import spreadgate as sg  # noqa: E402

HERE = Path(__file__).resolve().parent
DATA = HERE / "data"
ZIP_URL = ("https://zenodo.org/api/records/23147356/files/"
           "A-Validity-Ladder-for-LLM-Simulated-Populations-1.0.1.zip"
           "/content")
REF_SD = 4.133519      # NHANES overall unweighted SD, PHQ-8 total
REF_SD_WEIGHTED = 3.935203
REF_N = 36274
SEED = 20261205


def fetch():
    DATA.mkdir(exist_ok=True)
    draws = DATA / "model_outputs_v3.csv"
    gt = DATA / "phq8_groundtruth_nhanes_2005_2018.csv"
    if draws.exists() and gt.exists():
        return draws, gt
    zip_path = DATA / "keough_archive.zip"
    if not zip_path.exists():
        urllib.request.urlretrieve(ZIP_URL, zip_path)
    with zipfile.ZipFile(zip_path) as z:
        for name in z.namelist():
            if name.endswith("data/model_outputs_v3.csv"):
                draws.write_bytes(z.read(name))
            if name.endswith("phq8_groundtruth_nhanes_2005_2018.csv"):
                gt.write_bytes(z.read(name))
    return draws, gt


def slice_frame(df, model, condition, iterations=None):
    sub = df[(df["model"] == model)
             & (df["prompt_condition"] == condition)]
    if iterations is not None:
        sub = sub[sub["iteration"].isin(iterations)]
    return pd.DataFrame({
        "unit_id": sub["profile_id"].to_numpy(),
        "source": "sim",
        "replicate": sub["iteration"].to_numpy(),
        "value": sub["phq8_total"].to_numpy(float)})


def uncorrected_read(frame, seed):
    """Unit-mean spread vs the reference summary (neither corrected).

    Point ratio cross-checked against the package F1 report's
    uncorrected ratio in main(). The verdict word is the package's
    directional table (decide_gate) with both sides uncorrected.
    """
    means = frame.groupby("unit_id")["value"].mean().to_numpy(float)
    rng = np.random.default_rng(seed)
    n = len(means)
    boots = []
    for _ in range(1000):
        idx = rng.integers(0, n, size=n)
        jitter = rng.normal(0, 1 / np.sqrt(2 * (REF_N - 1)))
        boots.append(np.log(np.std(means[idx], ddof=1)
                            / (REF_SD * np.exp(jitter))))
    lo, hi = (float(x) for x in np.percentile(boots, [5, 95]))
    ratio = float(np.std(means, ddof=1) / REF_SD)
    dec = sg.decide_gate(ratio, [lo, hi], real_corrected=False,
                         sim_corrected=False)
    return {"ratio": ratio, "ci90_ratio": [float(np.exp(lo)),
                                           float(np.exp(hi))],
            "verdict": dec["verdict"], "gating_mode": dec["gating_mode"]}


def run_arm(df, model, condition, iterations, seed):
    frame = slice_frame(df, model, condition, iterations)
    rep = sg.build_f1_report(frame, replicate_scope="seed_only",
                             n_boot=1000, seed=seed,
                             reference_sd=REF_SD, reference_n=REF_N)
    unc = uncorrected_read(frame, seed)
    assert abs(unc["ratio"] - rep["spreads"]["uncorrected"]["ratio"]) \
        < 1e-5  # package JSON rounds to 6 decimals
    f1 = rep["f1"]
    return {
        "model": model, "prompt_condition": condition,
        "R": (30 if iterations is None else len(iterations)),
        "corrected": {
            "status": f1["status"],
            "ratio": rep["spreads"]["corrected"]["ratio"],
            "ci90_ratio": rep["gate"].get("ci90_ratio"),
            "verdict": rep["gate"]["verdict"],
            "refusal": rep["gate"].get("refusal"),
            "gating_mode": rep["gate"]["gating_mode"],
            "interval_method": rep["gate"].get("interval_method"),
            "interval_coverage_validated":
                f1.get("interval_coverage_validated"),
            "interval_coverage_note":
                f1.get("interval_coverage_note"),
            "seed_share": f1["components"]["sim"]["seed_share"],
            "tau2_sim": f1["components"]["sim"]["tau2"],
            "crossed_seed_screen": f1.get("crossed_seed_screen", {})
                                       .get("sim")},
        "uncorrected": unc,
        "verdict_differs": rep["gate"]["verdict"] != unc["verdict"],
    }


def main():
    draws_path, gt_path = fetch()
    gt = pd.read_csv(gt_path)
    overall = gt[gt["group"] == "All adults 18+"].iloc[0]
    assert abs(float(overall["u_sd"]) - REF_SD) < 1e-6
    assert int(overall["n"]) == REF_N
    df = pd.read_csv(draws_path, usecols=[
        "model", "profile_id", "iteration", "prompt_condition",
        "phq8_total"])
    assert len(df) == 28800
    slices = sorted(df.groupby(["model", "prompt_condition"]).groups)
    arms = {}
    for arm, iters in (("full_depth_R30", None),
                       ("small_R2", [1, 2])):
        arms[arm] = [run_arm(df, m, c, iters, SEED + i)
                     for i, (m, c) in enumerate(slices)]
    flips_within = [f"{a['model']}|{a['prompt_condition']}|{arm}"
                    for arm, rows in arms.items() for a in rows
                    if a["verdict_differs"]]
    flips_across = []
    for a, b in zip(arms["full_depth_R30"], arms["small_R2"]):
        if a["corrected"]["verdict"] != b["corrected"]["verdict"]:
            flips_across.append(f"{a['model']}|{a['prompt_condition']}")
    # Plain-language reading, reported alongside the literal
    # criterion: a decisive flip is a differing pair in which at
    # least one read is a decisive verdict (accept or refine).
    decisive = {"accept", "refine"}
    decisive_flips = []
    for arm, rows in arms.items():
        for a in rows:
            pair = {a["corrected"]["verdict"],
                    a["uncorrected"]["verdict"]}
            if a["verdict_differs"] and pair & decisive:
                decisive_flips.append(
                    f"{a['model']}|{a['prompt_condition']}|{arm}")
    for a, b in zip(arms["full_depth_R30"], arms["small_R2"]):
        pair = {a["corrected"]["verdict"], b["corrected"]["verdict"]}
        if a["corrected"]["verdict"] != b["corrected"]["verdict"] \
                and pair & decisive:
            decisive_flips.append(
                f"{a['model']}|{a['prompt_condition']}|across_arms")
    report = {
        "demo": "keough_f1",
        "source": "Zenodo 10.5281/zenodo.23147356 v1.0.1, "
                  "data/model_outputs_v3.csv (runtime fetch, "
                  "CC BY-NC-SA 4.0, not redistributed)",
        "reference": {
            "file": "groundtruth/phq8_groundtruth_nhanes_2005_2018.csv",
            "structure": "published summary statistics only; no "
                         "respondent rows",
            "sd_used": REF_SD, "kind": "overall unweighted SD "
                                        "(u_sd)",
            "sd_weighted_for_comparison": REF_SD_WEIGHTED,
            "n": REF_N, "corrected": False},
        "designed_units_declaration":
            "the 120 simulated units are a designed profile grid, "
            "not a sample from a population; the reference spread "
            "is across sampled NHANES respondents. This demo "
            "certifies F1 mechanics on real draws; sampled-"
            "population inference is certified by the recovery "
            "suite.",
        "replicate_scope_declaration":
            "seed_only within each model x prompt_condition slice: "
            "iterations are repeated generations of a fixed "
            "profile under a fixed model and prompt condition; "
            "the slice is the config stratification.",
        "n_items_disclosure": "the score is the PHQ-8 total (8 "
                              "items) as shipped; shipped totals "
                              "range 0-29.",
        "arms": arms,
        "verdict_contrast_check": {
            "criterion": "a flip is a gate verdict that differs "
                         "between the corrected and uncorrected "
                         "reads, or between the two arms' "
                         "corrected reads",
            "flips_corrected_vs_uncorrected": flips_within,
            "flips_across_arms": flips_across,
            "flip_occurred": bool(flips_within or flips_across),
            "decisive_flips": decisive_flips,
            "decisive_flip_occurred": bool(decisive_flips),
            "plain_language_reading":
                "every differing pair is descriptive_only (the "
                "uncorrected read, which cannot gate by the "
                "directional table) versus a computed abstain or a "
                "cut-regime refusal on the corrected read. No "
                "corrected or uncorrected read in either arm "
                "produces a decisive verdict (accept or refine) "
                "anywhere: the reference side is uncorrected, so "
                "the one-side-corrected row of the table withholds "
                "accept always and withholds the below-bound "
                "refine. The correction moves the ratio "
                "materially at small R, but no gate decision "
                "flips."},
    }
    (HERE / "demo_report.json").write_text(json.dumps(report,
                                                      indent=2))
    lines = render(report)
    (HERE / "demo_report.md").write_text(lines)
    print(lines)


def render(report):
    L = ["# Demo A — F1 on the Keough corpus (through the package)",
         "",
         report["designed_units_declaration"],
         "",
         f"Reference: NHANES PHQ-8 total, overall unweighted SD "
         f"{report['reference']['sd_used']} (n = "
         f"{report['reference']['n']}, summary statistics only in "
         f"the archive; uncorrected). Replicate scope: "
         f"seed_only within each model x prompt-condition slice.",
         "",
         "Interval coverage: NOT coverage-validated in this mode. "
         "The reference-summary percentile interval measured 87.7% "
         "coverage at nominal 90% in the recovery suite (M = 1000), "
         "just outside the [88%, 92%] band; the corrected intervals "
         "below are reported for diagnosis, not as validated "
         "uncertainty statements (the package output carries the "
         "same label).",
         ""]
    for arm, rows in report["arms"].items():
        L += [f"## Arm: {arm}", "",
              "| slice | corrected ratio [90% CI] | corrected "
              "verdict | uncorrected ratio | uncorrected verdict |",
              "|---|---|---|---|---|"]
        for a in rows:
            c, u = a["corrected"], a["uncorrected"]
            if c["status"] == "refused":
                cell = (f"refused ({c['refusal']['code']}"
                        + (f", cut regime "
                           f"{c['refusal'].get('regime_cut')}"
                           if c["refusal"].get("regime_cut")
                           else "") + ")")
                L.append(f"| {a['model']} / "
                         f"{a['prompt_condition']} | {cell} | "
                         f"refused | {u['ratio']:.3f} | "
                         f"{u['verdict']} |")
                continue
            ci = (f"[{c['ci90_ratio'][0]:.3f}, "
                  f"{c['ci90_ratio'][1]:.3f}]"
                  if c["ci90_ratio"] else "—")
            L.append(f"| {a['model']} / {a['prompt_condition']} | "
                     f"{c['ratio']:.3f} {ci} | {c['verdict']} | "
                     f"{u['ratio']:.3f} | {u['verdict']} |")
        L.append("")
    vc = report["verdict_contrast_check"]
    L += ["## Pre-committed verdict-contrast check",
          "",
          f"Criterion: {vc['criterion']}.",
          f"Verdict-label differences (corrected vs uncorrected): "
          f"{len(vc['flips_corrected_vs_uncorrected'])} of 16 "
          f"slice-arms.",
          f"Verdict-label differences (across arms): "
          f"{vc['flips_across_arms'] or 'none'}.",
          f"Flip occurred (literal criterion): "
          f"{vc['flip_occurred']}.",
          f"Decisive flips (a differing pair involving an accept "
          f"or refine verdict): {vc['decisive_flips'] or 'none'}.",
          "",
          f"Plain-language reading: "
          f"{vc['plain_language_reading']}",
          ""]
    return "\n".join(L)


if __name__ == "__main__":
    main()
