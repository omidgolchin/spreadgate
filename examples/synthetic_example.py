"""Runnable example on bundled synthetic data (no download).

    python examples/synthetic_example.py

Two small tables ship in examples/data/:

- panel.csv: 300 paired units, one draw each (a person and their
  simulated twin). The twin tracks the person but compresses the
  spread, the usual failure this library exists to catch.
- replicates.csv: 200 units x 5 replicate draws per side, so the
  F1 seed correction has something to separate.
"""
from pathlib import Path

import pandas as pd

import spreadgate as sg

HERE = Path(__file__).resolve().parent


def main():
    panel = pd.read_csv(HERE / "data" / "panel.csv")
    print(sg.render_markdown(sg.report(panel, mode="one_draw")))

    replicates = pd.read_csv(HERE / "data" / "replicates.csv")
    print(sg.render_markdown(sg.report(
        replicates, mode="replicates", replicate_scope="seed_only")))


if __name__ == "__main__":
    main()
