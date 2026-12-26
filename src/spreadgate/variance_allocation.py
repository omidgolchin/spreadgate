"""Variance allocation: where does the variation live?

A quality or twin-building user who sees a refine verdict asks
where to intervene: machine, batch, shift, lot. This module
allocates observed variance across declared grouping factors,
descriptively, beside the spread verdict. It never produces a
verdict of its own.

Two layers, both labelled:

- Descriptive one-way decomposition per factor (always
  available, no dependency): between-group and within-group
  sums of squares, the method-of-moments between-group
  variance component (one-way random-effects ANOVA estimator,
  Searle/Casella/McCulloch), shown untruncated and truncated
  at zero, with its share of the factor's total. These are
  marginal allocations: with crossed or correlated factors
  (machine x shift) the shares do not add up across factors,
  and the output says so.
- Optional joint model: statsmodels ``MixedLM`` with crossed
  variance components (BSD-3, optional ``stats`` extra),
  graceful absence otherwise. Non-convergence and boundary
  (zero) components are surfaced as such, never silent zeros:
  a component estimated at the boundary is reported with
  ``at_boundary`` true and its raw value.

Guardrail: a factor with few levels (three shifts) estimates
its component weakly. Below ``min_levels`` (default 5) the
allocation for that factor abstains: level counts and group
means are shown, the component and share are withheld with
the reason named. This is a descriptive diagnostic, not a
clustered gate verdict; no clustered equivalence claim has
been validated.
"""
from __future__ import annotations

import warnings

import numpy as np
import pandas as pd

from .contract import Refusal

DEFAULT_MIN_LEVELS = 5

ALLOCATION_NOTE = (
    "descriptive variance allocation beside the spread "
    "verdict, never a verdict itself: marginal one-way shares "
    "do not add up across crossed or correlated factors, and "
    "no clustered equivalence claim is made.")


def _one_way(values: np.ndarray, labels: np.ndarray) -> dict:
    """One-way random-effects decomposition (method of moments).

    Between component: (MSB - MSW) / n0 with
    n0 = (N - sum(n_i^2)/N) / (k - 1), the standard unbalanced
    one-way estimator (Searle, Casella & McCulloch, Variance
    Components, ch. 3). Balanced check: groups with means
    -1/+1 and within variance 1 give MSB large, MSW = 1.
    """
    groups = {}
    for label, value in zip(labels, values):
        groups.setdefault(str(label), []).append(float(value))
    k = len(groups)
    n = int(len(values))
    grand = float(values.mean())
    ss_between = 0.0
    ss_within = 0.0
    sizes = []
    means = {}
    for name, vals in sorted(groups.items()):
        arr = np.asarray(vals)
        sizes.append(len(arr))
        means[name] = float(arr.mean())
        ss_between += len(arr) * (arr.mean() - grand) ** 2
        ss_within += float(((arr - arr.mean()) ** 2).sum())
    df_between = k - 1
    df_within = n - k
    ms_between = ss_between / df_between if df_between else None
    ms_within = ss_within / df_within if df_within > 0 else None
    component = None
    if ms_between is not None and ms_within is not None:
        n0 = (n - sum(s * s for s in sizes) / n) / df_between
        component = float((ms_between - ms_within) / n0)
    truncated = (max(component, 0.0)
                 if component is not None else None)
    share = None
    if truncated is not None and ms_within is not None:
        total = truncated + ms_within
        share = float(truncated / total) if total > 0 else None
    return {
        "n_levels": k,
        "n": n,
        "group_sizes": {name: len(groups[name])
                        for name in sorted(groups)},
        "group_means": means,
        "ss_between": float(ss_between),
        "ss_within": float(ss_within),
        "ms_between": (float(ms_between)
                       if ms_between is not None else None),
        "ms_within_residual_variance": (
            float(ms_within) if ms_within is not None else None),
        "between_variance_component_untruncated": component,
        "between_variance_component": truncated,
        "between_share_of_factor_total": share,
        "reason": (
            "no within-group degrees of freedom (one "
            "observation per level): the between component "
            "cannot be separated from residual variance."
            if component is None else
            "total variance is zero (constant values): the "
            "between share is undefined."
            if share is None else None),
        "estimator": "one-way random-effects method of "
                     "moments, (MSB-MSW)/n0; share uses the "
                     "component truncated at zero",
    }


def _mixedlm(frame: pd.DataFrame, factors, value_column):
    """Optional joint crossed variance components via MixedLM."""
    try:
        import statsmodels.api as sm
    except ImportError:
        return {"available": False,
                "reason": "statsmodels not installed; install "
                          "the optional stats extra "
                          "('spreadgate[stats]') for the joint "
                          "MixedLM variance components. The "
                          "descriptive one-way allocations "
                          "above are still reported."}
    work = frame.copy()
    if any(any(ch in name for ch in "'\\\n\r")
           for name in [value_column, *factors]):
        return {"available": False,
                "reason": "a column name contains a quote, "
                          "backslash or newline; "
                          "the joint MixedLM formula cannot "
                          "name it safely. Rename the column "
                          "or use the descriptive allocations."}
    vc = {f: f"0 + C(Q('{f}'))" for f in factors[1:]}
    try:
        # vc_formula is only accepted by from_formula, and
        # re_formula="1" is required for the grouping factor
        # to get its own random-intercept variance; without
        # it cov_re is empty and the first factor silently
        # has no component. Verified against statsmodels
        # 0.15.0 on a known crossed design.
        model = sm.MixedLM.from_formula(
            f"Q('{value_column}') ~ 1", work,
            groups=work[factors[0]],
            re_formula="1",
            vc_formula=vc if vc else None)
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            result = model.fit(reml=True)
        fit_warnings = [f"{w.category.__name__}: {w.message}"
                        for w in caught]
    except Exception as exc:  # surfaced, never silent
        return {"available": False,
                "reason": "MixedLM fit failed and is reported, "
                          f"not hidden: {type(exc).__name__}: "
                          f"{exc}"}
    # statsmodels sorts variance-component names internally,
    # so result.vcomp is in model.exog_vc.names order, NOT
    # caller order; map by name or 3+ factor components swap
    # whenever factors[1:] is not alphabetical.
    vc_names = list(getattr(
        getattr(model, "exog_vc", None), "names", [])
        or factors[1:])
    vcomp = getattr(result, "vcomp", None)
    vcomp_values = ([] if vcomp is None else
                    list(np.asarray(vcomp).ravel()))
    by_name = {name: float(value) for name, value in
               zip(vc_names, vcomp_values)}
    components = {}
    raw_group = float(np.asarray(result.cov_re).ravel()[0])
    components[factors[0]] = {"variance": raw_group}
    missing_components = []
    for factor in factors[1:]:
        if factor in by_name:
            components[factor] = {
                "variance": by_name[factor]}
        else:
            missing_components.append(factor)
    residual = float(result.scale)
    total = residual + sum(c["variance"]
                           for c in components.values())
    for comp in components.values():
        comp["share_of_total"] = (
            comp["variance"] / total if total > 0 else None)
        # Relative, not absolute: units (metres vs mm) must
        # not flip the boundary flag.
        comp["at_boundary"] = bool(
            total <= 0
            or comp["variance"] <= 1e-8 * total)
    converged = bool(getattr(result, "converged", False))
    return {
        "available": True,
        "converged": converged,
        "convergence_note": (
            "MixedLM reported convergence." if converged else
            "MixedLM did NOT report convergence; components "
            "are shown as fitted and must not be read as "
            "settled."),
        "components": components,
        "residual_variance": residual,
        "residual_share_of_total": (
            residual / total if total > 0 else None),
        "boundary_note": "a component at the boundary "
                         "(variance ~0) is an estimate at the "
                         "edge of the parameter space, not "
                         "proof the factor does not matter; "
                         "few levels make this common.",
        "fit_warnings": fit_warnings,
        "missing_components": missing_components,
        "missing_components_note": (
            "statsmodels returned no variance component for "
            f"{missing_components}; those factors are absent "
            "from components and shares, named here, not "
            "silently dropped."
            if missing_components else None),
        "estimator": "statsmodels MixedLM, REML, crossed "
                     "variance components, intercept only",
    }


def variance_allocation(df: pd.DataFrame, *, factors,
                        value_column: str = "value",
                        source_column: str | None = "source",
                        min_levels: int = DEFAULT_MIN_LEVELS,
                        joint_model: bool = True) -> dict:
    """Allocate variance across grouping factors, per side.

    Parameters
    ----------
    df : pandas.DataFrame
        Long table with a numeric ``value_column`` and the
        grouping columns named in ``factors`` (for example
        ``["machine", "batch", "shift"]``). If
        ``source_column`` is present (default ``"source"``),
        allocation is reported separately per side
        (real/sim); pass ``source_column=None`` for a single
        population.
    factors : sequence of str
        Grouping columns to allocate across. At least one.
    min_levels : int
        Few-levels guardrail: a factor with fewer distinct
        levels than this abstains (counts and group means
        shown, component/share withheld, reason named).
        Default 5; three shifts abstain by default.
    joint_model : bool
        Also fit the optional statsmodels MixedLM crossed
        variance components when statsmodels is installed
        (graceful absence otherwise). Factors below
        ``min_levels`` are excluded from the joint model and
        the exclusion is named.

    Returns
    -------
    dict
        Per side: per-factor descriptive allocation (or
        abstention), the optional joint model, and the
        allocation note. Descriptive only, never a verdict.

    Raises
    ------
    Refusal
        A5 on missing columns, missing labels, non-numeric or
        missing values, or an empty factor list. Nothing is
        dropped silently.
    """
    if not isinstance(df, pd.DataFrame):
        raise Refusal("A5", "input must be a pandas DataFrame.")
    factors = list(factors)
    if len(set(factors)) != len(factors):
        raise Refusal("A5", f"duplicate factor names: "
                            f"{factors}")
    if df.empty:
        raise Refusal("A5", "empty table: nothing to "
                            "allocate.")
    if not factors:
        raise Refusal("A5", "factors must name at least one "
                            "grouping column.")
    needed = [value_column, *factors]
    if source_column is not None and \
            source_column in df.columns:
        needed.append(source_column)
    elif source_column is not None and \
            source_column != "source":
        needed.append(source_column)
    missing = [c for c in needed if c not in df.columns]
    if missing:
        raise Refusal("A5", f"missing required columns: "
                            f"{missing}")
    values = pd.to_numeric(df[value_column], errors="coerce")
    if values.isna().any() or \
            not np.isfinite(values.to_numpy(float)).all():
        raise Refusal(
            "A5", f"value column {value_column!r} contains "
            "missing, non-numeric or non-finite entries; "
            "clean or drop "
            "them explicitly before calling.")
    label_columns = list(factors)
    if source_column is not None and \
            source_column in df.columns:
        label_columns.append(source_column)
    for factor in label_columns:
        labels = list(df[factor].dropna().unique())
        if len({str(x) for x in labels}) != len(labels):
            raise Refusal(
                "A5", f"labels in {factor!r} collide when "
                "written as text (for example 1 and '1'); "
                "rename them so every level stays "
                "distinguishable.")
        if df[factor].isna().any():
            raise Refusal(
                "A5", f"factor column {factor!r} contains "
                "missing labels; assign every row a level or "
                "drop the rows explicitly before calling.")
    if not isinstance(min_levels, int) or \
            isinstance(min_levels, bool) or min_levels < 2:
        raise Refusal("A5", "min_levels must be an integer "
                            "of at least 2.")

    work = df.copy()
    work[value_column] = values
    has_source = source_column is not None and \
        source_column in work.columns
    if has_source:
        sides = sorted(work[source_column].astype(str).unique())
    else:
        sides = ["all"]

    out_sides = {}
    for side in sides:
        frame = (work if not has_source else
                 work[work[source_column].astype(str) == side])
        allocations = {}
        eligible = []
        for factor in factors:
            labels = frame[factor].astype(str).to_numpy()
            n_levels = len(set(labels))
            if n_levels < min_levels:
                groups = frame.groupby(
                    frame[factor].astype(str))[value_column]
                allocations[factor] = {
                    "status": "abstain_few_levels",
                    "n_levels": int(n_levels),
                    "min_levels": int(min_levels),
                    "n": int(len(frame)),
                    "group_sizes": {
                        str(k): int(v) for k, v in
                        groups.size().sort_index().items()},
                    "group_means": {
                        str(k): float(v) for k, v in
                        groups.mean().sort_index().items()},
                    "between_variance_component": None,
                    "between_share_of_factor_total": None,
                    "reason": f"only {n_levels} levels "
                              f"(< min_levels={min_levels}): "
                              "a variance component from so "
                              "few levels is too weak to "
                              "report; counts and group means "
                              "are shown instead. Lower "
                              "min_levels explicitly to "
                              "override, knowing the weakness.",
                }
            else:
                alloc = _one_way(
                    frame[value_column].to_numpy(float),
                    labels)
                alloc["status"] = (
                    "reported" if alloc["reason"] is None
                    else "abstain_unidentified")
                allocations[factor] = alloc
                if alloc["status"] == "reported":
                    eligible.append(factor)
        if not joint_model:
            joint = {"available": False,
                     "reason": "joint_model=False; descriptive "
                               "one-way allocations only."}
        elif not eligible:
            joint = {"available": False,
                     "reason": "no factor is eligible for "
                               "the joint model (few levels "
                               "or unidentified, per factor "
                               "above); no joint model is "
                               "fit on weak components."}
        else:
            joint = _mixedlm(frame, eligible, value_column)
            excluded = [f for f in factors
                        if f not in eligible
                        and allocations[f]["status"]
                        == "abstain_few_levels"]
            if excluded:
                joint["excluded_few_level_factors"] = excluded
            unidentified = [f for f in factors
                            if allocations[f]["status"]
                            == "abstain_unidentified"]
            if unidentified:
                joint["excluded_unidentified_factors"] = \
                    unidentified
        out_sides[side] = {
            "n": int(len(frame)),
            "factors": allocations,
            "joint_model": joint,
        }
    return {
        "tool": "spreadgate",
        "stage": "variance_allocation",
        "factors": factors,
        "value_column": value_column,
        "min_levels": int(min_levels),
        "sides": out_sides,
        "note": ALLOCATION_NOTE,
    }


def render_variance_allocation_markdown(report: dict) -> str:
    """Plain rendering; descriptive, abstentions named."""
    lines = ["# spreadgate variance allocation (descriptive)",
             "", report["note"], ""]
    for side, block in report["sides"].items():
        lines.append(f"## {side} (n={block['n']})")
        for factor, alloc in block["factors"].items():
            if alloc["status"] != "reported":
                lines.append(
                    f"- {factor}: abstain, "
                    f"{alloc['n_levels']} levels. "
                    f"{alloc['reason']}")
            else:
                share = alloc["between_share_of_factor_total"]
                lines.append(
                    f"- {factor}: {alloc['n_levels']} levels, "
                    "between component "
                    f"{alloc['between_variance_component']}, "
                    "residual "
                    f"{alloc['ms_within_residual_variance']}, "
                    "between share "
                    f"{'-' if share is None else round(share, 3)}")
        joint = block["joint_model"]
        if joint.get("available"):
            lines.append(
                "- joint MixedLM: converged="
                f"{joint['converged']}, components "
                + ", ".join(
                    f"{name}={comp['variance']}"
                    + (" (at boundary)"
                       if comp["at_boundary"] else "")
                    for name, comp in
                    joint["components"].items())
                + f", residual={joint['residual_variance']}")
            if not joint["converged"]:
                lines.append(f"  - {joint['convergence_note']}")
            for warning in joint.get("fit_warnings", []):
                lines.append(f"  - fit warning: {warning}")
            if joint.get("missing_components_note"):
                lines.append(
                    f"  - {joint['missing_components_note']}")
        else:
            lines.append(f"- joint model: {joint['reason']}")
        if joint.get("excluded_few_level_factors"):
            lines.append(
                "- excluded from joint model (few levels): "
                + ", ".join(
                    joint["excluded_few_level_factors"]))
        if joint.get("excluded_unidentified_factors"):
            lines.append(
                "- excluded from joint model "
                "(unidentified): "
                + ", ".join(
                    joint["excluded_unidentified_factors"]))
        lines.append("")
    return "\n".join(lines) + "\n"
