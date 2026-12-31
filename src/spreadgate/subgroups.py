"""Subgroup spread: the gate inside each subgroup.

Pooled spread mixes within-group heterogeneity with between-group
mean separation. A simulator can pass pooled while being too
uniform inside every group, if its group means are too far apart.
This module runs the existing gate per subgroup and reports the
pooled verdict beside them, never instead of them.

Honesty rules, enforced in the output document:

- Every subgroup present in the data is shown; none is
  suppressed, however small. Small subgroups abstain with the
  reason named (the gate does not decide below about 100 units
  per side).
- Intervals are per-subgroup, not simultaneous. There is no
  family verdict and no "all groups pass" claim: with many
  subgroups, some decisive verdicts are expected by chance, and
  the counts of accept / refine / abstain are shown so that
  multiplicity is visible, not asserted away.
- A subgroup verdict is about within-group heterogeneity only.
  Group means, subgroup gaps and representativeness are not
  assessed; the real-vs-sim group mean difference and group
  shares are shown descriptively so the omission is visible.
- No partial pooling: each subgroup stands on its own units.
  Pooling would change the estimand and needs its own
  validation.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from scipy import stats

from .contract import Refusal
from .core import aggregate
from .gate import DEFAULT_BOUNDS
from .report import build_f1_report, build_report

MULTIPLICITY_NOTE = (
    "intervals are per-subgroup, not simultaneous: there is no "
    "family verdict and no 'all groups pass' claim. In a "
    "joint-rate simulation (normal unit effects) any subgroup "
    "was wrong in at most 1/600 replications inside/outside "
    "the band for k<=8, but with every subgroup on the band "
    "edge at least one accepted in 33.8% of k=8 families; "
    "read the accept/refine/abstain counts, and treat slices "
    "chosen after seeing these results as exploratory.")

SCOPE_NOTE = (
    "within-group heterogeneity only: group means, subgroup "
    "gaps, correlations and representativeness are not "
    "assessed. A subgroup accept is not subgroup validation.")


def _unit_group(df: pd.DataFrame, by: str) -> pd.Series:
    """One subgroup label per (unit, source); refuse ambiguity."""
    labels = df.groupby(["unit_id", "source"])[by].nunique()
    if (labels > 1).any():
        raise Refusal(
            "A5", f"subgroup column {by!r} is not constant "
            "within a unit and source; a unit cannot belong to "
            "two subgroups on the same side.")
    return df.groupby(["unit_id", "source"])[by].first()




def subgroup_report(df: pd.DataFrame, *, by: str,
                    mode: str = "replicates",
                    bounds=DEFAULT_BOUNDS, **kwargs) -> dict:
    """Pooled verdict plus the gate inside each subgroup.

    Parameters
    ----------
    df : pandas.DataFrame
        Long table as for :func:`spreadgate.report`, plus the
        subgroup column named by ``by``. The label must be
        constant within each (unit, source).
    by : str
        Subgroup column name (for example ``"segment"``).
    mode : str
        ``"replicates"`` (default; requires
        ``replicate_scope=...``) or ``"one_draw"``, forwarded
        to the pooled and per-subgroup reports. One-draw mode
        never gates, pooled or per subgroup: every verdict is
        ``descriptive_only`` there.
    bounds : tuple of float
        Equivalence bounds, same for pooled and subgroups.
    **kwargs
        Forwarded to the report builder (seed, n_boot, and
        mode-specific arguments). Reference-summary mode is
        not supported here: a summary SD has no subgroups.

    Returns
    -------
    dict
        ``pooled`` (full report), ``subgroups`` (name -> full
        report), ``summary`` rows (verdict, ratio, interval,
        unit counts, shares, descriptive mean difference,
        abstain/refusal reason), verdict ``counts``, the
        pooled-vs-subgroup ``relationship`` sentence, and the
        multiplicity and scope notes.

    Raises
    ------
    Refusal
        A5 if ``by`` is missing, has missing labels, is not
        constant within a unit, or mode is unknown.
    """
    if not isinstance(df, pd.DataFrame):
        raise Refusal("A5", "input must be a pandas DataFrame.")
    if by not in df.columns:
        raise Refusal(
            "A5", f"subgroup column {by!r} not in the table; "
            f"columns present: {list(df.columns)}")
    if df[by].isna().any():
        raise Refusal(
            "A5", f"subgroup column {by!r} contains missing "
            "labels; assign every row a subgroup or drop the "
            "rows explicitly before calling.")
    if kwargs.get("reference_sd") is not None:
        raise Refusal(
            "A5", "reference-summary mode has no subgroups: "
            "the real side is a published SD, not unit rows.")
    if mode not in ("replicates", "one_draw"):
        raise Refusal(
            "A5", f"unknown mode {mode!r}; expected "
            "'replicates' or 'one_draw'.")
    _unit_group(df, by)  # ambiguity check before any gating
    labels = list(df[by].unique())
    if len({str(x) for x in labels}) != len(labels):
        raise Refusal(
            "A5", f"subgroup labels in {by!r} collide when "
            "written as text (for example 1 and '1'); rename "
            "them so every subgroup stays distinguishable.")

    def build(frame):
        if mode == "replicates":
            return build_f1_report(frame, bounds=bounds, **kwargs)
        return build_report(frame, bounds=bounds, **kwargs)

    pooled = build(df)
    agg = aggregate(df)
    unit_labels = _unit_group(df, by)
    agg = agg.join(unit_labels.rename(by),
                   on=["unit_id", "source"])
    totals = {s: int((agg["source"] == s).sum())
              for s in ("real", "sim")}

    subgroups = {}
    summary = []
    for name in sorted(df[by].unique(), key=str):
        frame = df[df[by] == name]
        try:
            rep = build(frame)
        except Refusal as refusal:
            rep = {"verdict_block": {
                "verdict": "refused", "ratio": None,
                "ci90_ratio": None,
                "bounds": [float(bounds[0]), float(bounds[1])],
                "gating_mode": "refused",
                "refusal": {"code": refusal.code,
                            "reason": refusal.reason}}}
        subgroups[str(name)] = rep
        vb = rep["verdict_block"]
        counts = {}
        means = {}
        for side in ("real", "sim"):
            part = agg[(agg["source"] == side)
                       & (agg[by] == name)]
            counts[side] = int(len(part))
            means[side] = (float(part["unit_value"].mean())
                           if len(part) else None)
        reason = None
        gate = rep.get("gate", {})
        if vb["verdict"] in ("abstain", "refused"):
            reason = gate.get("reason") or vb.get(
                "refusal", {}).get("reason")
        summary.append({
            "subgroup": str(name),
            "verdict": vb["verdict"],
            "ratio": vb.get("ratio"),
            "ci90_ratio": vb.get("ci90_ratio"),
            "n_units": counts,
            "share": {s: (counts[s] / totals[s]
                          if totals[s] else None)
                      for s in counts},
            "mean_unit_value": means,
            "mean_difference_sim_minus_real": (
                means["sim"] - means["real"]
                if None not in means.values() else None),
            "reason": reason,
        })

    counts = {}
    for row in summary:
        counts[row["verdict"]] = counts.get(row["verdict"], 0) + 1
    pooled_verdict = pooled["verdict_block"]["verdict"]
    decisive_bad = [r["subgroup"] for r in summary
                    if r["verdict"] == "refine"]
    if pooled_verdict == "accept" and decisive_bad:
        relationship = (
            "pooled accept does not carry to subgroups: "
            f"{len(decisive_bad)} of {len(summary)} subgroups "
            f"refine marginally ({', '.join(decisive_bad)}); "
            "intervals are per-subgroup, not simultaneous, "
            "and there is no family verdict. Pooled use only "
            "until the refining "
            "subgroups are resolved.")
    elif decisive_bad:
        relationship = (
            f"pooled verdict {pooled_verdict}; "
            f"{len(decisive_bad)} of {len(summary)} subgroups "
            f"refine ({', '.join(decisive_bad)}).")
    else:
        relationship = (
            f"pooled verdict {pooled_verdict}; no subgroup "
            "refines. Non-accepting subgroups are undecided "
            "or unassessed, not passing.")
    return {
        "tool": "spreadgate",
        "stage": "subgroups",
        "by": by,
        "mode": mode,
        "bounds": [float(bounds[0]), float(bounds[1])],
        "pooled": pooled,
        "subgroups": subgroups,
        "summary": summary,
        "counts": counts,
        "n_subgroups": len(summary),
        "relationship": relationship,
        "multiplicity_note": MULTIPLICITY_NOTE,
        "scope_note": SCOPE_NOTE,
        "what_this_does_not_check": pooled.get(
            "what_this_does_not_check"),
    }
