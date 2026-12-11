"""Bundled example tables, shipped inside the package.

Three small synthetic tables, so the README and CLI examples run
immediately after ``pip install spreadgate`` with no download:

- ``"panel"``: 300 paired units, one draw each (a person and
  their simulated twin). The twin tracks the person but
  compresses the spread — the usual failure this library exists
  to catch. For ``report(df, mode="one_draw")``.
- ``"replicates"``: 200 units x 5 replicate draws per side, so
  the F1 seed correction has something to separate. The gate
  abstains on it (corrected ratio 0.77, 90% CI [0.65, 0.89]
  against the [0.80, 1.25] band).
- ``"pilot"``: 250 units x 5 replicate draws per side
  (tau_real = 1.00, tau_sim = 0.95, per-draw noise SD 0.80 on
  both sides), drawn so the study planner can price a decisive
  design for it.

These are synthetic teaching tables, not study data; nothing in
the library's validation record rests on them.
"""
from __future__ import annotations

from importlib import resources
from pathlib import Path

import pandas as pd

__all__ = ["EXAMPLE_NAMES", "example_path", "load_example"]

#: Names of the bundled example tables.
EXAMPLE_NAMES = ("panel", "replicates", "pilot")


def example_path(name: str) -> Path:
    """Path to a bundled example CSV, for tools that take a file.

    Parameters
    ----------
    name : str
        One of ``"panel"``, ``"replicates"``, ``"pilot"``.

    Returns
    -------
    pathlib.Path
        Path to the CSV inside the installed package, e.g. for
        ``spreadgate check <path> --scope seed_only``.

    Examples
    --------
    >>> from spreadgate.datasets import example_path
    >>> example_path("replicates").name
    'replicates.csv'
    """
    if name not in EXAMPLE_NAMES:
        raise ValueError(
            f"unknown example {name!r}; expected one of "
            f"{EXAMPLE_NAMES}")
    return Path(str(resources.files("spreadgate")
                    .joinpath("data", f"{name}.csv")))


def load_example(name: str) -> pd.DataFrame:
    """Load a bundled example table as a DataFrame.

    Parameters
    ----------
    name : str
        One of ``"panel"``, ``"replicates"``, ``"pilot"`` (see
        the module docstring for what each table is).

    Returns
    -------
    pandas.DataFrame
        Long table with ``unit_id``, ``source``, ``value`` and,
        for the replicate tables, ``replicate`` columns.

    Examples
    --------
    >>> from spreadgate.datasets import load_example
    >>> load_example("replicates").shape
    (2000, 4)
    """
    return pd.read_csv(example_path(name))
