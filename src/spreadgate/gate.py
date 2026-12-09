"""F2: the spread equivalence gate, and the honest one-draw mode.

The gate is a TOST read of a bootstrap interval for the log spread
ratio against log-symmetric bounds (default [0.80, 1.25], 90% CI).

Directional gating table (a verdict is legitimate only when the known
bias works against it):

- both sides corrected: full gate (accept / refine / abstain);
- exactly one side corrected: only the bias-robust far-bound refine
  survives; accept always abstains;
- neither side corrected: the gate never fires; the output is a
  descriptive ratio with bias directions and diagnostics only.

Bias directions (arithmetic, not flags): an uncorrected sim side biases
the ratio UP (its spread still contains run-to-run noise); an
uncorrected real side biases the ratio DOWN.

An abstention is computed, never bare: it carries the interval, the
bias directions, and projected interval widths under larger unit
counts. The projection itself abstains when the data are heavy-tailed
(excess kurtosis > 10) or a side sits on a boundary (zero spread).
"""
from __future__ import annotations

import numpy as np
from scipy import stats

from .contract import Refusal

DEFAULT_BOUNDS = (0.80, 1.25)


def _excess_kurtosis(x: np.ndarray) -> float:
    return float(stats.kurtosis(x)) if len(x) > 3 else 0.0


def _projected_widths(width: float, n_eff: int, kurt_max: float,
                      boundary: bool) -> dict:
    """Projected 90% CI widths on the log scale under +units scenarios."""
    if boundary or kurt_max > 10.0:
        return {"projection_abstained": True,
                "reason": ("boundary (zero spread) or excess kurtosis "
                           f"{kurt_max:.2f} > 10; width projection would "
                           "not be honest")}
    out = {"projection_abstained": False}
    for mult in (2, 4):
        out[f"width_at_{mult}x_units"] = float(width / np.sqrt(mult))
    return out


def decide_gate(ratio: float, ci90_log, *, bounds=DEFAULT_BOUNDS,
                real_corrected: bool = False,
                sim_corrected: bool = False,
                bias_directions: dict | None = None,
                abstain_payload: dict | None = None) -> dict:
    """The directional gating table, applied to a precomputed interval.

    A verdict is legitimate only when the known bias works against
    it: both sides corrected → the full gate (accept / refine /
    abstain); exactly one side corrected → only the bias-robust
    far-bound refine survives and accept always abstains; neither
    side corrected → ``descriptive_only``, the gate never fires.

    Parameters
    ----------
    ratio : float
        The spread ratio (sim/real) the interval belongs to.
    ci90_log : sequence of float
        The 90% interval for the log spread ratio, ``[lo, hi]``.
    bounds : tuple of float
        Equivalence bounds on the ratio scale (default
        ``(0.80, 1.25)``).
    real_corrected, sim_corrected : bool
        Whether each side's spread carries a seed-noise
        correction. An uncorrected sim side biases the ratio up;
        an uncorrected real side biases it down.
    bias_directions : dict, optional
        Precomputed bias-direction labels; derived from the
        correction flags when omitted.
    abstain_payload : dict, optional
        Merged into abstain results — computed abstentions are
        never bare: the caller supplies its interval / projection
        material.

    Returns
    -------
    dict
        ``verdict`` (``"accept"``, ``"refine"``, ``"abstain"`` or
        ``"descriptive_only"``), ``reason`` and ``gating_mode``.

    Examples
    --------
    >>> import numpy as np
    >>> from spreadgate import decide_gate
    >>> out = decide_gate(0.72, [np.log(0.66), np.log(0.79)],
    ...                   real_corrected=True, sim_corrected=True)
    >>> out["verdict"]
    'refine'
    """
    lo, hi = float(ci90_log[0]), float(ci90_log[1])
    log_lo_b, log_hi_b = np.log(bounds[0]), np.log(bounds[1])
    if bias_directions is None:
        bias_directions = {}
        if not sim_corrected:
            bias_directions["sim"] = "uncorrected: ratio biased up"
        if not real_corrected:
            bias_directions["real"] = "uncorrected: ratio biased down"

    def abstain(reason):
        out = {"verdict": "abstain", "reason": reason,
               "gating_mode": None}
        if abstain_payload:
            out.update(abstain_payload)
        return out

    inside = lo >= log_lo_b and hi <= log_hi_b
    below = hi < log_lo_b
    above = lo > log_hi_b
    if real_corrected and sim_corrected:
        if inside:
            return {"verdict": "accept",
                    "reason": "90% CI inside the equivalence bounds.",
                    "gating_mode": "full_gate"}
        if below:
            return {"verdict": "refine",
                    "reason": "90% CI entirely below the lower bound: "
                              "simulated spread is too narrow.",
                    "gating_mode": "full_gate"}
        if above:
            return {"verdict": "refine",
                    "reason": "90% CI entirely above the upper bound: "
                              "simulated spread is too wide.",
                    "gating_mode": "full_gate"}
        out = abstain("90% CI straddles an equivalence bound.")
        out["gating_mode"] = "full_gate"
        return out
    if real_corrected ^ sim_corrected:
        if not sim_corrected and below:
            return {"verdict": "refine",
                    "reason": "CI below the lower bound and the "
                              "uncorrected sim side biases the ratio "
                              "up, so the true ratio is lower still.",
                    "gating_mode": "one_side_corrected"}
        if not real_corrected and above:
            return {"verdict": "refine",
                    "reason": "CI above the upper bound and the "
                              "uncorrected real side biases the ratio "
                              "down, so the true ratio is higher still.",
                    "gating_mode": "one_side_corrected"}
        out = abstain("exactly one side is corrected: accept always "
                      "abstains in this mode, and no bias-robust "
                      "refine applies.")
        out["gating_mode"] = "one_side_corrected"
        return out
    return {"verdict": "descriptive_only",
            "reason": "neither side is corrected: opposing biases "
                      "make the net direction unidentified, so the "
                      "gate does not fire. Ratio and interval are "
                      "descriptive only.",
            "gating_mode": "neither_corrected_descriptive_only"}


def spread_gate(y_real, y_sim, *, real_corrected: bool = False,
                sim_corrected: bool = False, bounds=DEFAULT_BOUNDS,
                paired: bool = False, n_boot: int = 1000,
                seed: int = 20261205) -> dict:
    """Gate the spread ratio SD(sim)/SD(real).

    Computes the ratio of the two sides' standard deviations and
    a percentile bootstrap 90% interval for its log, then applies
    the directional gating table (:func:`decide_gate`). This is
    the gate on *uncorrected* unit values; the seed-corrected
    gate is F1 (see :func:`spreadgate.build_f1_report`).

    Parameters
    ----------
    y_real, y_sim : array-like of float
        Unit-level values for the real and simulated sides (one
        value per unit).
    real_corrected, sim_corrected : bool
        Whether each side's spread was seed-corrected outside
        this function. In the report layer these flags are the
        caller's assertion and are labelled caller-asserted.
    bounds : tuple of float
        Equivalence bounds on the ratio scale (default
        ``(0.80, 1.25)``).
    paired : bool
        Resample the two sides with the same unit indices (same
        physical units on both sides).
    n_boot : int
        Bootstrap replicates for the interval.
    seed : int
        Random seed for the bootstrap.

    Returns
    -------
    dict
        The ratio, its 90% bootstrap CI on the log and ratio
        scales, the verdict word, the gating mode, bias
        directions, both SDs and unit counts — and, for
        abstentions, projected interval widths at 2× and 4× the
        unit count.

    Raises
    ------
    Refusal
        A5 if a side has fewer than 3 units, contains non-finite
        values, or has zero spread.

    Examples
    --------
    >>> import numpy as np
    >>> from spreadgate import spread_gate
    >>> rng = np.random.default_rng(0)
    >>> out = spread_gate(rng.normal(0, 1, 300),
    ...                   rng.normal(0, 0.7, 300))
    >>> out["verdict"]  # neither side corrected: descriptive only
    'descriptive_only'
    """
    y_real = np.asarray(y_real, float)
    y_sim = np.asarray(y_sim, float)
    for name, arr in (("real", y_real), ("sim", y_sim)):
        if len(arr) < 3:
            raise Refusal("A5", f"{name} side has {len(arr)} units; at "
                                "least 3 are required.")
        if not np.all(np.isfinite(arr)):
            raise Refusal("A5", f"{name} side contains non-finite values.")
    sd_r, sd_s = float(np.std(y_real, ddof=1)), float(np.std(y_sim, ddof=1))
    if sd_r == 0.0 or sd_s == 0.0:
        raise Refusal("A5", "a side has zero spread; no ratio exists.")
    ratio = sd_s / sd_r
    log_ratio = float(np.log(ratio))
    rng = np.random.default_rng(seed)
    boots = []
    n_r, n_s = len(y_real), len(y_sim)
    for _ in range(n_boot):
        if paired and n_r == n_s:
            idx = rng.integers(0, n_r, size=n_r)
            br, bs = y_real[idx], y_sim[idx]
        else:
            br = y_real[rng.integers(0, n_r, size=n_r)]
            bs = y_sim[rng.integers(0, n_s, size=n_s)]
        if np.std(br, ddof=1) > 0 and np.std(bs, ddof=1) > 0:
            boots.append(np.log(np.std(bs, ddof=1) / np.std(br, ddof=1)))
    lo, hi = (float(x) for x in np.percentile(boots, [5, 95]))
    ci_ratio = [float(np.exp(lo)), float(np.exp(hi))]

    bias = {}
    if not sim_corrected:
        bias["sim"] = "uncorrected: ratio biased up"
    if not real_corrected:
        bias["real"] = "uncorrected: ratio biased down"
    kurt_max = max(_excess_kurtosis(y_real), _excess_kurtosis(y_sim))
    n_eff = min(n_r, n_s)

    def abstain(reason):
        return {"verdict": "abstain", "reason": reason,
                "projected_widths": _projected_widths(
                    hi - lo, n_eff, kurt_max, boundary=False)}

    result = {"ratio": float(ratio), "log_ratio": log_ratio,
              "ci90_log": [lo, hi], "ci90_ratio": ci_ratio,
              "bounds": [float(bounds[0]), float(bounds[1])],
              "sd_real": sd_r, "sd_sim": sd_s,
              "n_real": int(n_r), "n_sim": int(n_s),
              "bias_directions": bias,
              "real_corrected": bool(real_corrected),
              "sim_corrected": bool(sim_corrected)}

    decision = decide_gate(
        ratio, [lo, hi], bounds=bounds,
        real_corrected=real_corrected, sim_corrected=sim_corrected,
        bias_directions=bias,
        abstain_payload={"projected_widths": _projected_widths(
            hi - lo, n_eff, kurt_max, boundary=False)})
    result.update(decision)
    return result
