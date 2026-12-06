"""Sufficient-statistics core.

The long input table is aggregated ONCE to one row per (unit, source):
the unit-level value (mean of the unit's rows), the row count, the
within-unit variance across rows, and the item count when an item column
is present. Every resampling procedure in this package operates on that
aggregated frame, never on the raw long table.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from .contract import Refusal

REQUIRED = ("unit_id", "source", "value")
SOURCES = ("real", "sim")


def aggregate(df: pd.DataFrame) -> pd.DataFrame:
    """Aggregate a long table to unit-level sufficient statistics.

    Columns of the result: unit_id, source, unit_value, n_rows,
    within_var, n_items.
    """
    if not isinstance(df, pd.DataFrame):
        raise Refusal("A5", "input must be a pandas DataFrame.")
    missing = [c for c in REQUIRED if c not in df.columns]
    if missing:
        raise Refusal("A5", f"missing required columns: {missing}")
    work = df.copy()
    work["value"] = pd.to_numeric(work["value"], errors="coerce")
    if work["value"].isna().any():
        raise Refusal("A5", "value column contains missing or non-numeric "
                            "entries.")
    bad = set(work["source"].unique()) - set(SOURCES)
    if bad:
        raise Refusal("A5", f"source values must be 'real'/'sim'; got {bad}")
    if work["unit_id"].isna().any():
        raise Refusal("A5", "unit_id contains missing entries.")
    has_item = "item" in work.columns
    grouped = work.groupby(["unit_id", "source"], sort=True)["value"]
    out = pd.DataFrame({
        "unit_value": grouped.mean(),
        "n_rows": grouped.size(),
        "within_var": grouped.var(ddof=1),
    }).reset_index()
    if has_item:
        n_items = (work.groupby(["unit_id", "source"])["item"]
                   .nunique().rename("n_items").reset_index())
        out = out.merge(n_items, on=["unit_id", "source"], how="left")
    else:
        out["n_items"] = np.nan
    return out


def paired_frame(agg: pd.DataFrame) -> pd.DataFrame:
    """Build the paired unit frame (one row per unit, real + sim values).

    Pairing failures are refusal A6: zero overlap, duplicated unit rows,
    or partial overlap (a unit present on only one side).
    """
    real = agg[agg["source"] == "real"][["unit_id", "unit_value"]]
    sim = agg[agg["source"] == "sim"][["unit_id", "unit_value"]]
    if real["unit_id"].duplicated().any() or sim["unit_id"].duplicated().any():
        raise Refusal("A6", "duplicated units on one side after aggregation; "
                            "pairing is ambiguous.")
    real_ids, sim_ids = set(real["unit_id"]), set(sim["unit_id"])
    if not (real_ids & sim_ids):
        raise Refusal("A6", "zero overlap between real and sim unit_ids; "
                            "paired recalibration is impossible.")
    if real_ids != sim_ids:
        only_r = len(real_ids - sim_ids)
        only_s = len(sim_ids - real_ids)
        raise Refusal("A6", f"partial pairing: {only_r} units only in real, "
                            f"{only_s} units only in sim; paired "
                            "recalibration requires the same units on both "
                            "sides.")
    merged = real.merge(sim, on="unit_id", suffixes=("_real", "_sim"))
    merged = merged.rename(columns={"unit_value_real": "y_real",
                                    "unit_value_sim": "y_sim"})
    return merged.sort_values("unit_id").reset_index(drop=True)


def side_values(agg: pd.DataFrame, source: str) -> np.ndarray:
    return agg.loc[agg["source"] == source, "unit_value"].to_numpy(float)


def per_item_spread(df: pd.DataFrame) -> dict:
    """Per-item spread ratios (sim/real SD per item, across units).

    The gate operates on the unit-level score (each unit's mean across
    its rows/items); this section reports the spread at the item level
    alongside it, because the two levels can disagree — averaging items
    into a unit score cancels item-level noise. For each item, a unit's
    item value is the mean of its rows for that item and source, and the
    item's spread is the SD of those values across units.
    """
    if "item" not in df.columns:
        raise Refusal("A5", "per-item spread requires an item column.")
    work = df.copy()
    work["value"] = pd.to_numeric(work["value"], errors="coerce")
    if work["value"].isna().any():
        raise Refusal("A5", "value column contains missing or non-numeric "
                            "entries.")
    unit_item = (work.groupby(["item", "source", "unit_id"])["value"]
                 .mean().reset_index())
    rows = []
    for item, grp in unit_item.groupby("item", sort=True):
        sds = {}
        for source in SOURCES:
            vals = grp.loc[grp["source"] == source, "value"].to_numpy(float)
            sds[source] = float(np.std(vals, ddof=1)) if len(vals) >= 2 \
                else np.nan
        if np.isfinite(sds["real"]) and np.isfinite(sds["sim"]) \
                and sds["real"] > 0:
            rows.append({"item": str(item), "sd_real": sds["real"],
                         "sd_sim": sds["sim"],
                         "ratio": sds["sim"] / sds["real"]})
    if not rows:
        raise Refusal("A5", "no item has a computable per-item spread "
                            "ratio.")
    ratios = np.array([r["ratio"] for r in rows])
    return {
        "level": "per-item (reported alongside the unit-level gate)",
        "n_items": int(len(rows)),
        "median_ratio": float(np.median(ratios)),
        "q25_ratio": float(np.percentile(ratios, 25)),
        "q75_ratio": float(np.percentile(ratios, 75)),
        "items": rows,
    }
