import numpy as np
import pandas as pd
import pytest

import spreadgate as sg


def _frame(groups, seed=11):
    """groups: {name: (n_units, real_sd, sim_mean, sim_sd)}."""
    rng = np.random.default_rng(seed)
    rows = []
    for name, (n, real_sd, sim_mean, sim_sd) in groups.items():
        for u in range(n):
            real_effect = rng.normal(0, real_sd)
            sim_effect = rng.normal(sim_mean, sim_sd)
            for r in range(5):
                rows.append((f"{name}{u}", "real", r,
                             real_effect + rng.normal(0, 0.5),
                             name))
                rows.append((f"{name}{u}", "sim", r,
                             sim_effect + rng.normal(0, 0.5),
                             name))
    return pd.DataFrame(
        rows, columns=["unit_id", "source", "replicate",
                       "value", "segment"])


def test_pooled_accept_subgroups_refine():
    # Between-group mean separation compensates within-group
    # compression: pooled ratio near 1, each subgroup ~0.6.
    df = _frame({"A": (300, 1.0, -0.8, 0.6),
                 "B": (300, 1.0, 0.8, 0.6)})
    rep = sg.subgroup_report(df, by="segment",
                             replicate_scope="seed_only")
    assert rep["pooled"]["verdict_block"]["verdict"] == "accept"
    assert [r["verdict"] for r in rep["summary"]] == \
        ["refine", "refine"]
    assert "does not carry to subgroups" in rep["relationship"]
    assert rep["counts"] == {"refine": 2}
    text = sg.render_markdown(rep)
    assert "not simultaneous" in text
    assert "within-group heterogeneity only" in text


def test_small_subgroup_abstains_and_is_shown():
    df = _frame({"big": (300, 1.0, 0.0, 1.0),
                 "small": (40, 1.0, 0.0, 1.0)})
    rep = sg.subgroup_report(df, by="segment",
                             replicate_scope="seed_only")
    small = [r for r in rep["summary"]
             if r["subgroup"] == "small"][0]
    assert small["verdict"] == "abstain"
    assert "100" in small["reason"]
    assert small["n_units"] == {"real": 40, "sim": 40}
    assert rep["n_subgroups"] == 2


def test_missing_subgroup_column_refuses():
    df = _frame({"A": (120, 1.0, 0.0, 1.0)})
    with pytest.raises(sg.Refusal) as exc:
        sg.subgroup_report(df, by="nope",
                           replicate_scope="seed_only")
    assert "nope" in exc.value.reason


def test_missing_labels_refuse():
    df = _frame({"A": (120, 1.0, 0.0, 1.0)})
    df.loc[0, "segment"] = None
    with pytest.raises(sg.Refusal):
        sg.subgroup_report(df, by="segment",
                           replicate_scope="seed_only")


def test_plot_subgroup_rows(tmp_path):
    pytest.importorskip("matplotlib")
    df = _frame({"A": (200, 1.0, -0.8, 0.6),
                 "B": (200, 1.0, 0.8, 0.6)})
    rep = sg.subgroup_report(df, by="segment",
                             replicate_scope="seed_only")
    fig = sg.plot_verdict(rep)
    out = tmp_path / "subgroups.png"
    fig.savefig(out)
    assert out.stat().st_size > 1000
    labels = [t.get_text()
              for t in fig.axes[0].get_yticklabels()]
    assert labels == ["pooled", "A", "B"]


def test_refused_pooled_renders():
    # Likert-style integers refuse (A7); rendering must not crash.
    rng = np.random.default_rng(5)
    rows = []
    for name in ("A", "B"):
        for u in range(150):
            for r in range(5):
                rows.append((f"{name}{u}", "real", r,
                             int(rng.integers(1, 6)), name))
                rows.append((f"{name}{u}", "sim", r,
                             int(rng.integers(1, 6)), name))
    df = pd.DataFrame(
        rows, columns=["unit_id", "source", "replicate",
                       "value", "segment"])
    rep = sg.subgroup_report(df, by="segment",
                             replicate_scope="seed_only")
    text = sg.render_markdown(rep)
    assert "pooled verdict:" in text


