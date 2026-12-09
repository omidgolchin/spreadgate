"""Generate the README gate figure from the bundled example data.

    python examples/make_gate_figure.py

Runs the F1 report on examples/data/replicates.csv and plots the
seed-corrected spread ratio and its 90% interval against the
equivalence band [0.80, 1.25], on a log scale. The bundled example
abstains — the interval straddles the lower bound — which is the
point of the figure: the gate says so instead of forcing a verdict.

Writes docs/assets/gate_interval.svg (SVG: text, so it travels
with the repo like any other source file). Requires matplotlib
(a figure-generation tool only; it is not a package dependency).
"""
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402

import spreadgate as sg  # noqa: E402

HERE = Path(__file__).resolve().parent
OUT = HERE.parent / "docs" / "assets" / "gate_interval.svg"


def main():
    df = pd.read_csv(HERE / "data" / "replicates.csv")
    report = sg.report(df, mode="replicates",
                       replicate_scope="seed_only")
    vb = report["verdict_block"]
    ratio = vb["ratio"]
    lo, hi = vb["ci90_ratio"]
    blo, bhi = vb["bounds"]

    fig, ax = plt.subplots(figsize=(7.2, 2.4), dpi=200)
    ax.axvspan(blo, bhi, color="#cfe8cf", zorder=0)
    ax.axvline(1.0, color="grey", lw=0.8, ls=":")
    ax.errorbar([ratio], [1], xerr=[[ratio - lo], [hi - ratio]],
                fmt="o", color="#1f4e79", ecolor="#1f4e79",
                elinewidth=2, capsize=5, markersize=6, zorder=3)
    ax.text((blo * bhi) ** 0.5, 1.22, "equivalence band "
            f"[{blo:.2f}, {bhi:.2f}]", ha="center", fontsize=9)
    ax.text(ratio, 0.78, f"corrected ratio {ratio:.2f}\n"
            f"90% CI [{lo:.2f}, {hi:.2f}]", ha="center",
            fontsize=9, color="#1f4e79")
    ax.text(1.38, 1.0, "verdict: abstain\n(the interval straddles\n"
            "the lower bound)", fontsize=9, va="center")
    ax.set_xscale("log")
    ax.set_xlim(0.55, 1.5)
    ax.set_ylim(0.55, 1.4)
    ax.set_yticks([])
    ax.set_xticks([0.6, 0.7, 0.8, 0.9, 1.0, 1.1, 1.25, 1.4])
    ax.get_xaxis().set_major_formatter(
        matplotlib.ticker.ScalarFormatter())
    ax.set_xlabel("spread ratio (sim / real), log scale")
    for spine in ("top", "right", "left"):
        ax.spines[spine].set_visible(False)
    fig.tight_layout()
    OUT.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(OUT)
    print(f"wrote {OUT} (ratio {ratio:.4f}, CI [{lo:.4f}, "
          f"{hi:.4f}], verdict {vb['verdict']})")


if __name__ == "__main__":
    main()
