import time

import numpy as np
import pandas as pd

from spreadgate import aggregate, spread_gate
from spreadgate.core import side_values


def test_aggregation_once_and_resampling_on_small_frame():
    rng = np.random.default_rng(0)
    n_units, n_items = 20_000, 10
    df = pd.DataFrame({
        "unit_id": np.repeat(np.arange(n_units), n_items * 2),
        "source": (["real"] * n_items + ["sim"] * n_items) * n_units,
        "item": list(range(n_items)) * 2 * n_units,
        "value": rng.normal(0, 1, n_units * n_items * 2)})
    t0 = time.perf_counter()
    agg = aggregate(df)
    t_agg = time.perf_counter() - t0
    # The aggregated frame is one row per unit x source, not per row.
    assert len(agg) == 2 * n_units
    assert agg["n_items"].iloc[0] == n_items
    t0 = time.perf_counter()
    out = spread_gate(side_values(agg, "real"), side_values(agg, "sim"),
                      n_boot=200)
    t_gate = time.perf_counter() - t0
    assert out["ratio"] > 0
    # Generous ceilings: the point is that resampling runs on the
    # aggregated frame (40k rows), not the raw table (400k rows).
    assert t_agg < 10.0
    assert t_gate < 20.0
