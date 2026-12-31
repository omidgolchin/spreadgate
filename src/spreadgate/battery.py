"""Battery/family reporting: item x subgroup verdicts.

A researcher or synthetic-data team rarely decides on one pooled
number. The decision unit is a battery: many items, each inside
several subgroups. This module runs the existing subgroup gate
per item and shows every item x subgroup cell.

Honesty rules, enforced in the output document:

- Every item and every subgroup present in the data is shown,
  and every item x subgroup combination is a cell, including
  combinations with no rows on a side (shown as refused with
  the reason, never silently omitted).
- Intervals are per-cell, not simultaneous. There is no family
  verdict and no "battery passes" claim. A joint-rate
  simulation (VALIDATION.md) measured any-cell-wrong at 0/400
  in the inside 4x4 regimes (upper Wilson 95% bound 0.95%),
  partly abstention-driven; at the band edge at least one cell
  accepted in 55.8% of 16-cell batteries, so single accepts
  compound and no family verdict is offered. Counts of
  accept / refine / abstain / refused / descriptive_only are
  shown overall, per item and per subgroup so multiplicity is
  visible, not asserted away.
- Cells chosen after seeing these results are exploratory.
"""
from __future__ import annotations

import pandas as pd

from .contract import Refusal
from .gate import DEFAULT_BOUNDS
from .subgroups import _unit_group, subgroup_report

BATTERY_MULTIPLICITY_NOTE = (
    "intervals are per-cell, not simultaneous: there is no "
    "family verdict and no 'battery passes' claim. In a "
    "joint-rate simulation (normal unit effects, n=150/cell) "
    "no cell was wrong in 400 inside 4x4 batteries, but with "
    "every cell on the band edge at least one accepted in "
    "55.8% of batteries; decisive verdicts compound across "
    "cells. Read the verdict counts overall, "
    "per item and per subgroup (pooled per-item verdicts in "
    "the document are counted separately in "
    "counts_pooled_by_item and are likewise per-item, not "
    "simultaneous), and treat cells chosen after "
    "seeing these results as exploratory.")

BATTERY_SCOPE_NOTE = (
    "each cell is within-subgroup heterogeneity for one item "
    "only: item means, subgroup gaps, correlations across "
    "items and representativeness are not assessed. A cell "
    "accept is not battery validation.")


def _check_labels(df, column, kind):
    if column not in df.columns:
        raise Refusal(
            "A5", f"{kind} column {column!r} not in the table; "
            f"columns present: {list(df.columns)}")
    if df[column].isna().any():
        raise Refusal(
            "A5", f"{kind} column {column!r} contains missing "
            "labels; assign every row a label or drop the rows "
            "explicitly before calling.")
    labels = list(df[column].unique())
    if len({str(x) for x in labels}) != len(labels):
        raise Refusal(
            "A5", f"{kind} labels in {column!r} collide when "
            "written as text (for example 1 and '1'); rename "
            "them so every label stays distinguishable.")
    return sorted(labels, key=str)


def _counts(rows):
    out = {}
    for row in rows:
        out[row["verdict"]] = out.get(row["verdict"], 0) + 1
    return out


def battery_report(df: pd.DataFrame, *, by: str,
                   item_column: str = "item",
                   mode: str = "replicates",
                   bounds=DEFAULT_BOUNDS, **kwargs) -> dict:
    """Gate every item x subgroup cell; show the whole battery.

    Parameters
    ----------
    df : pandas.DataFrame
        Long table as for :func:`spreadgate.subgroup_report`,
        plus an item column. The subgroup label must be
        constant within each (unit, source).
    by : str
        Subgroup column name (for example ``"segment"``).
    item_column : str
        Item column name (default ``"item"``).
    mode : str
        ``"replicates"`` (default; requires
        ``replicate_scope=...``) or ``"one_draw"``. One-draw
        mode never gates: every cell is ``descriptive_only``.
    bounds : tuple of float
        Equivalence bounds, same for every cell.
    **kwargs
        Forwarded to the subgroup/report builders (seed,
        n_boot, replicate_scope, ...). Reference-summary mode
        is not supported: a summary SD has no battery.

    Returns
    -------
    dict
        Stage ``"battery"`` document: ``items`` (item -> full
        subgroup report for that item), flat ``cells`` summary
        rows (item, subgroup, verdict, ratio, per-cell 90%
        interval, unit counts, shares, descriptive mean
        difference, abstain/refusal reason), verdict
        ``counts`` overall plus ``counts_by_item`` and
        ``counts_by_subgroup``, and the multiplicity and scope
        notes. Serialize with :func:`spreadgate.to_json`,
        render with :func:`spreadgate.render_markdown`.

    Raises
    ------
    Refusal
        A5 if the item/subgroup column is missing, has missing
        or colliding labels, or mode is unknown.
    """
    if not isinstance(df, pd.DataFrame):
        raise Refusal("A5", "input must be a pandas DataFrame.")
    if mode not in ("replicates", "one_draw"):
        raise Refusal(
            "A5", f"unknown mode {mode!r}; expected "
            "'replicates' or 'one_draw'.")
    if df.empty:
        raise Refusal("A5", "empty table: no items, no cells; "
                            "nothing to report.")
    try:
        bounds = (float(bounds[0]), float(bounds[1]))
    except (TypeError, ValueError, IndexError):
        raise Refusal("A5", "bounds must be a (low, high) pair "
                            "of numbers.") from None
    import math as _math
    if not (_math.isfinite(bounds[0])
            and _math.isfinite(bounds[1])
            and 0 < bounds[0] < bounds[1]):
        raise Refusal("A5", f"bounds must satisfy 0 < low < "
                            f"high; got {bounds}.")
    if kwargs.pop("reference_sd", None) is not None:
        raise Refusal(
            "A5", "reference-summary mode has no battery: the "
            "real side is a published SD, not unit rows.")
    if kwargs.get("real_corrected") or \
            kwargs.get("sim_corrected"):
        raise Refusal(
            "A5", "caller-asserted correction flags are not "
            "accepted in a battery: one-draw cells stay "
            "descriptive_only, and replicates mode computes "
            "its own correction.")
    for col in ("unit_id", "source", "value"):
        if col not in df.columns:
            raise Refusal("A5", f"missing required column: "
                                f"{col!r}")
    items = _check_labels(df, item_column, "item")
    _check_labels(df, by, "subgroup")
    _unit_group(df, by)  # label constant within unit, whole table
    subgroups = sorted(df[by].unique(), key=str)

    item_reports = {}
    cells = []
    for item in items:
        frame = df[df[item_column] == item]
        # A subgroup absent for this item still gets a cell:
        # subgroup_report only sees present labels, so missing
        # combinations are filled in below as refused.
        try:
            rep = subgroup_report(frame, by=by, mode=mode,
                                  bounds=bounds, **kwargs)
        except Refusal as refusal:
            if refusal.code == "A8":
                raise
            rep = {"tool": "spreadgate", "stage": "subgroups",
                   "by": by, "mode": mode,
                   "bounds": [bounds[0], bounds[1]],
                   "pooled": {"verdict_block": {
                       "verdict": "refused", "ratio": None,
                       "ci90_ratio": None,
                       "refusal": {"code": refusal.code,
                                   "reason": refusal.reason}}},
                   "subgroups": {}, "summary": [],
                   "counts": {}, "n_subgroups": 0,
                   "relationship": "item refused as a whole; "
                                   "every cell shown refused.",
                   "what_this_does_not_check": None,
                   "_item_refusal_reason": refusal.reason}
        item_reports[str(item)] = rep
        by_name = {row["subgroup"]: row
                   for row in rep["summary"]}
        for name in subgroups:
            row = by_name.get(str(name))
            if row is None:
                cells.append({
                    "item": str(item),
                    "subgroup": str(name),
                    "verdict": "refused",
                    "ratio": None,
                    "ci90_ratio": None,
                    "n_units": {"real": 0, "sim": 0},
                    "share": {"real": None, "sim": None},
                    "mean_unit_value": {"real": None,
                                        "sim": None},
                    "mean_difference_sim_minus_real": None,
                    "reason": rep.get(
                        "_item_refusal_reason",
                        "no rows for this item x subgroup "
                        "combination; shown, not omitted."),
                })
            else:
                cells.append({"item": str(item), **row})

    counts = _counts(cells)
    counts_by_item = {
        str(item): _counts([c for c in cells
                            if c["item"] == str(item)])
        for item in items}
    counts_by_subgroup = {
        str(name): _counts([c for c in cells
                            if c["subgroup"] == str(name)])
        for name in subgroups}
    refining = [f"{c['item']} x {c['subgroup']}"
                for c in cells if c["verdict"] == "refine"]
    if refining:
        relationship = (
            f"{len(refining)} of {len(cells)} cells refine "
            f"({', '.join(refining)}); intervals are per-cell, "
            "not simultaneous, and there is no family verdict.")
    else:
        relationship = (
            f"no cell refines; {counts.get('accept', 0)} of "
            f"{len(cells)} cells accept and the rest are "
            "undecided, descriptive or unassessed, not passing "
            "as a battery.")
    pooled_rows = [{"verdict": rep["pooled"]["verdict_block"]
                    ["verdict"]}
                   for rep in item_reports.values()]
    first = next((rep for rep in item_reports.values()
                  if rep.get("what_this_does_not_check")),
                 next(iter(item_reports.values()), {}))
    return {
        "tool": "spreadgate",
        "stage": "battery",
        "by": by,
        "item_column": item_column,
        "mode": mode,
        "bounds": [float(bounds[0]), float(bounds[1])],
        "items": item_reports,
        "cells": cells,
        "counts": counts,
        "counts_by_item": counts_by_item,
        "counts_by_subgroup": counts_by_subgroup,
        "counts_pooled_by_item": _counts(pooled_rows),
        "n_items": len(items),
        "n_subgroups": len(subgroups),
        "n_cells": len(cells),
        "relationship": relationship,
        "multiplicity_note": BATTERY_MULTIPLICITY_NOTE,
        "scope_note": BATTERY_SCOPE_NOTE,
        "what_this_does_not_check": first.get(
            "what_this_does_not_check"),
    }


def _fmt(x):
    return "-" if x is None else str(x)


def render_battery_markdown(report: dict) -> str:
    """Render a battery document; every cell, counts, notes."""
    lines = [
        "# spreadgate report (battery)",
        "",
        f"items: {report['n_items']} x subgroups: "
        f"{report['n_subgroups']} = {report['n_cells']} cells, "
        "all shown",
        f"bounds: [{_fmt(report['bounds'][0])}, "
        f"{_fmt(report['bounds'][1])}]",
        report["relationship"],
        "",
        "| item | subgroup | verdict | ratio [90% CI] | "
        "units real/sim |",
        "|---|---|---|---|---|",
    ]
    for cell in report["cells"]:
        ratio = ("-" if cell["ratio"] is None else
                 f"{_fmt(cell['ratio'])} "
                 f"[{_fmt(cell['ci90_ratio'][0])}, "
                 f"{_fmt(cell['ci90_ratio'][1])}]")
        lines.append(
            f"| {cell['item']} | {cell['subgroup']} | "
            f"{cell['verdict']} | {ratio} | "
            f"{cell['n_units']['real']}/"
            f"{cell['n_units']['sim']} |")
        if cell.get("reason"):
            lines.append(
                f"  - {cell['item']} x {cell['subgroup']}: "
                f"{cell['reason']}")
    lines += [
        "",
        "verdict counts: " + ", ".join(
            f"{k}={v}" for k, v in
            sorted(report["counts"].items())),
        "counts by item: " + "; ".join(
            f"{item}: " + ", ".join(
                f"{k}={v}" for k, v in sorted(c.items()))
            for item, c in report["counts_by_item"].items()),
        "counts by subgroup: " + "; ".join(
            f"{name}: " + ", ".join(
                f"{k}={v}" for k, v in sorted(c.items()))
            for name, c in
            report["counts_by_subgroup"].items()),
        "pooled per-item verdict counts (not in cell counts): "
        + ", ".join(f"{k}={v}" for k, v in sorted(
            report.get("counts_pooled_by_item",
                       {}).items())),
        report["multiplicity_note"],
        report["scope_note"],
        report["what_this_does_not_check"] or "",
    ]
    return "\n".join(lines) + "\n"
