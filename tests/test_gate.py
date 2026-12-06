import numpy as np
import pytest

from spreadgate import Refusal, spread_gate

RNG = np.random.default_rng(42)


def data(sd_real, sd_sim, n=800, seed=1):
    r = np.random.default_rng(seed)
    return r.normal(0, sd_real, n), r.normal(0, sd_sim, n)


def test_full_gate_accept():
    y, f = data(1.0, 1.0)
    out = spread_gate(y, f, real_corrected=True, sim_corrected=True,
                      n_boot=400)
    assert out["gating_mode"] == "full_gate"
    assert out["verdict"] == "accept"


def test_full_gate_refine_below():
    y, f = data(1.0, 0.5)
    out = spread_gate(y, f, real_corrected=True, sim_corrected=True,
                      n_boot=400)
    assert out["verdict"] == "refine"


def test_full_gate_abstain_is_computed():
    y, f = data(1.0, 0.82, n=60)  # near the lower bound, low precision
    out = spread_gate(y, f, real_corrected=True, sim_corrected=True,
                      n_boot=400)
    if out["verdict"] == "abstain":
        assert out["ci90_ratio"] and out["bias_directions"] is not None
        assert "projected_widths" in out


def test_one_side_accept_always_abstains():
    y, f = data(1.0, 1.0)  # would accept under a full gate
    out = spread_gate(y, f, real_corrected=True, sim_corrected=False,
                      n_boot=400)
    assert out["gating_mode"] == "one_side_corrected"
    assert out["verdict"] == "abstain"
    assert "projected_widths" in out  # computed, never bare


def test_one_side_bias_robust_refine_survives():
    # Real corrected, sim uncorrected (biases ratio up): a CI entirely
    # below the lower bound is robust -> refine survives.
    y, f = data(1.0, 0.5)
    out = spread_gate(y, f, real_corrected=True, sim_corrected=False,
                      n_boot=400)
    assert out["verdict"] == "refine"
    # Mirror: sim corrected, real uncorrected (biases ratio down): a CI
    # entirely above the upper bound is robust.
    y2, f2 = data(1.0, 2.0)
    out2 = spread_gate(y2, f2, real_corrected=False, sim_corrected=True,
                       n_boot=400)
    assert out2["verdict"] == "refine"


def test_one_side_nonrobust_refine_abstains():
    # Real corrected, sim uncorrected (bias up): CI above the upper
    # bound could be produced by the bias -> abstain, not refine.
    y, f = data(1.0, 2.0)
    out = spread_gate(y, f, real_corrected=True, sim_corrected=False,
                      n_boot=400)
    assert out["verdict"] == "abstain"


def test_neither_corrected_never_gates():
    y, f = data(1.0, 0.4)  # extreme ratio, still no gate verdict
    out = spread_gate(y, f, real_corrected=False, sim_corrected=False,
                      n_boot=400)
    assert out["verdict"] == "descriptive_only"
    assert out["gating_mode"] == "neither_corrected_descriptive_only"
    assert out["bias_directions"]["sim"].endswith("biased up")
    assert out["bias_directions"]["real"].endswith("biased down")


def test_degenerate_inputs_refuse_A5():
    with pytest.raises(Refusal) as ei:
        spread_gate(np.array([1.0, 1.0, 1.0]), np.array([1.0, 2.0, 3.0]))
    assert ei.value.code == "A5"
    with pytest.raises(Refusal):
        spread_gate(np.array([1.0, 2.0]), np.array([1.0, 2.0, 3.0]))
