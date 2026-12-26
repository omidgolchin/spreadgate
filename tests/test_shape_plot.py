import numpy as np
import pandas as pd
import pytest
from scipy import stats

import spreadgate as sg
from spreadgate.shape import shape_complements


def test_shape_matches_scipy_on_mean_centred_values():
    rng = np.random.default_rng(3)
    real = rng.normal(5.0, 1.0, 300)
    sim = rng.normal(9.0, 0.7, 280)  # mean shift must not count
    out = shape_complements(real, sim)
    assert out["wasserstein"] == pytest.approx(
        stats.wasserstein_distance(real - real.mean(),
                                   sim - sim.mean()))
    assert out["energy"] == pytest.approx(
        stats.energy_distance(real - real.mean(),
                              sim - sim.mean()))
    assert out["mean_centred"] is True
    assert "not a gate" in out["note"]


def test_shape_in_verdict_block_descriptive_only():
    rng = np.random.default_rng(0)
    rows = [(u, s, rng.normal(0, sd)) for u in range(200)
            for s, sd in (("real", 1.0), ("sim", 0.75))]
    df = pd.DataFrame(rows, columns=["unit_id", "source", "value"])
    rep = sg.build_report(df, run_curve=False)
    shape = rep["verdict_block"]["shape_complements"]
    assert shape["wasserstein"] > 0
    assert "shape complements (descriptive only" in \
        sg.render_markdown(rep)


def test_plot_verdict_renders_bytes(tmp_path):
    pytest.importorskip("matplotlib")
    df = sg.datasets.load_example("replicates")
    rep = sg.report(df, mode="replicates",
                    replicate_scope="seed_only")
    fig = sg.plot_verdict(rep, title="example")
    out = tmp_path / "verdict.png"
    fig.savefig(out)
    assert out.stat().st_size > 1000
    texts = [t.get_text() for t in fig.axes[0].texts]
    assert any("verdict: abstain" in t for t in texts)
    assert any("equivalence band" in t for t in texts)


def test_plot_missing_matplotlib_clear_error(monkeypatch):
    import builtins
    real_import = builtins.__import__

    def fake(name, *args, **kwargs):
        if name == "matplotlib":
            raise ImportError("no matplotlib")
        return real_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", fake)
    with pytest.raises(sg.Refusal) as exc:
        sg.plot_verdict({"verdict_block": {"bounds": [0.8, 1.25],
                                           "verdict": "abstain",
                                           "ratio": None}})
    assert "spreadgate[plot]" in exc.value.reason
