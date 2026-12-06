"""Twin-2K-500 demo, run against the dataset as it actually ships.

Downloads (public, CC BY 4.0, ungated) the default GPT-4.1-mini
simulation folder:
  responses_llm_imputed_formatted.csv  (simulated wave-4 answers)
  responses_wave4_formatted.csv        (human wave-4 answers)
  responses_wave1_3_formatted.csv      (human waves 1-3 answers, same
                                        formatted columns; the
                                        heuristics-and-biases tasks were
                                        repeated in wave 4, so this file
                                        paired with wave 4 forms the
                                        R = 2 retest subset)

Unit-level score: for every shipped column that is numeric for >80% of
participants in all three files, z-score by the human wave-4 mean/SD
and average across items per participant. The main battery therefore
has one paired value per participant per source: F3 and the gate run
in labelled fallback mode (one sim draw per person, neither side
corrected). The gate uses that unit-level composite; per-item spread
ratios are computed with the package's per_item_spread and reported
alongside it in the main report, because the two levels can disagree.

The retest section at the end is a demo-script exploratory
calculation, not a package result: its two measurements are survey
waves months apart (waves 1-3 vs wave 4), not seed replicates.
"""
import json
import urllib.parse
import urllib.request
from pathlib import Path

import numpy as np
import pandas as pd

import spreadgate as sg

HERE = Path(__file__).resolve().parent
DATA = HERE / "data"
BASE = ("https://huggingface.co/datasets/LLM-Digital-Twin/Twin-2K-500"
        "/resolve/main/LLM_simulation_results/"
        "GPT4.1-mini-simulation-llm-vs-human/")
FILES = ["responses_llm_imputed_formatted.csv",
         "responses_wave4_formatted.csv",
         "responses_wave1_3_formatted.csv"]
META = ["StartDate", "EndDate", "Status", "Progress",
        "Duration (in seconds)", "Finished", "RecordedDate"]


def fetch():
    DATA.mkdir(exist_ok=True)
    for fn in FILES:
        out = DATA / fn
        if not out.exists():
            urllib.request.urlretrieve(BASE + urllib.parse.quote(fn), out)


def load(fn):
    df = pd.read_csv(DATA / fn, low_memory=False)
    df = df[df["TWIN_ID"] != "TWIN_ID"].copy()  # shipped sub-header row
    df["TWIN_ID"] = df["TWIN_ID"].astype(int)
    return df.set_index("TWIN_ID").sort_index()


def main():
    fetch()
    sim, real4, real13 = (load(f) for f in FILES)
    assert sim.index.equals(real4.index) and sim.index.equals(real13.index)
    numeric_items = []
    for c in sim.columns:
        if c in META:
            continue
        frac = [pd.to_numeric(d[c], errors="coerce").notna().mean()
                for d in (sim, real4, real13)]
        if min(frac) > 0.8:
            numeric_items.append(c)

    def composite(df, mu, sd):
        z = (df[numeric_items].apply(pd.to_numeric, errors="coerce")
             - mu) / sd
        return z.mean(axis=1)

    mu = real4[numeric_items].apply(pd.to_numeric,
                                    errors="coerce").mean()
    sd = real4[numeric_items].apply(pd.to_numeric,
                                    errors="coerce").std(ddof=1)
    comp_sim = composite(sim, mu, sd)
    comp_real = composite(real4, mu, sd)
    comp_13 = composite(real13, mu, sd)

    long = pd.DataFrame({
        "unit_id": list(comp_real.index) * 2,
        "source": ["real"] * len(comp_real) + ["sim"] * len(comp_sim),
        "value": list(comp_real) + list(comp_sim)})
    report = sg.build_report(long, n_boot=1000)

    # Per-item spread, computed by the package and merged into the
    # main report (JSON + rendering) as a first-class section next to
    # the composite result.
    item_frames = []
    for source, d in (("real", real4), ("sim", sim)):
        m = d[numeric_items].apply(pd.to_numeric, errors="coerce").copy()
        m["unit_id"] = d.index
        melted = m.melt(id_vars="unit_id", var_name="item",
                        value_name="value").dropna()
        melted["source"] = source
        item_frames.append(melted)
    per_item = sg.per_item_spread(pd.concat(item_frames))

    def _round6(obj):
        if isinstance(obj, dict):
            return {k: _round6(v) for k, v in obj.items()}
        if isinstance(obj, (list, tuple)):
            return [_round6(v) for v in obj]
        if isinstance(obj, float):
            return round(obj, 6)
        return obj

    report["per_item_spread"] = _round6(per_item)
    (HERE / "demo_report.json").write_text(sg.to_json(report))
    md = sg.render_markdown(report)

    per_item_ratio = (
        sim[numeric_items].apply(pd.to_numeric, errors="coerce").std()
        / real4[numeric_items].apply(pd.to_numeric,
                                     errors="coerce").std()).dropna()

    # Affine rescaling interpretation, computed from the composites:
    # the cross-fitted ratio equals |slope| x the raw spread ratio.
    slope, _intercept = np.polyfit(comp_sim.to_numpy(float),
                                   comp_real.to_numpy(float), 1)
    corr = float(np.corrcoef(comp_sim.to_numpy(float),
                             comp_real.to_numpy(float))[0, 1])
    raw_ratio = float(comp_sim.std(ddof=1) / comp_real.std(ddof=1))
    affine_check = {
        "correlation_sim_real_per_unit": corr,
        "slope_real_on_sim": float(slope),
        "raw_spread_ratio": raw_ratio,
        "abs_slope_times_raw_ratio": float(abs(slope) * raw_ratio),
        "crossfitted_rescaled_spread_ratio":
            report["affine_rescaling_separate_estimand"]
                  ["crossfitted_rescaled_spread_ratio"],
        "measures": "strength of the per-unit sim-real coupling "
                    "(transportability of an affine map); it equals "
                    "|slope| x the raw spread ratio, so with a raw "
                    "ratio near 1 it is essentially the per-unit "
                    "correlation. It is not a verdict on spread "
                    "fidelity."}

    # --- R = 2 retest subset: real-side-corrected spread ---
    both = pd.concat([comp_real, comp_13], axis=1,
                     keys=["wave4", "waves1_3"]).dropna()
    unit_means = both.mean(axis=1)
    s_i2 = ((both["wave4"] - both["waves1_3"]) ** 2) / 2.0
    tau2 = float(unit_means.var(ddof=1) - s_i2.mean() / 2.0)
    corrected_sd_real = float(np.sqrt(tau2)) if tau2 > 0 else None
    rng = np.random.default_rng(20261205)
    boot = []
    sim_vals = comp_sim.loc[both.index].to_numpy(float)
    a = both["wave4"].to_numpy(float)
    b = both["waves1_3"].to_numpy(float)
    sv = sim_vals
    for _ in range(1000):
        idx = rng.integers(0, len(a), size=len(a))
        m = (a[idx] + b[idx]) / 2.0
        t2 = np.var(m, ddof=1) - np.mean(((a[idx] - b[idx]) ** 2) / 2.0) / 2.0
        if t2 > 0 and np.std(sv[idx], ddof=1) > 0:
            boot.append(np.std(sv[idx], ddof=1) / np.sqrt(t2))
    ratio_c = float(np.std(sim_vals, ddof=1) / corrected_sd_real)
    ci_c = [float(x) for x in np.percentile(boot, [5, 95])]
    # Directional table, one side (real) corrected: accept abstains;
    # only a below-bound refine is bias-robust (uncorrected sim biases
    # the ratio up).
    if ci_c[1] < 0.80:
        retest_verdict = "refine"
    else:
        retest_verdict = "abstain (accept never survives one-sided)"
    retest = {
        "label": "demo-script exploratory calculation, not a package "
                 "result; the two measurements are survey waves "
                 "months apart (waves 1-3 vs wave 4), not seed "
                 "replicates",
        "n_participants": int(len(both)),
        "uncorrected_sd_real_wave4": float(both["wave4"].std(ddof=1)),
        "corrected_sd_real": corrected_sd_real,
        "tau2": tau2,
        "mean_within_person_var": float(s_i2.mean()),
        "spread_ratio_sim_over_corrected_real": ratio_c,
        "ci90_ratio": ci_c,
        "correction_status": {"real": "corrected (R=2 retest)",
                              "sim": "uncorrected"},
        "verdict_one_side_corrected": retest_verdict}

    extras = {
        "dataset": "LLM-Digital-Twin/Twin-2K-500 (as shipped)",
        "files": FILES,
        "rows_per_file_after_subheader_drop": int(len(sim)),
        "columns_per_file": int(sim.shape[1] + 1),
        "numeric_items_used": len(numeric_items),
        "mode": "labelled fallback: one sim draw per person; main "
                "battery gate is descriptive only (neither side "
                "corrected)",
        "per_item_spread_ratio": {
            "median": float(per_item_ratio.median()),
            "q25": float(per_item_ratio.quantile(0.25)),
            "q75": float(per_item_ratio.quantile(0.75)),
            "note": "also reported in the main demo report "
                    "(demo_report.json / demo_report.md), next to "
                    "the composite result"},
        "affine_rescaling_interpretation": affine_check,
        "retest_subset_R2": retest}
    (HERE / "demo_extras.json").write_text(json.dumps(extras, indent=2))

    p10 = report["f3_recalibration_curve"]["points"][0]
    lines = [md, "", "## Demo notes (Twin-2K-500, as shipped)", "",
             "Mode: labelled fallback. The shipped simulated file is "
             "one draw per person (GPT-4.1-mini, wave 4), so on the "
             "main battery neither side is corrected and the gate is "
             "descriptive only.",
             f"Participants: {len(sim)}; numeric items used for the "
             f"unit-level composite score: {len(numeric_items)}.",
             "The gate uses the unit-level composite; per-item is "
             "reported alongside because the two levels can disagree. "
             f"Per-item spread ratio (sim/real): median "
             f"{per_item_ratio.median():.3f}, IQR "
             f"[{per_item_ratio.quantile(0.25):.3f}, "
             f"{per_item_ratio.quantile(0.75):.3f}] (see the per-item "
             "section in the report above).",
             "",
             "F3 validation status: intervals are WITHHELD — no "
             "interval construction has passed coverage validation "
             "at nominal 90% in both validation regimes (band "
             "[88%, 92%], M = 500). The current candidate (outer "
             "unit bootstrap of the bias-corrected curve point) "
             "measured 87.8% at calibration n = 100 and 89.8% at "
             "n = 50. See the caveat in the report above; the point "
             "estimates are unaffected.",
             f"F3 at n=10 (point estimates only, intervals "
             f"withheld): corrected spread ratio "
             f"{p10['corrected_spread_ratio']}, rectified variance "
             f"median {p10['rectified_variance_median']}, "
             f"held-out median absolute log spread gap "
             f"{p10['heldout_abs_log_spread_gap_median']}. The "
             "held-out gap at this calibration size is large, so "
             "the n=10 point should be read as noisy.",
             "",
             "Affine rescaling: the cross-fitted ratio "
             f"({affine_check['crossfitted_rescaled_spread_ratio']:.4f}) "
             "measures the strength of the per-unit sim-real "
             "coupling, not spread fidelity: the per-unit correlation "
             f"is {corr:.4f}, the fitted slope is {slope:.4f}, the "
             f"raw spread ratio is {raw_ratio:.4f}, and |slope| x "
             f"raw ratio = {abs(slope) * raw_ratio:.4f}. A "
             "regression-fitted affine map shrinks spread by its "
             "slope by construction (regression to the mean).",
             "",
             "## Retest subset (demo-script exploratory calculation)",
             "Label: demo-script exploratory calculation, not a "
             "package result; the two measurements are survey waves "
             "months apart (waves 1-3 vs wave 4), not seed replicates.",
             f"Participants with both waves: {len(both)}.",
             f"Uncorrected real SD (wave 4): "
             f"{both['wave4'].std(ddof=1):.4f}; corrected real SD: "
             f"{corrected_sd_real:.4f}.",
             f"Spread ratio vs corrected real: {ratio_c:.4f}, 90% CI "
             f"[{ci_c[0]:.4f}, {ci_c[1]:.4f}].",
             f"Verdict under one-side-corrected gating: "
             f"{retest_verdict}.",
             "",
             "Keough cannot carry F3: its reference is cell-matched, "
             "not unit-paired, so no pairing exists for a rectifier. "
             "It demonstrates replicate mechanics only.",
             ""]
    (HERE / "demo_report.md").write_text("\n".join(lines))
    print(json.dumps({"gate_ratio": report["gate"]["ratio"],
                      "gate_ci90": report["gate"]["ci90_ratio"],
                      "gate_verdict": report["gate"]["verdict"],
                      "retest": retest}, indent=2))


if __name__ == "__main__":
    main()
