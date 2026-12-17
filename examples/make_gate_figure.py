"""Generate the README / docs gate figure.

    python examples/make_gate_figure.py

Runs the F1 report on three tables and plots each seed-corrected
spread ratio with its 90% interval against the equivalence band
[0.80, 1.25], on a log scale — one table per verdict:

- ``pilot`` (bundled, 250 units x 5 draws per side): accept;
- ``replicates`` (bundled, 200 units x 5): abstain — the interval
  straddles the lower bound, so the gate says so instead of
  forcing a verdict;
- the README quickstart table (generated below exactly as the
  README prints it, 400 units x 5): refine — simulated units too
  uniform.

Every number on the figure is computed here; nothing is typed in.
Writes docs/assets/verdicts.svg (text glyphs are stored as
paths, so the SVG renders the same everywhere; no timestamp, so
re-running it changes nothing unless a number changes). Requires
matplotlib (a figure-generation tool only; it is not a package
dependency). Uses the Inter font when installed, otherwise
matplotlib's default sans-serif.
"""
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib import font_manager  # noqa: E402

import spreadgate as sg  # noqa: E402
from spreadgate.datasets import load_example  # noqa: E402

HERE = Path(__file__).resolve().parent
OUT = HERE.parent / "docs" / "assets" / "verdicts.svg"

INK, INK2, INK3 = "#1C1C1C", "#5B5B5B", "#8C8C8C"
HAIR, BAND, BAND_EDGE = "#DAD7D0", "#E6ECF2", "#7F93A8"
VERDICT_COLOR = {"accept": "#1F7A4D", "abstain": "#B5781C",
                 "refine": "#B33A2F"}


def quickstart_table():
    """The README quickstart table, generated exactly as printed."""
    rng = np.random.default_rng(7)
    rows = []
    for unit in range(400):
        real_effect = rng.normal(0, 1.0)
        sim_effect = rng.normal(0, 0.7)
        for rep in range(5):
            rows.append((unit, "real", rep,
                         real_effect + rng.normal(0, 0.8)))
            rows.append((unit, "sim", rep,
                         sim_effect + rng.normal(0, 0.8)))
    return pd.DataFrame(rows, columns=["unit_id", "source",
                                       "replicate", "value"])


def read(df, label):
    report = sg.report(df, mode="replicates",
                       replicate_scope="seed_only")
    vb = report["verdict_block"]
    n = df.loc[df["source"] == "real", "unit_id"].nunique()
    r = int(df.groupby(["source", "unit_id"]).size().median())
    return dict(label=label, n=n, r=r, verdict=vb["verdict"],
                ratio=vb["ratio"], lo=vb["ci90_ratio"][0],
                hi=vb["ci90_ratio"][1], bounds=vb["bounds"])


def main():
    if any(f.name == "Inter" for f in font_manager.fontManager.ttflist):
        plt.rcParams["font.family"] = "Inter"
    plt.rcParams["svg.hashsalt"] = "spreadgate"  # stable SVG ids

    rows = [read(load_example("pilot"), "pilot"),
            read(load_example("replicates"), "replicates"),
            read(quickstart_table(), "quickstart")]
    blo, bhi = rows[0]["bounds"]

    fig = plt.figure(figsize=(8.0, 3.3), dpi=100)
    ax = fig.add_axes([0.03, 0.20, 0.62, 0.70])
    ax.set_xscale("log")
    ax.set_xlim(0.6, 1.4)
    ticks = (0.6, 0.7, 0.8, 0.9, 1.0, 1.1, 1.25, 1.4)
    ax.set_xticks(ticks)
    ax.set_xticklabels([f"{t:g}" for t in ticks])
    ax.minorticks_off()
    ax.tick_params(axis="x", colors=INK2, labelsize=9, length=3,
                   width=0.6, color=HAIR)
    ax.set_yticks([])
    for spine in ("top", "right", "left"):
        ax.spines[spine].set_visible(False)
    ax.spines["bottom"].set_color(HAIR)
    ax.axvspan(blo, bhi, color=BAND, lw=0, zorder=0)
    for b in (blo, bhi):
        ax.axvline(b, color=BAND_EDGE, lw=0.8, ls=(0, (3, 3)))
    ax.axvline(1.0, ymax=0.88, color=INK3, lw=0.6, ls=(0, (1, 2.5)))
    ax.text((blo * bhi) ** 0.5, 2.78, f"equivalence band "
            f"[{blo:.2f}, {bhi:.2f}]", ha="center", va="center",
            size=8.5, color=BAND_EDGE)
    ax.set_ylim(-0.5, 2.95)
    ax.set_xlabel("spread ratio, sim / real (log scale): dot = "
                  "seed-corrected ratio, bar = 90% interval",
                  size=8.5, color=INK2, labelpad=6)

    for y, d in zip((2, 1, 0), rows):
        c = VERDICT_COLOR[d["verdict"]]
        ax.plot([d["lo"], d["hi"]], [y, y], color=c, lw=2.2,
                solid_capstyle="round", zorder=3)
        for x in (d["lo"], d["hi"]):
            ax.plot([x, x], [y - 0.09, y + 0.09], color=c, lw=2.2,
                    solid_capstyle="round", zorder=3)
        ax.plot([d["ratio"]], [y], "o", ms=8, mfc=c, mec="white",
                mew=1.4, zorder=4)
        ax.text(0.607, y + 0.36, f"{d['label']} \u00b7 {d['n']} "
                f"\u00d7 {d['r']}", size=8, color=INK2, va="center")
        yf = fig.transFigure.inverted().transform(
            ax.transData.transform((1.0, y)))[1]
        fig.text(0.68, yf + 0.045, "\u25CF", color=c, size=10,
                 va="center")
        fig.text(0.705, yf + 0.045, d["verdict"], size=10.5,
                 weight="semibold", color=INK, va="center")
        fig.text(0.68, yf - 0.035, f"{d['ratio']:.2f}  [{d['lo']:.2f},"
                 f" {d['hi']:.2f}]", size=9, color=INK2, va="center",
                 family="monospace")

    OUT.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(OUT, facecolor="white", metadata={"Date": None})
    for d in rows:
        print(f"{d['label']}: ratio {d['ratio']:.4f}, CI "
              f"[{d['lo']:.4f}, {d['hi']:.4f}], verdict {d['verdict']}")
    print(f"wrote {OUT}")


if __name__ == "__main__":
    main()
