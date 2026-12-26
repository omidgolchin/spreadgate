"""Shape complements: descriptive distances beside the verdict.

Wasserstein and energy distances between the real and simulated
unit-level values, computed after mean-centring each side, so they
remove any mean shift, which spreadgate does not assess.
They still reflect scale as well as shape: a pure spread
mismatch moves them, so read them beside the ratio, never
as isolated shape. In replicate data the unit means also
carry uncorrected replicate noise. These are complements reported next to
the spread verdict. They are not a second gate: no bounds, no
verdict, no pass/fail is attached to them, and a small distance
does not override an abstain or refine verdict.
"""
from __future__ import annotations

import numpy as np
from scipy import stats

from .contract import Refusal

SHAPE_NOTE = (
    "descriptive shape complements only (mean-centred unit "
    "values; scale and replicate noise also move them): "
    "not a gate, no bounds, and no verdict follows "
    "from them; the spread verdict above stands on its own")


def shape_complements(y_real, y_sim) -> dict:
    """Mean-centred Wasserstein and energy distances.

    Parameters
    ----------
    y_real, y_sim : array-like
        Unit-level values (one value per unit) for each side.

    Returns
    -------
    dict
        ``wasserstein`` and ``energy`` distances on mean-centred
        values, each also divided by the real side's SD
        (``*_per_real_sd``) so the scale is readable, the unit
        counts, and the descriptive-only note.

    Raises
    ------
    Refusal
        A5 if either side has fewer than 3 finite values or the
        real side has zero spread.
    """
    real = np.asarray(y_real, dtype=float).ravel()
    sim = np.asarray(y_sim, dtype=float).ravel()
    real = real[np.isfinite(real)]
    sim = sim[np.isfinite(sim)]
    if len(real) < 3 or len(sim) < 3:
        raise Refusal(
            "A5", "shape complements need at least 3 finite "
            "unit values per side.")
    sd_real = float(np.std(real, ddof=1))
    if sd_real <= 0:
        raise Refusal(
            "A5", "real side has zero spread; shape complements "
            "are not defined.")
    real_c = real - real.mean()
    sim_c = sim - sim.mean()
    wasserstein = float(stats.wasserstein_distance(real_c, sim_c))
    energy = float(stats.energy_distance(real_c, sim_c))
    return {
        "wasserstein": wasserstein,
        "energy": energy,
        "wasserstein_per_real_sd": wasserstein / sd_real,
        "energy_per_real_sd": energy / sd_real,
        "mean_centred": True,
        "n_units": {"real": int(len(real)), "sim": int(len(sim))},
        "note": SHAPE_NOTE,
    }
