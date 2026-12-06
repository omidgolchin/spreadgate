"""Reports: one JSON document and one short rendering of it.

The verdict block is inseparable: wherever the verdict word appears in
the rendering, the ratio, interval, bounds, correction status, declared
replicate scope, and the conditionality line appear with it. All floats
in the JSON document are rounded to 6 decimals and the rendering prints
exactly those rounded values, so the two can be checked for identity.
"""
from __future__ import annotations

import json

import numpy as np
import pandas as pd

from .contract import ONE_DRAW_SCOPE
from .core import aggregate, paired_frame, per_item_spread, side_values
from .f1 import f1_corrected_spread
from .f3 import affine_rescaling, recalibration_curve
from .gate import DEFAULT_BOUNDS, decide_gate, spread_gate

GATE_LEVEL = ("unit-level score (the unit's mean across its rows/items)")

#: Below this many units on the smaller side, F1 does not gate
#: (named cut regime "few_units"; see build_f1_report).
FEW_UNITS_FLOOR = 50

#: Above this sample excess kurtosis of a side's unit means, F1
#: does not gate (named cut regime "heavy_tailed"). Threshold
#: history in the recovery suite (t(3) unit effects, M = 1000):
#: at 10, gated coverage was 85.8% with a 2.6% wrong-decisive
#: rate; at 5, gated coverage was 87.5% (wrong decisive 1.3%);
#: at 2, only 87 of 1000 replications passed the screen and their
#: gated coverage was 85.1% (wrong decisive 0.1%). No screen
#: restored the [88%, 92%] band: a heavy-tailed sample can look
#: tame while its fourth moment is infinite, so the screen is a
#: partial guard, not a certification — under heavy-tailed unit
#: effects the interval is NOT coverage-validated in v0.1 (see
#: tests/recovery/RESULTS.md). (The width-projection abstention
#: in gate.py/f1.py keeps its own, separate > 10 rule.)
HEAVY_TAIL_KURTOSIS = 2.0

F3_CAVEAT = (
    "F3 intervals are withheld pending redesign and re-validation: "
    "no interval construction for the curve has passed coverage "
    "validation at nominal 90% (the original interval measured "
    "43.5%, M = 200; a redesigned nested unit bootstrap measured "
    "86.0% and 86.2%, M = 500 — both below the [88%, 92%] band). "
    "F3 therefore reports point estimates only; the point estimates "
    "are unaffected by the interval findings.")

WHAT_THIS_DOES_NOT_CHECK = (
    "What this does not check: means/levels, item-level response "
    "patterns, subgroup gaps, and factor structure are not assessed; "
    "spread equivalence is not evidence on any of them.")


def _round(obj):
    if isinstance(obj, dict):
        return {k: _round(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_round(v) for v in obj]
    if isinstance(obj, (bool, np.bool_)):
        return bool(obj)
    if isinstance(obj, (float, np.floating)):
        return round(float(obj), 6)
    if isinstance(obj, (int, np.integer)):
        return int(obj)
    return obj


def build_report(df: pd.DataFrame, *, bounds=DEFAULT_BOUNDS,
                 real_corrected=False, sim_corrected=False,
                 run_curve=True, seed=20261205, n_boot=1000) -> dict:
    """Stage-1 report: honest one-draw mode + gate + (paired) F3 curve."""
    agg = aggregate(df)
    y_real = side_values(agg, "real")
    y_sim = side_values(agg, "sim")
    gate = spread_gate(y_real, y_sim, real_corrected=real_corrected,
                       sim_corrected=sim_corrected, bounds=bounds,
                       paired=True, n_boot=n_boot, seed=seed)
    verdict_block = {
        "verdict": gate["verdict"],
        "ratio": gate["ratio"],
        "ci90_ratio": gate["ci90_ratio"],
        "bounds": gate["bounds"],
        "correction_status": {
            "real": "corrected" if real_corrected else "uncorrected",
            "sim": "corrected" if sim_corrected else "uncorrected"},
        "replicate_scope": ONE_DRAW_SCOPE,
        "gate_level": GATE_LEVEL,
        "conditional_on": "conditional on the declared unit and "
                          "replicate definitions",
        "gating_mode": gate["gating_mode"],
    }
    report = {
        "tool": "spreadgate",
        "stage": "stage1_one_draw",
        "verdict_block": verdict_block,
        "gate": gate,
        "spreads": {
            "uncorrected": {"sd_real": gate["sd_real"],
                            "sd_sim": gate["sd_sim"],
                            "ratio": gate["ratio"]},
            "corrected": None,
            "corrected_note": "no replicate correction is applied in "
                              "the one-draw mode; corrected spreads "
                              "appear only when a side is declared "
                              "corrected by its caller"},
        "n_units": {"real": gate["n_real"], "sim": gate["n_sim"]},
        "what_this_does_not_check": WHAT_THIS_DOES_NOT_CHECK,
    }
    if "item" in df.columns:
        report["per_item_spread"] = per_item_spread(df)
    if run_curve:
        paired = paired_frame(agg)  # raises Refusal A6 when unpaired
        report["f3_recalibration_curve"] = recalibration_curve(
            paired, seed=seed)
        report["f3_validation_caveat"] = F3_CAVEAT
        report["affine_rescaling_separate_estimand"] = affine_rescaling(
            paired, seed=seed)
    return _round(report)


def build_f1_report(df: pd.DataFrame, *, replicate_scope,
                    bounds=DEFAULT_BOUNDS, seed=20261205, n_boot=1000,
                    reference_sd=None, reference_n=None,
                    paired=False) -> dict:
    """Stage-2 report: F1 seed-corrected spread + the directional gate.

    ``replicate_scope`` is required (enforced contract, no default).
    Corrected and uncorrected spreads are reported side by side; when
    F1 refuses (A1 / a named cut regime), the verdict block carries
    the refusal and its components, and no ratio.
    """
    f1 = f1_corrected_spread(
        df, replicate_scope=replicate_scope, bounds=bounds, seed=seed,
        n_boot=n_boot, reference_sd=reference_sd,
        reference_n=reference_n, paired=paired)
    comps = f1["components"]
    corr = {s: bool(comps[s]["corrected"]) for s in ("real", "sim")}

    def _sd(var):
        return float(np.sqrt(var)) if var is not None and var > 0 \
            else None

    uncorr_ratio = None
    if comps["real"]["uncorrected_variance"] > 0:
        uncorr_ratio = float(np.sqrt(
            comps["sim"]["uncorrected_variance"]
            / comps["real"]["uncorrected_variance"]))
    spreads = {
        "uncorrected": {
            "sd_real": _sd(comps["real"]["uncorrected_variance"]),
            "sd_sim": _sd(comps["sim"]["uncorrected_variance"]),
            "ratio": uncorr_ratio},
        "corrected": {
            "sd_real": _sd(comps["real"]["tau2"])
                       if corr["real"] else None,
            "sd_sim": _sd(comps["sim"]["tau2"])
                      if corr["sim"] else None,
            "ratio": f1.get("ratio")},
        "corrected_note": "a side is corrected only when it carries "
                          "replicates; an uncorrected side's spread "
                          "still contains its run-to-run noise",
    }
    if f1["status"] == "refused":
        gate = {"verdict": "refused", "refusal": f1["refusal"],
                "reason": f1["refusal"]["reason"],
                "gating_mode": "refused"}
        ratio, ci = None, None
    else:
        bias = {}
        if not corr["sim"]:
            bias["sim"] = "uncorrected: ratio biased up"
        if not corr["real"]:
            bias["real"] = "uncorrected: ratio biased down"
        if f1.get("crossed_unresolved"):
            gate = {"verdict": "abstain",
                    "reason": "the crossed-seed screen is "
                              "material (A4): in the recovery "
                              "suite the correlation-preserving "
                              "two-way bootstrap interval "
                              "over-covered (95.0% at nominal "
                              "90%), outside its coverage band, "
                              "so v0.1 does not gate when crossed "
                              "seeds are material. The ratio, "
                              "interval, and components are "
                              "reported for diagnosis.",
                    "gating_mode": "crossed_seeds_unresolved_A4",
                    "bias_directions": bias,
                    "projected_widths": f1.get("projected_widths")}
        elif max(v for v in
                 f1.get("unit_mean_excess_kurtosis", {}).values()
                 if v is not None) > HEAVY_TAIL_KURTOSIS:
            # Named cut regime "heavy_tailed": with t(3) unit
            # effects the suite measured 82.3% coverage among
            # produced intervals, and no kurtosis screen restored
            # the coverage band among gated replications (85.8% at
            # a > 10 screen, 87.5% at > 5, 85.1% at > 2). The
            # screen at > 2 is a partial guard, not a
            # certification: v0.1 does not gate on detectable tail
            # weight, and its interval is not coverage-validated
            # under heavy tails. Ratio and interval are reported,
            # labelled.
            gate = {"verdict": "abstain",
                    "reason": "heavy-tailed unit effects (A9): a "
                              "side's unit means have excess "
                              "kurtosis above "
                              f"{HEAVY_TAIL_KURTOSIS:g}; in the "
                              "recovery suite this regime's "
                              "interval under-covered at every "
                              "screen level tried, so v0.1 does "
                              "not gate on detectable tail weight. "
                              "The ratio and interval are reported "
                              "for diagnosis and are not "
                              "coverage-validated under heavy "
                              "tails.",
                    "gating_mode": "heavy_tailed_kurtosis_A9",
                    "bias_directions": bias,
                    "projected_widths": f1.get("projected_widths")}
        elif min(comps["real"]["n_units"],
                 comps["sim"]["n_units"]) < FEW_UNITS_FLOOR:
            # Named cut regime "few_units": at unit counts below
            # the recovery floor the percentile interval measured
            # 87.1% coverage at n = 20 (nominal 90%) and the gate's
            # wrong-decisive rate was 5.0%, both outside their
            # standards, so v0.1 does not gate there. The ratio and
            # interval are reported, labelled, for diagnosis.
            gate = {"verdict": "abstain",
                    "reason": "few-units regime (A10): the smaller "
                              "side has fewer than "
                              f"{FEW_UNITS_FLOOR} units; in the "
                              "recovery suite this regime's "
                              "interval under-covered and its "
                              "wrong-decisive rate exceeded the "
                              "standard, so v0.1 does not gate at "
                              "this unit count. The ratio and "
                              "interval are reported for diagnosis "
                              "and are not coverage-validated at "
                              "this unit count.",
                    "gating_mode": "few_units_below_recovery_floor_A10",
                    "bias_directions": bias,
                    "projected_widths": f1.get("projected_widths")}
        else:
            gate = decide_gate(
                f1["ratio"], f1["ci90_log"], bounds=bounds,
                real_corrected=corr["real"], sim_corrected=corr["sim"],
                bias_directions=bias,
                abstain_payload={
                    "projected_widths": f1.get("projected_widths")})
        gate.update(ratio=f1["ratio"], ci90_ratio=f1["ci90_ratio"],
                    ci90_log=f1["ci90_log"],
                    interval_method=f1["interval_method"])
        ratio, ci = f1["ratio"], f1["ci90_ratio"]
    verdict_block = {
        "verdict": gate["verdict"],
        "ratio": ratio,
        "ci90_ratio": ci,
        "bounds": [float(bounds[0]), float(bounds[1])],
        "correction_status": {
            "real": "corrected" if corr["real"] else "uncorrected",
            "sim": "corrected" if corr["sim"] else "uncorrected"},
        "replicate_scope": f1["replicate_scope"],
        "gate_level": GATE_LEVEL,
        "conditional_on": "conditional on the declared unit and "
                          "replicate definitions",
        "gating_mode": gate["gating_mode"],
    }
    if f1["status"] == "refused":
        verdict_block["refusal"] = f1["refusal"]
    report = {
        "tool": "spreadgate",
        "stage": "stage2_f1",
        "verdict_block": verdict_block,
        "gate": gate,
        "f1": f1,
        "spreads": spreads,
        "n_units": {"real": comps["real"]["n_units"],
                    "sim": comps["sim"]["n_units"]},
        "what_this_does_not_check": WHAT_THIS_DOES_NOT_CHECK,
    }
    if "item" in df.columns:
        report["per_item_spread"] = per_item_spread(df)
    return _round(report)


def to_json(report: dict) -> str:
    return json.dumps(report, indent=2, sort_keys=True)


def _fmt(x):
    return str(x)


def _render_f1_markdown(report: dict) -> str:
    vb = report["verdict_block"]
    cs = vb["correction_status"]
    f1 = report["f1"]
    lines = [
        "# spreadgate report (F1: seed-corrected spread)",
        "",
        "## Verdict",
        f"verdict: {vb['verdict']}",
    ]
    if vb["ratio"] is not None:
        lines += [
            f"spread ratio (sim/real): {_fmt(vb['ratio'])}",
            f"90% CI: [{_fmt(vb['ci90_ratio'][0])}, "
            f"{_fmt(vb['ci90_ratio'][1])}]",
            f"interval method: {report['gate']['interval_method']}",
        ]
        if f1.get("interval_coverage_validated") is False:
            lines.append(
                "interval coverage: NOT coverage-validated in "
                "this mode — "
                + f1["interval_coverage_note"])
        elif f1.get("interval_coverage_validated") is True:
            lines.append(
                "interval coverage: validated — "
                + f1["interval_coverage_note"])
    else:
        lines += [f"refusal: {vb['refusal']['code']} — "
                  f"{vb['refusal']['reason']}"]
    lines += [
        f"equivalence bounds: [{_fmt(vb['bounds'][0])}, "
        f"{_fmt(vb['bounds'][1])}]",
        f"correction status: real={cs['real']}, sim={cs['sim']}",
        f"replicate scope: {vb['replicate_scope']}",
        f"gate level: {vb['gate_level']}",
        f"gating mode: {vb['gating_mode']}",
        vb["conditional_on"],
        "",
        "## Spreads (corrected and uncorrected, side by side)",
        f"uncorrected: sd_real "
        f"{_fmt(report['spreads']['uncorrected']['sd_real'])}, sd_sim "
        f"{_fmt(report['spreads']['uncorrected']['sd_sim'])}, ratio "
        f"{_fmt(report['spreads']['uncorrected']['ratio'])}",
        f"corrected: sd_real "
        f"{_fmt(report['spreads']['corrected']['sd_real'])}, sd_sim "
        f"{_fmt(report['spreads']['corrected']['sd_sim'])}, ratio "
        f"{_fmt(report['spreads']['corrected']['ratio'])}",
        "",
        "## Variance components (F1)",
    ]
    for side in ("real", "sim"):
        c = f1["components"][side]
        lines.append(
            f"{side}: n_units {_fmt(c['n_units'])}, uncorrected "
            f"variance {_fmt(c['uncorrected_variance'])}, mean seed "
            f"noise {_fmt(c['mean_seed_noise'])}, tau2 "
            f"{_fmt(c['tau2'])}, seed share {_fmt(c['seed_share'])}, "
            f"R median {_fmt(c['R_median'])}")
    if f1.get("n_items") is not None:
        lines.append(f"n_items (score aggregation): "
                     f"{_fmt(f1['n_items'])} — the seed share above "
                     f"is the share for the aggregated score, not "
                     f"for a single item")
    lines += ["", report["what_this_does_not_check"]]
    if "per_item_spread" in report:
        pi = report["per_item_spread"]
        lines += ["",
                  "## Per-item spread (reported alongside the "
                  "unit-level gate)",
                  f"items: {pi['n_items']}",
                  f"per-item spread ratio (sim/real): median "
                  f"{_fmt(pi['median_ratio'])}, IQR "
                  f"[{_fmt(pi['q25_ratio'])}, {_fmt(pi['q75_ratio'])}]"]
    return "\n".join(lines) + "\n"


def render_markdown(report: dict) -> str:
    if report.get("stage") == "stage2_f1":
        return _render_f1_markdown(report)
    vb = report["verdict_block"]
    cs = vb["correction_status"]
    lines = [
        "# spreadgate report",
        "",
        "## Verdict",
        f"verdict: {vb['verdict']}",
        f"spread ratio (sim/real): {_fmt(vb['ratio'])}",
        f"90% CI: [{_fmt(vb['ci90_ratio'][0])}, "
        f"{_fmt(vb['ci90_ratio'][1])}]",
        f"equivalence bounds: [{_fmt(vb['bounds'][0])}, "
        f"{_fmt(vb['bounds'][1])}]",
        f"correction status: real={cs['real']}, sim={cs['sim']}",
        f"replicate scope: {vb['replicate_scope']}",
        f"gate level: {vb['gate_level']}",
        f"gating mode: {vb['gating_mode']}",
        vb["conditional_on"],
        "",
        "## Spreads (uncorrected, one-draw mode)",
        f"sd_real: {_fmt(report['spreads']['uncorrected']['sd_real'])}",
        f"sd_sim: {_fmt(report['spreads']['uncorrected']['sd_sim'])}",
        "",
        report["what_this_does_not_check"],
    ]
    if "per_item_spread" in report:
        pi = report["per_item_spread"]
        lines += ["",
                  "## Per-item spread (reported alongside the "
                  "unit-level gate)",
                  "The gate above operates on the unit-level score; "
                  "per-item spread is reported alongside because the "
                  "two levels can disagree.",
                  f"items: {pi['n_items']}",
                  f"per-item spread ratio (sim/real): median "
                  f"{_fmt(pi['median_ratio'])}, IQR "
                  f"[{_fmt(pi['q25_ratio'])}, {_fmt(pi['q75_ratio'])}]"]
    if "f3_recalibration_curve" in report:
        curve = report["f3_recalibration_curve"]
        lines += ["", "## Recalibration curve (rectified variance)",
                  f"paired units: {curve['n_paired']}",
                  "point estimates only — intervals are withheld "
                  "pending redesign and re-validation",
                  report["f3_validation_caveat"]]
        for p in curve["points"]:
            lines.append(
                f"n={p['n_calibration']}: rectified variance "
                f"{_fmt(p['rectified_variance_median'])}, "
                f"corrected spread ratio "
                f"{_fmt(p['corrected_spread_ratio'])}")
        rs = report["affine_rescaling_separate_estimand"]
        lines += ["", "## Affine rescaling (separate estimand)",
                  f"crossfitted rescaled spread ratio: "
                  f"{_fmt(rs['crossfitted_rescaled_spread_ratio'])}",
                  f"measures: {rs['measures']}",
                  f"slope (full fit): {_fmt(rs['slope_full_fit'])}, "
                  f"sim-real correlation: "
                  f"{_fmt(rs['correlation_sim_real'])}, raw spread "
                  f"ratio: {_fmt(rs['raw_spread_ratio'])}",
                  rs["note"]]
    return "\n".join(lines) + "\n"
