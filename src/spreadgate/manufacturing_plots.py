"""Manufacturing plots: thin renderers over JSON plot data.

matplotlib is optional (``pip install 'spreadgate[plot]'``);
absence raises a plain error naming the extra.  Every figure
carries its context in the title so it cannot circulate as a
bare picture detached from what was compared.
"""
from __future__ import annotations


def _require_matplotlib():
    try:
        import matplotlib.pyplot as plt
    except ImportError:
        raise ImportError(
            "plotting needs matplotlib: pip install "
            "'spreadgate[plot]'") from None
    return plt


def _axes(plt, ax, title):
    if ax is None:
        _, ax = plt.subplots()
    ax.set_title(title)
    return ax


def plot_qq(data: dict, *, ax=None,
            title="two-sample QQ: sim vs real quantiles"):
    """Sim quantiles against real quantiles; diagonal = match."""
    plt = _require_matplotlib()
    qq = data["qq"]
    ax = _axes(plt, ax, title)
    ax.plot(qq["real_quantiles"], qq["sim_quantiles"], ".",
            ms=3, label="quantiles")
    lo = min(qq["real_quantiles"] + qq["sim_quantiles"])
    hi = max(qq["real_quantiles"] + qq["sim_quantiles"])
    ax.plot([lo, hi], [lo, hi], "-", lw=1, label="identity")
    ax.set_xlabel("real quantile")
    ax.set_ylabel("sim quantile")
    ax.legend()
    return ax


def plot_ecdf(data: dict, *, ax=None,
              title="ECDF: real vs sim"):
    plt = _require_matplotlib()
    ax = _axes(plt, ax, title)
    for side in ("real", "sim"):
        pts = data["ecdf"][side]
        ax.step(pts["x"], pts["y"], where="post", label=side)
    ax.set_xlabel("value")
    ax.set_ylabel("fraction at or below")
    ax.legend()
    return ax


def plot_capability(data: dict, *, ax=None,
                    title="distribution vs specification limits"):
    plt = _require_matplotlib()
    hist = data["capability_histogram"]
    edges = hist["bin_edges"]
    centres = [(edges[i] + edges[i + 1]) / 2
               for i in range(len(edges) - 1)]
    width = (edges[1] - edges[0]) if len(edges) > 1 else 1.0
    ax = _axes(plt, ax, title)
    ax.bar(centres, hist["real_counts"], width=width,
           alpha=0.55, label="real")
    ax.bar(centres, hist["sim_counts"], width=width,
           alpha=0.55, label="sim")
    limits = hist.get("spec_limits") or (None, None)
    for limit, label in zip(limits, ("LSL", "USL")):
        if limit is not None:
            ax.axvline(limit, color="red", lw=1.5, label=label)
    ax.set_xlabel("value")
    ax.set_ylabel("count")
    ax.legend()
    return ax


def plot_subgroup_forest(data: dict, *, bounds=(0.80, 1.25),
                         ax=None,
                         title="subgroup spread ratios vs band"):
    """Per-subgroup ratio + interval against the equivalence band.

    Intervals are per-subgroup, not simultaneous; the figure
    says so, matching the subgroup report's multiplicity note.
    """
    plt = _require_matplotlib()
    rows = data.get("subgroup_forest")
    if not rows:
        raise ValueError(
            "subgroup_forest: no subgroup rows in plot data; "
            "run subgroup_report first")
    if all(row.get("ratio") is None for row in rows):
        raise ValueError(
            "subgroup_forest: every subgroup ratio is None "
            "(all abstained/refused); nothing to plot")
    ax = _axes(plt, ax, title)
    ax.axvspan(bounds[0], bounds[1], alpha=0.15,
               label="equivalence band")
    ax.axvline(1.0, color="grey", lw=1)
    for i, row in enumerate(rows):
        ratio, ci = row.get("ratio"), row.get("ci90_ratio")
        if ratio is None:
            continue
        xerr = None
        if ci and ci[0] is not None and ci[1] is not None:
            xerr = [[ratio - ci[0]], [ci[1] - ratio]]
        ax.errorbar(ratio, i, xerr=xerr, fmt="o", ms=4)
    ax.set_yticks(range(len(rows)))
    ax.set_yticklabels(
        [f"{r['subgroup']} ({r.get('verdict')})" for r in rows])
    ax.set_xlabel("spread ratio sim/real (per-subgroup 90% CI, "
                  "not simultaneous)")
    ax.legend()
    return ax
