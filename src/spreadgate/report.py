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
from scipy import stats

from .contract import ONE_DRAW_SCOPE, Refusal
from .core import aggregate, paired_frame, per_item_spread, side_values
from .f1 import f1_corrected_spread
from .f3 import affine_rescaling, recalibration_curve
from .gate import DEFAULT_BOUNDS, _projected_widths, decide_gate, spread_gate
from .shape import shape_complements

GATE_LEVEL = ("unit-level score (the unit's mean across its rows/items)")

#: Below this many units on the smaller side, F1 does not gate
#: (named cut regime "few_units"; see build_f1_report).
FEW_UNITS_FLOOR = 100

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
    "F3 intervals are withheld: no interval construction for the "
    "curve has passed coverage validation at nominal 90% in both "
    "validation regimes (band [88%, 92%], M = 500). The current "
    "candidate — an outer unit bootstrap of the bias-corrected "
    "curve point — measured 87.8% at calibration n = 100 and "
    "89.8% at n = 50: one regime in band, one just below. Earlier "
    "constructions measured 43.5% (M = 200) and 86.0%/86.2% "
    "(M = 500). F3 therefore reports point estimates and repeat "
    "precision only; the point estimates are unaffected by the "
    "interval findings.")

WHAT_THIS_DOES_NOT_CHECK = (
    "What this does not check: means/levels, item-level response "
    "patterns, subgroup gaps, and factor structure are not assessed; "
    "spread equivalence is not evidence on any of them.")


def _apply_asserted_correction_guards(gate: dict, y_real, y_sim) -> dict:
    """Guards for a caller-asserted correction in the one-draw mode.

    The same guards build_f1_report applies to a package-computed
    correction: A9 (heavy-tailed unit means) and A10 (few units)
    turn any gate verdict into a computed abstention. In addition,
    "accept" is withheld whenever the correction it would rest on
    is caller-asserted rather than package-computed.
    """
    gate = dict(gate)
    kurt_max = max(float(stats.kurtosis(y_real)),
                   float(stats.kurtosis(y_sim)))
    n_min = min(len(y_real), len(y_sim))
    width = gate["ci90_log"][1] - gate["ci90_log"][0]
    payload = {"projected_widths": _projected_widths(
        width, n_min, kurt_max, boundary=False)}
    if kurt_max > HEAVY_TAIL_KURTOSIS:
        gate.update(
            verdict="abstain",
            reason="heavy-tailed unit effects (A9): a side's unit "
                   "means have excess kurtosis above "
                   f"{HEAVY_TAIL_KURTOSIS:g}; the gate does not "
                   "decide on detectable tail weight, and a "
                   "caller-asserted correction does not change "
                   "that. The ratio and interval are reported for "
                   "diagnosis.",
            gating_mode="heavy_tailed_kurtosis_A9", **payload)
    elif n_min < FEW_UNITS_FLOOR:
        gate.update(
            verdict="abstain",
            reason="few-units regime (A10): the smaller side has "
                   f"fewer than {FEW_UNITS_FLOOR} units; the gate "
                   "does not decide at this unit count, and a "
                   "caller-asserted correction does not change "
                   "that. The ratio and interval are reported for "
                   "diagnosis.",
            gating_mode="few_units_below_recovery_floor_A10",
            **payload)
    elif gate["verdict"] == "accept":
        gate.update(
            verdict="abstain",
            reason="accept withheld: in the one-draw mode the "
                   "correction status is caller-asserted, not "
                   "computed by spreadgate, so the full gate's "
                   "accept does not fire. Use build_f1_report on "
                   "replicate data for a package-computed "
                   "correction.",
            accept_withheld="caller_asserted_correction", **payload)
    return gate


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


def _f1_shape(df):
    """Shape complements from unit means, or None with a note.

    Reference-summary mode has no real rows, so no shape
    distance exists there; that absence is stated, not filled.
    """
    try:
        agg = aggregate(df)
        return shape_complements(side_values(agg, "real"),
                                 side_values(agg, "sim"))
    except Refusal:
        return None


def build_report(df: pd.DataFrame, *, bounds=DEFAULT_BOUNDS,
                 real_corrected: bool = False,
                 sim_corrected: bool = False, run_curve: bool = True,
                 seed: int = 20261205, n_boot: int = 1000) -> dict:
    """One-draw report: honest one-draw mode + gate + (paired) F3 curve.

    The ``real_corrected`` / ``sim_corrected`` flags are the caller's
    assertion that a side's spread was seed-corrected outside the
    package. The package cannot verify that assertion from one-draw
    data, so it is labelled caller-asserted everywhere it appears,
    the same A9/A10 guards as the F1 report apply, and an "accept"
    verdict is withheld: accept requires a package-computed
    correction (see build_f1_report), not an asserted one.

    Parameters
    ----------
    df : pandas.DataFrame
        Long table: ``unit_id``, ``source``, ``value`` (optional
        ``item``). One draw per unit; replicate columns are not
        used in this mode.
    bounds : tuple of float
        Equivalence bounds on the ratio scale (default
        ``(0.80, 1.25)``).
    real_corrected, sim_corrected : bool
        Caller-asserted correction flags (see above).
    run_curve : bool
        Also compute the F3 recalibration curve when the units
        are paired (same ``unit_id`` on both sides). Unpaired
        data skip the curve with a note, not a refusal.
    seed, n_boot : int
        Bootstrap seed and replicate count.

    Returns
    -------
    dict
        The report document (stage ``"one_draw"``): an inseparable
        ``verdict_block`` (verdict, ratio, interval, bounds,
        correction status and basis, scope, gate level,
        conditionality line), the ``gate`` detail, corrected and
        uncorrected ``spreads``, unit counts, per-item spread when
        an ``item`` column is present, and — when paired and
        ``run_curve`` — the ``f3_recalibration_curve`` with its
        validation caveat and the separate affine-rescaling
        estimand. With neither side corrected the verdict is
        ``descriptive_only``: the gate never fires on one-draw
        data. Serialize with :func:`to_json`, render with
        :func:`render_markdown`.

    Raises
    ------
    Refusal
        A5 on degenerate input (missing columns, missing or
        non-numeric values, a side with fewer than 3 units or
        zero spread).

    Examples
    --------
    >>> import numpy as np
    >>> import pandas as pd
    >>> import spreadgate as sg
    >>> rng = np.random.default_rng(0)
    >>> rows = [(u, s, rng.normal(0, sd))
    ...         for u in range(200)
    ...         for s, sd in (("real", 1.0), ("sim", 0.75))]
    >>> df = pd.DataFrame(rows, columns=["unit_id", "source",
    ...                                  "value"])
    >>> rep = sg.build_report(df, run_curve=False)
    >>> rep["verdict_block"]["verdict"]
    'descriptive_only'
    """
    agg = aggregate(df)
    y_real = side_values(agg, "real")
    y_sim = side_values(agg, "sim")
    gate = spread_gate(y_real, y_sim, real_corrected=real_corrected,
                       sim_corrected=sim_corrected, bounds=bounds,
                       paired=True, n_boot=n_boot, seed=seed)
    if real_corrected or sim_corrected:
        gate = _apply_asserted_correction_guards(gate, y_real, y_sim)
    correction_basis = (
        "caller-asserted (not computed or verified by spreadgate)"
        if (real_corrected or sim_corrected) else
        "none: one-draw data, no correction claimed")
    gate["correction_basis"] = correction_basis
    verdict_block = {
        "verdict": gate["verdict"],
        "ratio": gate["ratio"],
        "ci90_ratio": gate["ci90_ratio"],
        "bounds": gate["bounds"],
        "correction_status": {
            "real": "corrected" if real_corrected else "uncorrected",
            "sim": "corrected" if sim_corrected else "uncorrected"},
        "correction_basis": correction_basis,
        "replicate_scope": ONE_DRAW_SCOPE,
        "gate_level": GATE_LEVEL,
        "conditional_on": "conditional on the declared unit and "
                          "replicate definitions",
        "gating_mode": gate["gating_mode"],
        "shape_complements": shape_complements(y_real, y_sim),
    }
    report = {
        "tool": "spreadgate",
        "stage": "one_draw",
        "verdict_block": verdict_block,
        "gate": gate,
        "spreads": {
            "uncorrected": {"sd_real": gate["sd_real"],
                            "sd_sim": gate["sd_sim"],
                            "ratio": gate["ratio"]},
            "corrected": None,
            "corrected_note": "no replicate correction is applied in "
                              "the one-draw mode; a side marked "
                              "corrected is marked on its caller's "
                              "assertion, which spreadgate does not "
                              "compute or verify from one-draw data"},
        "n_units": {"real": gate["n_real"], "sim": gate["n_sim"]},
        "what_this_does_not_check": WHAT_THIS_DOES_NOT_CHECK,
    }
    if "item" in df.columns:
        report["per_item_spread"] = per_item_spread(df)
    if run_curve:
        try:
            paired = paired_frame(agg)
        except Refusal as refusal:
            if refusal.code != "A6":
                raise
            # Unpaired data are a normal input for the one-draw
            # mode, not an error: skip the curve with a note instead
            # of refusing the whole report.
            report["f3_recalibration_curve"] = None
            report["f3_status"] = (
                "skipped: the recalibration curve requires paired "
                "units (the same unit_id on the real and sim "
                f"sides); pairing failed ({refusal.reason}) "
                "The gate above does not need pairing.")
            report["affine_rescaling_separate_estimand"] = None
        else:
            report["f3_recalibration_curve"] = recalibration_curve(
                paired, seed=seed)
            report["f3_validation_caveat"] = F3_CAVEAT
            report["affine_rescaling_separate_estimand"] = \
                affine_rescaling(paired, seed=seed)
    return _round(report)


def build_f1_report(df: pd.DataFrame, *,
                    replicate_scope: str | None = None,
                    bounds=DEFAULT_BOUNDS, seed: int = 20261205,
                    n_boot: int = 1000,
                    reference_sd: float | None = None,
                    reference_n: int | None = None,
                    paired: bool = False) -> dict:
    """F1 report: seed-corrected spread + the directional gate.

    ``replicate_scope`` must be declared explicitly (enforced
    contract, no default): omitting it raises a Refusal (A8) that
    says what to declare, not a bare TypeError.
    Corrected and uncorrected spreads are reported side by side; when
    F1 refuses (A1 / a named cut regime), the verdict block carries
    the refusal and its components, and no ratio.

    Parameters
    ----------
    df : pandas.DataFrame
        Long table: ``unit_id``, ``source``, ``replicate``,
        ``value`` (optional ``item``, ``config``).
    replicate_scope : str
        The enforced declaration. ``"seed_only"`` is the only
        scope that runs in this version; every other declaration
        refuses (A8) with what to declare instead.
    bounds : tuple of float
        Equivalence bounds on the ratio scale (default
        ``(0.80, 1.25)``).
    seed, n_boot : int
        Bootstrap seed and replicate count.
    reference_sd, reference_n : float, int
        Reference-summary mode: the real side as a published SD
        and its n, instead of real rows. The interval in this
        mode is coverage-validated in the tested regime shape
        (reference n = 400, sim 200 units x R = 5; see
        VALIDATION.md).
    paired : bool
        Declare the same physical units on both sides.

    Returns
    -------
    dict
        The report document (stage ``"f1"``): the inseparable
        ``verdict_block``, the ``gate`` outcome (``accept`` /
        ``refine`` / ``abstain`` / ``refused`` with its reason and
        gating mode), the full ``f1`` document (components,
        interval, screens), corrected and uncorrected spreads
        side by side, and per-item spread when an ``item``
        column is present. Abstentions are computed: they carry
        the interval, the bias directions and projected widths
        at larger unit counts.

    Raises
    ------
    Refusal
        A8 — scope missing or not ``seed_only``. A5 — degenerate
        input or no replicates anywhere. (A1/A7 outcomes return
        as a ``refused`` verdict block inside the document, not
        an exception.)

    Examples
    --------
    >>> import numpy as np
    >>> import pandas as pd
    >>> import spreadgate as sg
    >>> rng = np.random.default_rng(7)
    >>> rows = []
    >>> for u in range(400):
    ...     re_ = rng.normal(0, 1.0)
    ...     se_ = rng.normal(0, 0.7)
    ...     for r in range(5):
    ...         rows.append((u, "real", r, re_ + rng.normal(0, 0.8)))
    ...         rows.append((u, "sim", r, se_ + rng.normal(0, 0.8)))
    >>> df = pd.DataFrame(rows, columns=["unit_id", "source",
    ...                                  "replicate", "value"])
    >>> rep = sg.build_f1_report(df, replicate_scope="seed_only")
    >>> rep["verdict_block"]["verdict"]
    'refine'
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
        "correction_basis": "computed by spreadgate from the "
                            "replicate data",
        "replicate_scope": f1["replicate_scope"],
        "gate_level": GATE_LEVEL,
        "conditional_on": "conditional on the declared unit and "
                          "replicate definitions",
        "gating_mode": gate["gating_mode"],
        "shape_complements": _f1_shape(df),
    }
    if f1["status"] == "refused":
        verdict_block["refusal"] = f1["refusal"]
    report = {
        "tool": "spreadgate",
        "stage": "f1",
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


def report(df: pd.DataFrame, *, mode: str = "one_draw",
           **kwargs) -> dict:
    """The one entry point: build a spreadgate report for ``df``.

    ``mode`` selects the analysis by the shape of the data:

    - ``"one_draw"`` (default): one draw per unit; the honest
      one-draw gate plus, when the units are paired, the F3
      recalibration curve. Keyword arguments go to build_report.
    - ``"replicates"``: units carry replicate draws; the F1
      seed-corrected spread. Requires ``replicate_scope=...``;
      keyword arguments go to build_f1_report.

    build_report and build_f1_report remain available as the
    mode-specific names.

    Parameters
    ----------
    df : pandas.DataFrame
        Long table: ``unit_id``, ``source``, ``value``, plus
        ``replicate`` for the replicates mode (optional ``item``,
        ``config``).
    mode : str
        ``"one_draw"`` or ``"replicates"``.
    **kwargs
        Forwarded to :func:`build_report` or
        :func:`build_f1_report` according to ``mode``.

    Returns
    -------
    dict
        The report document of the selected mode.

    Raises
    ------
    Refusal
        A5 for an unknown ``mode``; otherwise whatever the
        selected builder raises (A8/A5, see
        :func:`build_f1_report` and :func:`build_report`).

    Examples
    --------
    >>> import numpy as np
    >>> import pandas as pd
    >>> import spreadgate as sg
    >>> rng = np.random.default_rng(0)
    >>> rows = [(u, s, rng.normal(0, sd))
    ...         for u in range(200)
    ...         for s, sd in (("real", 1.0), ("sim", 0.75))]
    >>> df = pd.DataFrame(rows, columns=["unit_id", "source",
    ...                                  "value"])
    >>> sg.report(df, mode="one_draw",
    ...           run_curve=False)["verdict_block"]["verdict"]
    'descriptive_only'
    """
    if mode == "one_draw":
        return build_report(df, **kwargs)
    if mode == "replicates":
        return build_f1_report(df, **kwargs)
    raise Refusal("A5", f"unknown mode {mode!r}; expected "
                        "'one_draw' or 'replicates'.")


def to_json(report: dict) -> str:
    """Serialize a report dict to its JSON document (a string).

    The JSON document and the markdown rendering carry the same
    numbers: every float was rounded to 6 decimals when the report
    was built, and the rendering prints exactly those values.

    Parameters
    ----------
    report : dict
        A report document.

    Returns
    -------
    str
        The JSON document (keys sorted, 2-space indent).

    Examples
    --------
    >>> import json
    >>> import spreadgate as sg
    >>> doc = json.loads(sg.to_json({"verdict": "abstain"}))
    >>> doc["verdict"]
    'abstain'
    """
    return json.dumps(report, indent=2, sort_keys=True)


def _fmt(x):
    return str(x)


def _shape_lines(vb):
    shape = vb.get("shape_complements")
    if not shape:
        return ["shape complements: not available (no real "
                "unit rows in this mode)"]
    return [
        "shape complements (descriptive only, mean-centred, "
        "not a gate): "
        f"Wasserstein {_fmt(shape['wasserstein'])} "
        f"({_fmt(shape['wasserstein_per_real_sd'])} per real SD), "
        f"energy {_fmt(shape['energy'])} "
        f"({_fmt(shape['energy_per_real_sd'])} per real SD)"]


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
        f"correction basis: {vb['correction_basis']}",
        f"replicate scope: {vb['replicate_scope']}",
        f"gate level: {vb['gate_level']}",
        f"gating mode: {vb['gating_mode']}",
        *_shape_lines(vb),
        vb["conditional_on"],
        "imputed cells: " + ", ".join(
            f"{side}={_fmt(f1['components'][side].get('n_imputed_cells', 0))} "
            f"(share {_fmt(f1['components'][side].get('imputed_cell_share', 0.0))})"
            for side in ("real", "sim")),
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
            f"R median {_fmt(c['R_median'])}, imputed cells "
            f"{_fmt(c.get('n_imputed_cells', 0))} "
            f"(share {_fmt(c.get('imputed_cell_share', 0.0))})")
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


def _render_subgroups_markdown(report: dict) -> str:
    pooled = report["pooled"]["verdict_block"]
    lines = [
        "# spreadgate report (subgroups)",
        "",
        f"subgroup column: {report['by']} "
        f"({report['n_subgroups']} subgroups, all shown)",
        f"pooled verdict: {pooled['verdict']} "
        + (f"(ratio {_fmt(pooled['ratio'])}, 90% CI "
           f"[{_fmt(pooled['ci90_ratio'][0])}, "
           f"{_fmt(pooled['ci90_ratio'][1])}], bounds "
           f"[{_fmt(report['bounds'][0])}, "
           f"{_fmt(report['bounds'][1])}])"
           if pooled.get("ratio") is not None
           else "(no ratio; see pooled report)"),
        report["relationship"],
        "",
        "| subgroup | verdict | ratio [90% CI] | units "
        "real/sim | share real/sim | mean diff (descriptive) |",
        "|---|---|---|---|---|---|",
    ]
    for row in report["summary"]:
        ratio = ("-" if row["ratio"] is None else
                 f"{_fmt(row['ratio'])} "
                 f"[{_fmt(row['ci90_ratio'][0])}, "
                 f"{_fmt(row['ci90_ratio'][1])}]")
        md = row["mean_difference_sim_minus_real"]
        mean_diff = "-" if md is None else _fmt(round(md, 3))
        lines.append(
            f"| {row['subgroup']} | {row['verdict']} | {ratio} "
            f"| {row['n_units']['real']}/{row['n_units']['sim']} "
            f"| {_fmt(round(row['share']['real'], 3))}/"
            f"{_fmt(round(row['share']['sim'], 3))} "
            f"| {mean_diff} |")
        if row["reason"]:
            lines.append(f"  - {row['subgroup']}: {row['reason']}")
    lines += ["",
              "verdict counts: " + ", ".join(
                  f"{k}={v}" for k, v in
                  sorted(report["counts"].items())),
              report["multiplicity_note"],
              report["scope_note"],
              report["what_this_does_not_check"] or ""]
    return "\n".join(lines) + "\n"


def render_markdown(report: dict) -> str:
    """Render a report dict as a short markdown document.

    The verdict block is inseparable in the rendering: the verdict
    word always appears together with the ratio, interval, bounds,
    correction status and basis, declared replicate scope, gate
    level, and the conditionality line. The numbers printed are
    exactly the (rounded) numbers in the JSON document.

    Parameters
    ----------
    report : dict
        A report document from :func:`report`, :func:`build_report`
        or :func:`build_f1_report`.

    Returns
    -------
    str
        The markdown rendering.

    Examples
    --------
    >>> import numpy as np
    >>> import pandas as pd
    >>> import spreadgate as sg
    >>> rng = np.random.default_rng(0)
    >>> rows = [(u, s, rng.normal(0, sd))
    ...         for u in range(200)
    ...         for s, sd in (("real", 1.0), ("sim", 0.75))]
    >>> df = pd.DataFrame(rows, columns=["unit_id", "source",
    ...                                  "value"])
    >>> text = sg.render_markdown(sg.build_report(
    ...     df, run_curve=False))
    >>> text.splitlines()[0]
    '# spreadgate report'
    """
    if report.get("stage") == "variance_allocation":
        from .variance_allocation import (
            render_variance_allocation_markdown)
        return render_variance_allocation_markdown(report)
    if report.get("stage") == "tail_panel":
        from .tail_panel import render_tail_panel_markdown
        return render_tail_panel_markdown(report)
    if report.get("stage") == "battery":
        from .battery import render_battery_markdown
        return render_battery_markdown(report)
    if report.get("stage") == "subgroups":
        return _render_subgroups_markdown(report)
    if report.get("stage") == "f1":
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
        f"correction basis: {vb['correction_basis']}",
        f"replicate scope: {vb['replicate_scope']}",
        f"gate level: {vb['gate_level']}",
        f"gating mode: {vb['gating_mode']}",
        *_shape_lines(vb),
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
    if report.get("f3_recalibration_curve") is None \
            and "f3_status" in report:
        lines += ["", "## Recalibration curve (rectified variance)",
                  report["f3_status"]]
    if report.get("f3_recalibration_curve"):
        curve = report["f3_recalibration_curve"]
        lines += ["", "## Recalibration curve (rectified variance)",
                  f"paired units: {curve['n_paired']}",
                  "curve points: the average over subsamples of "
                  "this dataset (the curve averages subsamples of "
                  "one fixed sample and converges to the "
                  "full-sample estimate)",
                  "point estimates and repeat precision only — "
                  "intervals are withheld (no construction has "
                  "passed coverage validation); the Wald candidate "
                  "interval is candidate_pending_validation only",
                  report["f3_validation_caveat"]]
        for p in curve["points"]:
            line = (
                f"n={p['n_calibration']}: rectified variance "
                f"{_fmt(p['rectified_variance'])} "
                f"(repeat SD {_fmt(p['rectified_variance_repeat_sd'])}, "
                f"repeat SD (finite-population corrected) "
                f"{_fmt(p.get('rectified_variance_repeat_sd_fpc'))}, "
                f"IQR [{_fmt(p['rectified_variance_repeat_q25'])}, "
                f"{_fmt(p['rectified_variance_repeat_q75'])}]), "
                f"corrected spread ratio "
                f"{_fmt(p['corrected_spread_ratio'])}")
            if p["rectified_variance_ci90_pointwise"] is not None:
                ci = p["rectified_variance_ci90_pointwise"]
                line += f", 90% CI [{_fmt(ci[0])}, {_fmt(ci[1])}]"
            lines.append(line)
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
