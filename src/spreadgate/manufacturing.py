"""Manufacturing / process-twin layer around the spread verdict.

The core gate answers one question: does the simulated population
reproduce how much real units differ?  A plant engineer also needs
the declared population (parts, batches, shifts...), what a
replicate means (Monte Carlo seed, measurement repeat, process
cycle, scenario draw -- three different noises that must not be
conflated), whether real and simulated case mix match, and the
complete picture beside spread: mean, quantiles, out-of-spec
fraction and process capability against specification limits.

Honesty rules:

- The panel is complements, never a super-verdict.  The spread
  verdict stays first and separate; no combined pass/fail is
  computed from panel numbers.
- Means are labelled: a mean difference is shown with its
  interval, and mean equivalence (TOST) is only claimed when the
  user sets a mean band in advance.
- Capability indices carry their caveats (stable process,
  roughly normal, adequate n) and within-subgroup sigma
  (Cp/Cpk) is never faked from overall sigma (Pp/Ppk): without a
  declared within sigma, Cp/Cpk are reported unavailable.
- Prep diagnostics count problems; they never silently drop,
  convert or impute.  Sentinel handling is an explicit helper
  whose counts are echoed.
"""
from __future__ import annotations

import math

import numpy as np
import pandas as pd
from scipy import stats

UNIT_KINDS = ("part", "batch", "wafer", "shift", "day", "scenario",
              "machine", "respondent")

REPLICATE_MEANINGS = ("mc_seed", "measurement_repeat",
                      "process_cycle", "scenario_draw", "none")

# What each replicate meaning implies about the noise it carries.
# Monte Carlo and measurement noise are nuisance for the true
# between-unit spread; process-cycle variation is usually the
# signal a twin must reproduce, so correcting it away would
# delete the quantity being judged.
_NOISE_ROLE = {
    "mc_seed": "nuisance: Monte Carlo / numerical error; "
               "seed correction applies",
    "measurement_repeat": "nuisance for true quality, signal "
                          "for inspection outcomes; correction "
                          "recovers part-to-part spread if the "
                          "design identifies it",
    "process_cycle": "usually signal: cycle-to-cycle variation "
                     "is part of what the twin must reproduce; "
                     "do not correct it away without stating "
                     "the estimand",
    "scenario_draw": "conditional stochastic noise around a "
                     "declared scenario population",
    "none": "no replicates; one draw per unit, descriptive "
            "spread only",
}

# Small explicit unit table: factor to the canonical unit of each
# dimension.  Arbitrary units belong to an optional pint layer;
# an undeclared or mismatched unit is an error, not a guess,
# because a factor-1000 error looks exactly like spread failure.
_UNIT_FACTORS = {
    "mm": ("length", 1e-3), "cm": ("length", 1e-2),
    "m": ("length", 1.0), "um": ("length", 1e-6),
    "inch": ("length", 0.0254),
    "g": ("mass", 1e-3), "kg": ("mass", 1.0),
    "s": ("time", 1.0), "ms": ("time", 1e-3),
    "min": ("time", 60.0), "h": ("time", 3600.0),
    "pa": ("pressure", 1.0), "kpa": ("pressure", 1e3),
    "bar": ("pressure", 1e5),
    "fraction": ("ratio", 1.0), "percent": ("ratio", 1e-2),
    "ppm": ("ratio", 1e-6),
}


def _field_error(field: str, message: str) -> ValueError:
    return ValueError(f"{field}: {message}")


def _clean(values) -> np.ndarray:
    y = np.asarray(values, dtype=float)
    return y[np.isfinite(y)]


def validate_manufacturing_contract(
        df: pd.DataFrame, *, unit_kind: str,
        replicate_meaning: str = "none",
        group_columns=(), value_column: str = "value",
        source_column: str = "source",
        unit: str | None = None,
        canonical_unit: str | None = None,
        unit_column: str | None = None,
        sentinels=(), quality_column: str | None = None,
        bad_quality_values=(), alignment: str | None = None,
        compression: str | None = None) -> dict:
    """Declare and check the manufacturing data contract.

    Returns a JSON-ready diagnostics document echoing every
    declaration, with per-source counts of missing, sentinel and
    bad-quality values, duplicate rows, and the real-vs-sim
    case-mix comparison for each group column.  Nothing is
    dropped or converted here; problems are counted so the user
    decides.  Declaration errors raise ``ValueError`` naming the
    field at fault.
    """
    if not isinstance(df, pd.DataFrame):
        raise _field_error("df", "input must be a pandas DataFrame")
    if unit_kind not in UNIT_KINDS:
        raise _field_error(
            "unit_kind", f"expected one of {UNIT_KINDS}, "
            f"got {unit_kind!r}; declare what one unit is "
            "(part, batch, wafer, shift, day, scenario, "
            "machine or respondent)")
    if replicate_meaning not in REPLICATE_MEANINGS:
        raise _field_error(
            "replicate_meaning",
            f"expected one of {REPLICATE_MEANINGS}, got "
            f"{replicate_meaning!r}; Monte Carlo seed, "
            "measurement repeat and process cycle are different "
            "noises and must be declared separately")
    for col, field in ((value_column, "value_column"),
                       (source_column, "source_column")):
        if col not in df.columns:
            raise _field_error(
                field, f"column {col!r} not in the table; "
                f"columns present: {list(df.columns)}")
    for col in group_columns:
        if col not in df.columns:
            raise _field_error(
                "group_columns", f"column {col!r} not in the "
                f"table; columns present: {list(df.columns)}")
    sources = sorted(str(s) for s in df[source_column].unique())
    if set(sources) != {"real", "sim"}:
        raise _field_error(
            "source_column", "both 'real' and 'sim' rows are "
            f"required; found {sources}")

    conversion = None
    if unit is not None or canonical_unit is not None:
        if unit is None or canonical_unit is None:
            raise _field_error(
                "unit", "declare both unit and canonical_unit, "
                "or neither")
        for name, field in ((unit, "unit"),
                            (canonical_unit, "canonical_unit")):
            if name not in _UNIT_FACTORS:
                raise _field_error(
                    field, f"unknown unit {name!r}; known: "
                    f"{sorted(_UNIT_FACTORS)} (arbitrary units "
                    "need an explicit conversion upstream)")
        dim_u, fac_u = _UNIT_FACTORS[unit]
        dim_c, fac_c = _UNIT_FACTORS[canonical_unit]
        if dim_u != dim_c:
            raise _field_error(
                "unit", f"{unit!r} is {dim_u} but "
                f"{canonical_unit!r} is {dim_c}; refusing to "
                "convert across dimensions")
        conversion = {"from": unit, "to": canonical_unit,
                      "factor": fac_u / fac_c,
                      "applied": False,
                      "note": "declared only; conversion is "
                              "applied explicitly by the user "
                              "so it is recorded once"}
    if unit_column is not None:
        if unit_column not in df.columns:
            raise _field_error(
                "unit_column", f"column {unit_column!r} not "
                "in the table")
        seen = sorted(str(u) for u in df[unit_column].unique())
        if len(seen) > 1:
            raise _field_error(
                "unit_column", f"column mixes units {seen}; "
                "convert to one declared unit upstream -- a "
                "unit mismatch is an error, not a spread "
                "verdict")
        if unit is not None and seen != [unit]:
            raise _field_error(
                "unit_column", f"declared unit {unit!r} but "
                f"column contains {seen}; a unit mismatch is "
                "an error, not a spread verdict")
    if quality_column is not None and \
            quality_column not in df.columns:
        raise _field_error(
            "quality_column", f"column {quality_column!r} not "
            "in the table")

    values = pd.to_numeric(df[value_column], errors="coerce")
    try:
        sentinel_set = [float(s) for s in sentinels]
    except (TypeError, ValueError):
        raise _field_error(
            "sentinels", f"sentinel values must be numeric; "
            f"got {list(sentinels)!r}") from None
    counts = {}
    for source in ("real", "sim"):
        mask = df[source_column] == source
        v = values[mask]
        entry = {
            "rows": int(mask.sum()),
            "missing_value": int(v.isna().sum()),
            "sentinel_value": int(
                v.isin(sentinel_set).sum()) if sentinel_set
            else 0,
            "non_finite": int((~np.isfinite(
                v.dropna().to_numpy(dtype=float))).sum()),
        }
        if quality_column is not None:
            q = df.loc[mask, quality_column]
            entry["bad_quality"] = int(
                q.isin(list(bad_quality_values)).sum())
            entry["quality_values"] = {
                str(k): int(n) for k, n in
                q.value_counts(dropna=False).items()}
        counts[source] = entry

    case_mix = {}
    for col in group_columns:
        shares = {}
        for source in ("real", "sim"):
            sub = df[df[source_column] == source][col]
            total = len(sub)
            shares[source] = {
                str(k): (float(n) / total if total else 0.0)
                for k, n in sub.value_counts(
                    dropna=False).items()}
        keys = sorted(set(shares["real"]) | set(shares["sim"]))
        diffs = {k: shares["sim"].get(k, 0.0)
                 - shares["real"].get(k, 0.0) for k in keys}
        case_mix[col] = {
            "shares_real": shares["real"],
            "shares_sim": shares["sim"],
            "share_diff_sim_minus_real": diffs,
            "max_abs_share_diff": max(
                (abs(d) for d in diffs.values()), default=0.0),
            "shares_basis": "rows (unbalanced replicates "
                            "weight shares; declare unit "
                            "kind and check unit counts)",
            "note": "case-mix mismatch confounds twin error "
                    "with population mix; compare like with "
                    "like or state the difference",
        }

    return {
        "contract": {
            "unit_kind": unit_kind,
            "replicate_meaning": replicate_meaning,
            "replicate_noise_role":
                _NOISE_ROLE[replicate_meaning],
            "group_columns": list(group_columns),
            "value_column": value_column,
            "source_column": source_column,
            "unit_conversion": conversion,
            "sentinels_declared": sentinel_set,
            "quality_column": quality_column,
            "bad_quality_values":
                [str(v) for v in bad_quality_values],
            "alignment": alignment,
            "compression_provenance": compression,
            "alignment_note": "alignment/resampling changes "
                              "spread; declared method only, "
                              "never silent forward-fill",
            "compression_note": "historian deadband/compression "
                                "truncates the variability "
                                "being judged; record raw vs "
                                "compressed provenance",
        },
        "counts": counts,
        "duplicate_rows": int(df.duplicated().sum()),
        "case_mix": case_mix,
        "dropped_rows": 0,
        "note": "diagnostics only: nothing dropped, converted "
                "or imputed; counts above are for the user to "
                "act on explicitly",
    }


def apply_sentinels(df: pd.DataFrame, *, sentinels,
                    value_column: str = "value"):
    """Replace declared sentinel values with NaN, explicitly.

    Returns ``(frame, counts)`` where counts records how many
    values were replaced per sentinel, so the removal is in the
    record rather than silent.  Dropping tails changes spread;
    that is why this is opt-in and counted.
    """
    if value_column not in df.columns:
        raise _field_error(
            "value_column", f"column {value_column!r} not in "
            f"the table; columns present: {list(df.columns)}")
    try:
        sentinel_list = [float(s) for s in sentinels]
    except (TypeError, ValueError):
        raise _field_error(
            "sentinels", "sentinel values must be numeric; "
            f"got {list(sentinels)!r}") from None
    out = df.copy()
    raw = out[value_column]
    values = pd.to_numeric(raw, errors="coerce")
    non_numeric = int((values.isna() & raw.notna()).sum())
    counts = {}
    for sentinel in sentinel_list:
        hit = values == sentinel
        counts[str(sentinel)] = int(hit.sum())
        values = values.mask(hit)
    out[value_column] = values
    return out, {"sentinels_replaced": counts,
                 "total_replaced": int(sum(counts.values())),
                 "non_numeric_coerced_to_missing": non_numeric}


def _wilson_ci(k: int, n: int, z: float = 1.959964):
    if n == 0:
        return [None, None]
    p = k / n
    denom = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / denom
    half = z * math.sqrt(p * (1 - p) / n
                         + z * z / (4 * n * n)) / denom
    return [max(0.0, centre - half), min(1.0, centre + half)]


def _capability(mean: float, sd: float, lsl, usl) -> dict:
    """Cp/Cpk-style indices for one sigma estimate (NIST form).

    Cp = (USL-LSL)/(6 sd); Cpk = min(USL-mean, mean-LSL)/(3 sd).
    One-sided specs give only the relevant side.
    """
    if sd is None or not np.isfinite(sd) or sd <= 0:
        return {"available": False,
                "reason": "sigma unavailable or zero"}
    out = {"available": True, "sigma": float(sd)}
    if lsl is not None and usl is not None:
        out["cp"] = float((usl - lsl) / (6 * sd))
    if usl is not None:
        out["cpu"] = float((usl - mean) / (3 * sd))
    if lsl is not None:
        out["cpl"] = float((mean - lsl) / (3 * sd))
    sides = [out[k] for k in ("cpu", "cpl") if k in out]
    if sides:
        out["cpk"] = float(min(sides))
    return out


def _mean_tost(y_real, y_sim, band):
    """Optional statsmodels TOST on the mean difference."""
    try:
        from statsmodels.stats.weightstats import ttost_ind
    except ImportError:
        return {"available": False,
                "band": [float(band[0]), float(band[1])],
                "reason": "statsmodels not installed; install "
                          "the optional stats extra for mean "
                          "equivalence (TOST). The mean "
                          "difference and its interval above "
                          "are still reported."}
    pvalue, _t1, _t2 = ttost_ind(y_sim, y_real, band[0], band[1],
                                 usevar="unequal")
    return {"available": True, "band": [float(band[0]),
                                         float(band[1])],
            "pvalue": float(pvalue),
            "equivalent_at_0.05": bool(pvalue < 0.05),
            "note": "mean equivalence only; says nothing "
                    "about spread"}


def complete_picture_panel(y_real, y_sim, *,
                           spec_limits=None, mean_band=None,
                           within_sd_real=None,
                           within_sd_sim=None,
                           quantiles=(0.05, 0.25, 0.5, 0.75,
                                      0.95)) -> dict:
    """Mean, quantiles, out-of-spec and capability complements.

    ``spec_limits`` is ``(lsl, usl)`` with either side ``None``
    for one-sided specs.  ``mean_band`` is a predeclared
    equivalence band for the mean difference (sim - real); it is
    never defaulted silently.  ``within_sd_*`` are declared
    within-subgroup sigma estimates enabling Cp/Cpk; without
    them only Pp/Ppk (overall sigma) are reported.

    This panel never produces a combined verdict.
    """
    try:
        raw_real = np.asarray(y_real, dtype=float)
        raw_sim = np.asarray(y_sim, dtype=float)
    except (TypeError, ValueError):
        raise _field_error(
            "y_real/y_sim", "values must be numeric") from None
    real, sim = _clean(raw_real), _clean(raw_sim)
    dropped = {"real": int(len(raw_real) - len(real)),
               "sim": int(len(raw_sim) - len(sim))}
    if len(real) < 2 or len(sim) < 2:
        raise _field_error(
            "y_real/y_sim", "need at least 2 finite values "
            f"per side; got real={len(real)}, sim={len(sim)}")
    lsl = usl = None
    if spec_limits is not None:
        try:
            spec_limits = tuple(
                None if v is None else float(v)
                for v in spec_limits)
        except (TypeError, ValueError):
            raise _field_error(
                "spec_limits", "limits must be numbers or "
                "None") from None
        if len(spec_limits) != 2:
            raise _field_error(
                "spec_limits", "expected (lsl, usl), either "
                "side may be None")
        lsl, usl = spec_limits
        if lsl is None and usl is None:
            raise _field_error(
                "spec_limits", "both limits are None; declare "
                "at least one specification limit")
        if lsl is not None and usl is not None and lsl >= usl:
            raise _field_error(
                "spec_limits", f"lsl {lsl} must be below "
                f"usl {usl}")
    if mean_band is not None:
        try:
            mean_band = tuple(float(v) for v in mean_band)
        except (TypeError, ValueError):
            raise _field_error(
                "mean_band", "band limits must be numbers"
                ) from None
        if len(mean_band) != 2 or mean_band[0] >= mean_band[1]:
            raise _field_error(
                "mean_band", "expected (low, high) with "
                "low < high, set in advance")

    for name, sd in (("within_sd_real", within_sd_real),
                     ("within_sd_sim", within_sd_sim)):
        if sd is not None and (not isinstance(sd, (int, float))
                               or not np.isfinite(sd)
                               or sd <= 0):
            raise _field_error(
                name, "within sigma must be a positive "
                f"number; got {sd!r}")
    if any(not (0 < q < 1) for q in quantiles):
        raise _field_error(
            "quantiles", "levels must lie strictly between "
            f"0 and 1; got {list(quantiles)!r}")
    mean_r, mean_s = float(real.mean()), float(sim.mean())
    sd_r = float(real.std(ddof=1))
    sd_s = float(sim.std(ddof=1))
    diff = mean_s - mean_r
    se = math.sqrt(sd_r ** 2 / len(real) + sd_s ** 2 / len(sim))
    # Welch degrees of freedom for the mean-difference interval.
    num = (sd_r ** 2 / len(real) + sd_s ** 2 / len(sim)) ** 2
    den = ((sd_r ** 2 / len(real)) ** 2 / (len(real) - 1)
           + (sd_s ** 2 / len(sim)) ** 2 / (len(sim) - 1))
    dof = num / den if den > 0 else float(len(real) + len(sim))
    crit = float(stats.t.ppf(0.975, dof))
    panel = {
        "role": "complements beside the spread verdict; "
                "never a combined super-verdict",
        "n": {"real": int(len(real)), "sim": int(len(sim))},
        "dropped_non_finite": dropped,
        "mean": {
            "real": mean_r, "sim": mean_s,
            "difference_sim_minus_real": diff,
            "difference_ci95": [diff - crit * se,
                                diff + crit * se],
            "ratio_sim_over_real":
                (mean_s / mean_r) if mean_r != 0 else None,
            "ratio_ci95_log_delta": (
                [float(np.exp(np.log(mean_s / mean_r)
                              - 1.959964 * math.sqrt(
                                  sd_r ** 2 / (len(real)
                                               * mean_r ** 2)
                                  + sd_s ** 2 / (len(sim)
                                                 * mean_s ** 2)))),
                 float(np.exp(np.log(mean_s / mean_r)
                              + 1.959964 * math.sqrt(
                                  sd_r ** 2 / (len(real)
                                               * mean_r ** 2)
                                  + sd_s ** 2 / (len(sim)
                                                 * mean_s ** 2))))]
                if mean_r > 0 and mean_s > 0 else None),
            "label": "means are complements; the gate judges "
                     "spread, not level",
            "tost": (_mean_tost(real, sim, mean_band)
                     if mean_band is not None else
                     {"available": False,
                      "reason": "no mean_band declared; mean "
                                "equivalence needs a band "
                                "set in advance"}),
        },
        "sd_overall": {"real": sd_r, "sim": sd_s,
                       "ratio_sim_over_real":
                           (sd_s / sd_r) if sd_r > 0 else None},
        "quantiles": {
            "levels": [float(q) for q in quantiles],
            "real": [float(x) for x in
                     np.quantile(real, quantiles)],
            "sim": [float(x) for x in
                    np.quantile(sim, quantiles)],
            "method": "numpy linear interpolation",
        },
    }
    if spec_limits is not None:
        def out_of_spec(y):
            below = int((y < lsl).sum()) if lsl is not None else 0
            above = int((y > usl).sum()) if usl is not None else 0
            k = below + above
            return {"below_lsl": below, "above_usl": above,
                    "out_of_spec": k, "n": int(len(y)),
                    "fraction": k / len(y),
                    "fraction_ci95_wilson":
                        _wilson_ci(k, len(y))}
        oos_r, oos_s = out_of_spec(real), out_of_spec(sim)
        panel["spec"] = {
            "lsl": lsl, "usl": usl,
            "out_of_spec_real": oos_r,
            "out_of_spec_sim": oos_s,
            "fraction_diff_sim_minus_real":
                oos_s["fraction"] - oos_r["fraction"],
            "note": "out-of-spec fraction is not necessarily "
                    "scrap; disposition is a plant decision",
        }
        panel["capability"] = {
            "real": {
                "pp_ppk_overall": _capability(
                    mean_r, sd_r, lsl, usl),
                "cp_cpk_within": (
                    _capability(mean_r, within_sd_real,
                                lsl, usl)
                    if within_sd_real is not None else
                    {"available": False,
                     "reason": "no within-subgroup sigma "
                               "declared; Cp/Cpk are not "
                               "faked from overall sigma"}),
            },
            "sim": {
                "pp_ppk_overall": _capability(
                    mean_s, sd_s, lsl, usl),
                "cp_cpk_within": (
                    _capability(mean_s, within_sd_sim,
                                lsl, usl)
                    if within_sd_sim is not None else
                    {"available": False,
                     "reason": "no within-subgroup sigma "
                               "declared; Cp/Cpk are not "
                               "faked from overall sigma"}),
            },
            "ppk_diff_sim_minus_real": (
                _capability(mean_s, sd_s, lsl, usl).get("cpk")
                - _capability(mean_r, sd_r, lsl, usl).get("cpk")
                if _capability(mean_s, sd_s, lsl, usl).get("cpk")
                is not None else None),
            "caveats": "capability assumes a stable process, "
                       "roughly normal values and adequate n; "
                       "indices are reported per side, never "
                       "as the twin verdict",
            "formulas": "Cp=(USL-LSL)/(6 sigma); "
                        "Cpk=min(USL-mean, mean-LSL)/"
                        "(3 sigma); Pp/Ppk use overall sigma "
                        "(NIST/SEMATECH e-Handbook 6.1.6)",
        }
    return panel


def render_panel_markdown(panel: dict) -> str:
    """Plain rendering; verdict-first ordering is the caller's."""
    m = panel["mean"]
    lines = [
        "complete-picture panel (complements, not a verdict):",
        f"- mean real {m['real']:.6g}, sim {m['sim']:.6g}, "
        f"difference {m['difference_sim_minus_real']:.6g} "
        f"95% CI [{m['difference_ci95'][0]:.6g}, "
        f"{m['difference_ci95'][1]:.6g}]",
        f"- overall SD real {panel['sd_overall']['real']:.6g}, "
        f"sim {panel['sd_overall']['sim']:.6g}",
    ]
    spec = panel.get("spec")
    if spec:
        lines.append(
            f"- out of spec: real "
            f"{spec['out_of_spec_real']['fraction']:.4%} vs sim "
            f"{spec['out_of_spec_sim']['fraction']:.4%} "
            f"(limits LSL={spec['lsl']}, USL={spec['usl']})")
        for side in ("real", "sim"):
            pp = panel["capability"][side]["pp_ppk_overall"]
            if pp.get("available"):
                parts = []
                if "cp" in pp:
                    parts.append(f"Pp {pp['cp']:.4g}")
                if "cpk" in pp:
                    parts.append(f"Ppk {pp['cpk']:.4g}")
                lines.append(
                    f"- capability {side}: "
                    + ", ".join(parts) + " (overall sigma)")
    return "\n".join(lines) + "\n"
