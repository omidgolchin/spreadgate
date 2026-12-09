"""Study-planning example on the bundled pilot table.

    python examples/planner_example.py

Runs the planner in quick mode on examples/data/pilot.csv
(250 units x 5 replicate draws per side) over a small design
grid, and prints the plan. The recommendation is experimental
(it failed 2 of 5 judged setups in the planner's own
validation); the projected interval widths are the more
reliable output. See VALIDATION.md.
"""
from pathlib import Path

import pandas as pd

import spreadgate as sg

HERE = Path(__file__).resolve().parent


def main():
    pilot = pd.read_csv(HERE / "data" / "pilot.csv")
    plan = sg.plan_study(pilot, replicate_scope="seed_only",
                         quick=True, n_grid=(200, 400), r_grid=(5, 10))
    print(sg.render_planner_markdown(plan))


if __name__ == "__main__":
    main()
