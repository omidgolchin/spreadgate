"""Tail/quantile/yield panel: descriptive empirical tails.

Spread equivalence can hold while tails differ, and yield is
contractual in manufacturing while tail behaviour matters to
researchers and synthetic-data teams. This panel shows
empirical quantiles, tail fractions beyond declared
thresholds, and out-of-spec yield per side, beside the spread
verdict.

Honesty rules:

- Descriptive only, never a second gate: no tail verdict, no
  equivalence claim on quantiles.
- Empirical only: no fitted distribution, no fitted-tail
  capability or PPM extrapolation. A fitted tail model can
  swing far-tail fractions by orders of magnitude; observed
  fractions with Wilson intervals are what is shown.
- Far tails abstain in words: a quantile level whose expected
  count beyond it is below ``min_tail_count`` (default 10) on
  a side is flagged ``thin`` for that side, and a tail
  fraction with fewer observed events than that is flagged
  the same way. The numbers are shown; reading them as
  settled is what is refused.
- Dropped non-finite values are counted per side, never
  silent.
"""
from __future__ import annotations

import math

import numpy as np

from .contract import Refusal
from .manufacturing import _clean, _wilson_ci

DEFAULT_QUANTILES = (0.01, 0.05, 0.25, 0.5, 0.75, 0.95, 0.99)
DEFAULT_MIN_TAIL_COUNT = 10

TAIL_NOTE = (
    "descriptive empirical tails beside the spread verdict, "
    "never a second gate: no tail verdict, no fitted "
    "distribution, no fitted-tail capability or PPM "
    "extrapolation. Thin tails are flagged, not hidden.")


def _field_error(field, message):
    return Refusal("A5", f"{field}: {message}")


def tail_panel(y_real, y_sim, *, quantiles=DEFAULT_QUANTILES,
               thresholds=(), spec_limits=None,
               min_tail_count: int = DEFAULT_MIN_TAIL_COUNT
               ) -> dict:
    """Empirical quantiles, tail fractions and yield per side.

    Parameters
    ----------
    y_real, y_sim : array-like
        Unit-level values per side (the same values the gate
        judges). Non-finite entries are dropped and counted.
    quantiles : sequence of float
        Levels strictly between 0 and 1. Default includes the
        1%/99% tails; thin levels are flagged per side.
    thresholds : sequence of float
        Declared cut points; the fraction at or below and at
        or above each is reported per side with a Wilson 95%
        interval and the observed event count.
    spec_limits : tuple or None
        ``(lsl, usl)``, either side ``None`` for one-sided.
        Reports out-of-spec count/fraction with Wilson
        interval and in-spec yield per side, plus the
        fraction difference (sim - real). Observed yield
        only; no capability index is fitted here (see
        :func:`spreadgate.complete_picture_panel`).
    min_tail_count : int
        Expected/observed count below which a tail reading is
        flagged ``thin``. Default 10.

    Returns
    -------
    dict
        Descriptive panel with per-side n, dropped counts,
        quantile rows (level, real, sim, difference, thin
        flags), threshold rows, optional spec/yield block,
        and the tail note. No verdict key exists in it.

    Raises
    ------
    Refusal
        A5 on non-numeric input, fewer than 2 finite values
        per side, bad quantile levels or bad spec limits.
    """
    if isinstance(quantiles, (int, float, str)) or \
            isinstance(thresholds, (int, float, str)) or \
            not isinstance(min_tail_count, int):
        raise _field_error(
            "quantiles/thresholds/min_tail_count",
            "quantiles and thresholds must be sequences and "
            "min_tail_count an integer")
    try:
        raw_real = np.asarray(y_real, dtype=float)
        raw_sim = np.asarray(y_sim, dtype=float)
    except (TypeError, ValueError):
        raise _field_error(
            "y_real/y_sim", "values must be numeric") from None
    if raw_real.ndim != 1 or raw_sim.ndim != 1:
        raise _field_error(
            "y_real/y_sim", "values must be one-dimensional "
            f"per side; got shapes {raw_real.shape} and "
            f"{raw_sim.shape}")
    real, sim = _clean(raw_real), _clean(raw_sim)
    dropped = {"real": int(len(raw_real) - len(real)),
               "sim": int(len(raw_sim) - len(sim))}
    if len(real) < 2 or len(sim) < 2:
        raise _field_error(
            "y_real/y_sim", "need at least 2 finite values "
            f"per side; got real={len(real)}, sim={len(sim)}")
    try:
        levels = [float(q) for q in quantiles]
    except (TypeError, ValueError):
        raise _field_error(
            "quantiles", "levels must be numbers; got "
            f"{list(quantiles)!r}") from None
    if not levels or any(not (0 < q < 1) for q in levels):
        raise _field_error(
            "quantiles", "levels must lie strictly between 0 "
            f"and 1; got {levels!r}")
    if min_tail_count < 1:
        raise _field_error("min_tail_count",
                           "must be at least 1")
    cuts = []
    for t in thresholds:
        try:
            cuts.append(float(t))
        except (TypeError, ValueError):
            raise _field_error(
                "thresholds",
                f"thresholds must be numbers; got {t!r}"
            ) from None
        if not math.isfinite(cuts[-1]):
            raise _field_error(
                "thresholds",
                f"thresholds must be finite; got {t!r}")

    quantile_rows = []
    for q in levels:
        row = {"level": q}
        for side, arr in (("real", real), ("sim", sim)):
            row[side] = float(np.quantile(arr, q))
            expected_beyond = min(q, 1 - q) * len(arr)
            row[f"thin_{side}"] = bool(
                expected_beyond < min_tail_count)
            row[f"expected_beyond_{side}"] = float(
                expected_beyond)
        row["difference_sim_minus_real"] = row["sim"] - row["real"]
        quantile_rows.append(row)

    threshold_rows = []
    for cut in cuts:
        row = {"threshold": cut}
        for side, arr in (("real", real), ("sim", sim)):
            below = int((arr <= cut).sum())
            above = int((arr >= cut).sum())
            row[side] = {
                "n": int(len(arr)),
                "at_or_below": below,
                "fraction_at_or_below": below / len(arr),
                "fraction_at_or_below_ci95_wilson":
                    _wilson_ci(below, len(arr)),
                "at_or_above": above,
                "fraction_at_or_above": above / len(arr),
                "fraction_at_or_above_ci95_wilson":
                    _wilson_ci(above, len(arr)),
                "thin_below": bool(below < min_tail_count),
                "thin_above": bool(above < min_tail_count),
            }
        threshold_rows.append(row)

    panel = {
        "tool": "spreadgate",
        "stage": "tail_panel",
        "role": "descriptive complements beside the spread "
                "verdict; never a second gate",
        "n": {"real": int(len(real)), "sim": int(len(sim))},
        "dropped_non_finite": dropped,
        "min_tail_count": int(min_tail_count),
        "quantiles": {
            "method": "empirical, numpy linear interpolation; "
                      "no fitted distribution",
            "rows": quantile_rows,
        },
        "thresholds": threshold_rows,
        "note": TAIL_NOTE,
    }

    if spec_limits is not None:
        try:
            spec = tuple(None if v is None else float(v)
                         for v in spec_limits)
        except (TypeError, ValueError):
            raise _field_error(
                "spec_limits", "limits must be numbers or "
                "None") from None
        if len(spec) != 2 or (spec[0] is None
                              and spec[1] is None):
            raise _field_error(
                "spec_limits", "expected (lsl, usl), either "
                "side may be None, not both")
        lsl, usl = spec
        if any(v is not None and not math.isfinite(v)
               for v in spec):
            raise _field_error(
                "spec_limits", "limits must be finite "
                "numbers or None")
        if lsl is not None and usl is not None and lsl >= usl:
            raise _field_error(
                "spec_limits",
                f"lsl {lsl} must be below usl {usl}")

        def yield_block(arr):
            below = int((arr < lsl).sum()) \
                if lsl is not None else 0
            above = int((arr > usl).sum()) \
                if usl is not None else 0
            out = below + above
            return {
                "below_lsl": below,
                "above_usl": above,
                "out_of_spec": out,
                "n": int(len(arr)),
                "out_of_spec_fraction": out / len(arr),
                "out_of_spec_fraction_ci95_wilson":
                    _wilson_ci(out, len(arr)),
                "in_spec_yield_fraction": 1 - out / len(arr),
                "thin": bool(out < min_tail_count),
            }

        real_y, sim_y = yield_block(real), yield_block(sim)
        panel["spec_yield"] = {
            "lsl": lsl, "usl": usl,
            "real": real_y,
            "sim": sim_y,
            "out_of_spec_fraction_diff_sim_minus_real":
                sim_y["out_of_spec_fraction"]
                - real_y["out_of_spec_fraction"],
            "note": "observed out-of-spec fraction and yield "
                    "only; no fitted-tail capability or PPM "
                    "extrapolation, and out-of-spec is not "
                    "necessarily scrap.",
        }
    return panel


def render_tail_panel_markdown(panel: dict) -> str:
    """Plain rendering; thin tails and the note stay attached."""
    lines = [
        "# spreadgate tail panel (descriptive, not a gate)",
        "",
        f"n real/sim: {panel['n']['real']}/{panel['n']['sim']}"
        f"; dropped non-finite: "
        f"{panel['dropped_non_finite']['real']}/"
        f"{panel['dropped_non_finite']['sim']}",
        "",
        "| quantile | real | sim | diff sim-real | thin |",
        "|---|---|---|---|---|",
    ]
    for row in panel["quantiles"]["rows"]:
        thin = ",".join(
            side for side in ("real", "sim")
            if row[f"thin_{side}"]) or "-"
        lines.append(
            f"| {row['level']} | {row['real']} | {row['sim']} "
            f"| {row['difference_sim_minus_real']} | {thin} |")
    for row in panel["thresholds"]:
        parts = []
        for side in ("real", "sim"):
            block = row[side]
            ci = block["fraction_at_or_below_ci95_wilson"]
            ci_above = block[
                "fraction_at_or_above_ci95_wilson"]
            parts.append(
                f"{side} below "
                f"{block['fraction_at_or_below']} "
                f"[{ci[0]}, {ci[1]}] "
                f"({block['at_or_below']}/{block['n']})"
                + (" thin" if block["thin_below"] else "")
                + f", above "
                f"{block['fraction_at_or_above']} "
                f"[{ci_above[0]}, {ci_above[1]}] "
                f"({block['at_or_above']}/{block['n']})"
                + (" thin" if block["thin_above"] else ""))
        lines.append(
            f"threshold {row['threshold']}: at-or-below "
            "fractions " + "; ".join(parts))
    if "spec_yield" in panel:
        spec = panel["spec_yield"]
        lines.append(
            f"spec ({spec['lsl']}, {spec['usl']}): "
            "out-of-spec fraction real "
            f"{spec['real']['out_of_spec_fraction']} "
            f"yield {spec['real']['in_spec_yield_fraction']}, "
            "sim "
            f"{spec['sim']['out_of_spec_fraction']} "
            f"yield {spec['sim']['in_spec_yield_fraction']}"
            + (" (real thin)" if spec["real"]["thin"] else "")
            + (" (sim thin)" if spec["sim"]["thin"] else "")
            + f"; out-of-spec 95% Wilson real "
            f"{spec['real']['out_of_spec_fraction_ci95_wilson']}"
            f", sim "
            f"{spec['sim']['out_of_spec_fraction_ci95_wilson']}"
            f"; {spec['note']}")
    lines += ["", panel["note"]]
    return "\n".join(lines) + "\n"
