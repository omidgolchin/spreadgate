"""Visual verdict: the ratio and interval against the band.

matplotlib is an optional dependency (``pip install
spreadgate[plot]``); importing this module never requires it, and
calling :func:`plot_verdict` without it raises a clear error
naming the install command instead of an ImportError traceback
from deep inside.

The figure carries the verdict inseparably: band, ratio, 90%
interval, verdict word, correction status and gating mode are
all drawn on the figure itself, so a screenshot cannot travel
without its context.
"""
from __future__ import annotations

from .contract import Refusal


def _require_matplotlib():
    try:
        import matplotlib
    except ImportError as exc:
        raise Refusal(
            "A5", "plot_verdict needs matplotlib, which is an "
            "optional dependency: pip install 'spreadgate[plot]' "
            "(or pip install matplotlib). The report itself does "
            "not need it.") from exc
    return matplotlib


def _rows(report: dict):
    """(label, verdict_block) rows: pooled, then subgroups."""
    if report.get("stage") == "subgroups":
        rows = [("pooled", report["pooled"]["verdict_block"])]
        for name, sub in report["subgroups"].items():
            rows.append((str(name), sub["verdict_block"]))
        return rows
    return [("pooled", report["verdict_block"])]


def plot_verdict(report: dict, *, ax=None, title=None):
    """Plot a report's verdict: ratio + 90% CI against the band.

    Accepts a pooled report from :func:`spreadgate.report` or a
    subgroup report from :func:`spreadgate.subgroup_report`
    (one row per subgroup, pooled first). Refused verdicts with
    no ratio are drawn as text rows, never silently dropped.

    Parameters
    ----------
    report : dict
        A report document.
    ax : matplotlib Axes, optional
        Draw on this axes; a new figure is made otherwise.
    title : str, optional
        Figure title. The verdict text is drawn regardless.

    Returns
    -------
    matplotlib.figure.Figure
        The figure (save it with ``fig.savefig(...)``; format
        follows the file extension).

    Raises
    ------
    Refusal
        A5 if matplotlib is not installed, or the document has
        no verdict block.
    """
    matplotlib = _require_matplotlib()
    if "verdict_block" not in report and \
            report.get("stage") != "subgroups":
        raise Refusal(
            "A5", "plot_verdict needs a spreadgate report "
            "document with a verdict_block.")
    if ax is None:
        matplotlib.use("Agg", force=False)
        import matplotlib.pyplot as plt
        rows = _rows(report)
        fig, ax = plt.subplots(
            figsize=(7.2, 1.6 + 0.7 * len(rows)), dpi=200)
    else:
        fig = ax.figure
        rows = _rows(report)
    blo, bhi = rows[0][1]["bounds"]
    ax.axvspan(blo, bhi, color="#cfe8cf", zorder=0)
    ax.axvline(1.0, color="grey", lw=0.8, ls=":")
    labels = []
    for i, (label, vb) in enumerate(rows):
        y = len(rows) - i
        labels.append(label)
        cs = vb.get("correction_status", {})
        context = (f"verdict: {vb['verdict']}  |  real="
                   f"{cs.get('real', '?')}, sim="
                   f"{cs.get('sim', '?')}  |  "
                   f"{vb.get('gating_mode', '')}")
        if vb.get("ratio") is None:
            ax.text(blo, y, f"  {context} (no ratio)",
                    va="center", fontsize=9)
            continue
        ratio = vb["ratio"]
        lo, hi = vb["ci90_ratio"]
        ax.errorbar(
            [ratio], [y],
            xerr=[[ratio - lo], [hi - ratio]], fmt="o",
            color="#1f4e79", ecolor="#1f4e79", elinewidth=2,
            capsize=5, markersize=6, zorder=3)
        ax.text(
            hi * 1.04, y,
            f"{ratio:.2f} [{lo:.2f}, {hi:.2f}]  {context}",
            va="center", fontsize=9, color="#1f4e79")
    ax.text((blo * bhi) ** 0.5, len(rows) + 0.55,
            f"equivalence band [{blo:.2f}, {bhi:.2f}]",
            ha="center", fontsize=9)
    ax.set_xscale("log")
    ax.set_yticks([len(rows) - i for i in range(len(rows))])
    ax.set_yticklabels(labels)
    ax.set_ylim(0.4, len(rows) + 0.9)
    ax.set_xlabel("spread ratio (sim / real), log scale")
    ax.get_xaxis().set_major_formatter(
        matplotlib.ticker.ScalarFormatter())
    for spine in ("top", "right", "left"):
        ax.spines[spine].set_visible(False)
    if report.get("stage") == "subgroups":
        fig.text(0.01, 0.01,
                 "Per-subgroup intervals, not simultaneous; "
                 "no family verdict. Within-group "
                 "heterogeneity only; means/gaps not assessed.",
                 fontsize=8, ha="left")
    if title:
        ax.set_title(title, fontsize=11, loc="left")
    fig.tight_layout()
    return fig
