"""Deterministic integration: schema, provenance, plot data.

Pipeline users need the same input and seed to produce the same
JSON document, a versioned schema to validate against, and
provenance (versions, seed, input hash, declared config) inside
the document itself.  Plot data travels as arrays in JSON so
figures are thin renderers over the same numbers, not a second
computation that can drift.
"""
from __future__ import annotations

import hashlib
import json
import platform

import numpy as np
import pandas as pd
import scipy

SCHEMA_VERSION = "1.0"


def input_hash(df: pd.DataFrame) -> str:
    """SHA-256 of a canonical CSV rendering of the input.

    Column order is sorted and floats rendered at full
    precision, so the hash is stable across runs and machines
    for identical input.  Row order is part of the input and is
    preserved.
    """
    canonical = df.reindex(columns=sorted(df.columns))
    text = canonical.to_csv(index=False, float_format="%.17g",
                            lineterminator="\n")
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def provenance(df: pd.DataFrame, *, seed=None, config=None,
               package_version: str | None = None) -> dict:
    """Provenance block echoed into the JSON document."""
    if package_version is None:
        from . import __version__ as package_version
    return {
        "schema_version": SCHEMA_VERSION,
        "spreadgate_version": package_version,
        "python_version": platform.python_version(),
        "numpy_version": np.__version__,
        "pandas_version": pd.__version__,
        "scipy_version": scipy.__version__,
        "seed": seed,
        "input_sha256": input_hash(df),
        "input_rows": int(len(df)),
        "input_columns": sorted(str(c) for c in df.columns),
        "config": config or {},
    }


def attach_provenance(report: dict, df: pd.DataFrame, *,
                      seed=None, config=None) -> dict:
    """Return a copy of ``report`` with provenance attached."""
    out = dict(report)
    out["provenance"] = provenance(df, seed=seed, config=config)
    out["schema_version"] = SCHEMA_VERSION
    return out


def verdict_schema() -> dict:
    """JSON Schema (draft 2020-12) for the verdict document.

    For pipeline users to validate with the optional
    ``jsonschema`` package; spreadgate itself does not depend
    on it at runtime.
    """
    return {
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        "$id": "https://omidgolchin.github.io/spreadgate/"
               "schema/verdict-1.0.json",
        "title": "spreadgate verdict document",
        "type": "object",
        "required": ["schema_version", "verdict_block",
                     "provenance"],
        "properties": {
            "schema_version": {"const": SCHEMA_VERSION},
            "verdict_block": {
                "type": "object",
                "required": ["verdict"],
                "properties": {
                    "verdict": {"enum": ["accept", "refine",
                                         "abstain",
                                         "descriptive_only",
                                         "refused"]},
                    "ratio": {"type": ["number", "null"]},
                    "bounds": {"type": "array",
                               "items": {"type": "number"},
                               "minItems": 2, "maxItems": 2},
                },
                "additionalProperties": True,
            },
            "provenance": {
                "type": "object",
                "required": ["schema_version",
                             "spreadgate_version", "seed",
                             "input_sha256", "config"],
                "properties": {
                    "input_sha256": {"type": "string",
                                     "pattern": "^[0-9a-f]{64}$"},
                    "seed": {"type": ["integer", "null"]},
                },
                "additionalProperties": True,
            },
            "manufacturing_contract": {"type": "object"},
            "complete_picture_panel": {"type": "object"},
            "plot_data": {"type": "object"},
        },
        "additionalProperties": True,
    }


def validate_document(document: dict) -> list:
    """Lightweight structural check, no jsonschema dependency.

    Returns a list of problems (empty when valid): required
    keys, schema version, verdict vocabulary, hash shape, and
    JSON-serialisability without NaN/Infinity.
    """
    problems = []
    if not isinstance(document, dict):
        return ["document: not an object"]
    if document.get("schema_version") != SCHEMA_VERSION:
        problems.append(
            f"schema_version: expected {SCHEMA_VERSION!r}, "
            f"got {document.get('schema_version')!r}")
    vb = document.get("verdict_block")
    if not isinstance(vb, dict) or "verdict" not in vb:
        problems.append("verdict_block.verdict: missing")
    elif vb["verdict"] not in ("accept", "refine", "abstain",
                               "descriptive_only", "refused"):
        problems.append(
            f"verdict_block.verdict: unknown verdict "
            f"{vb['verdict']!r}")
    prov = document.get("provenance")
    if not isinstance(prov, dict):
        problems.append("provenance: missing")
    else:
        for key in ("schema_version", "spreadgate_version",
                    "seed", "input_sha256", "config"):
            if key not in prov:
                problems.append(f"provenance.{key}: missing")
        seed = prov.get("seed")
        if seed is not None and not isinstance(seed, int):
            problems.append(
                "provenance.seed: must be integer or null")
        digest = prov.get("input_sha256", "")
        if not (isinstance(digest, str) and len(digest) == 64
                and all(c in "0123456789abcdef"
                        for c in digest)):
            problems.append(
                "provenance.input_sha256: not a SHA-256 hex "
                "digest")
    try:
        json.dumps(document, allow_nan=False, sort_keys=True)
    except (TypeError, ValueError) as exc:
        problems.append(f"document: not strict JSON ({exc})")
    return problems


def deterministic_json(document: dict) -> str:
    """Sorted-key strict JSON; same document, same bytes."""
    return json.dumps(document, indent=2, sort_keys=True,
                      allow_nan=False)


def plot_data(y_real, y_sim, *, spec_limits=None,
              subgroup_summary=None, n_points: int = 200,
              n_bins: int = 30) -> dict:
    """Arrays for QQ, ECDF and capability/spec plots.

    Two-sample QQ uses named plotting positions: quantiles of
    each side at (i - 0.5)/n_points.  ECDF points are the
    sorted values thinned to at most ``n_points`` per side.
    Capability data is a shared-bin histogram with spec limits.
    Subgroup forest rows pass through from a subgroup summary
    when one exists.
    """
    real = np.sort(np.asarray(y_real, dtype=float))
    real = real[np.isfinite(real)]
    sim = np.sort(np.asarray(y_sim, dtype=float))
    sim = sim[np.isfinite(sim)]
    if len(real) == 0 or len(sim) == 0:
        raise ValueError(
            "y_real/y_sim: need finite values on both sides")
    probs = (np.arange(1, n_points + 1) - 0.5) / n_points

    def ecdf(y):
        if len(y) > n_points:
            idx = np.linspace(0, len(y) - 1,
                              n_points).round().astype(int)
            xs = y[idx]
            ys = (idx + 1) / len(y)
        else:
            xs = y
            ys = (np.arange(1, len(y) + 1)) / len(y)
        return {"x": [float(v) for v in xs],
                "y": [float(v) for v in ys]}

    lo = float(min(real.min(), sim.min()))
    hi = float(max(real.max(), sim.max()))
    if spec_limits is not None:
        for limit in spec_limits:
            if limit is not None:
                lo, hi = min(lo, float(limit)), \
                    max(hi, float(limit))
    edges = np.linspace(lo, hi, n_bins + 1) if hi > lo \
        else np.array([lo - 0.5, hi + 0.5])
    hist_r, _ = np.histogram(real, bins=edges)
    hist_s, _ = np.histogram(sim, bins=edges)
    data = {
        "qq": {
            "probabilities": [float(p) for p in probs],
            "real_quantiles": [float(v) for v in
                               np.quantile(real, probs)],
            "sim_quantiles": [float(v) for v in
                              np.quantile(sim, probs)],
            "plotting_positions": "(i - 0.5) / n_points",
        },
        "ecdf": {"real": ecdf(real), "sim": ecdf(sim)},
        "capability_histogram": {
            "bin_edges": [float(v) for v in edges],
            "real_counts": [int(v) for v in hist_r],
            "sim_counts": [int(v) for v in hist_s],
            "spec_limits": (list(spec_limits)
                            if spec_limits is not None
                            else None),
        },
    }
    if subgroup_summary is not None:
        data["subgroup_forest"] = [
            {"subgroup": str(row.get("subgroup",
                                     row.get("name", ""))),
             "verdict": row.get("verdict"),
             "ratio": row.get("ratio"),
             "ci90_ratio": row.get("ci90_ratio")}
            for row in subgroup_summary]
    return data
