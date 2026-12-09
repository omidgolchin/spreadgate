"""Count-matrix bootstrap for the planner's simulated gate read.

(a) Bootstrap-level equivalence: for identical resample
index matrices, the count-matrix computation
(_counts_from_idx + _tau2_se_from_counts) agrees with the
gather path (means[idx] / noise[idx], var ddof=1 minus mean
noise, and the shipped _if_se_tau2) to max relative error
< 1e-9, with an absolute tolerance of 1e-10 where the
reference is ~0 (asserted as |fast - ref| <= 1e-10 +
1e-9 * |ref| elementwise).

(b) Read-level equivalence: identical resamples give
identical verdicts -- _gate_read_frames run with a gather
boot_fn and with a counts boot_fn fed the SAME precomputed
index matrices returns identical verdict lists (the
bootstrap quantities behind them agree to < 1e-9 relative,
per (a)).

(c) Smoke: the fast read is what _simulated_decisive uses
by default; it runs, its decisive rate lies in [0, 1], and
it is reproducible under a fixed seed.
"""
import numpy as np

from spreadgate.f1 import _if_se_tau2 as _f1_if_se
from spreadgate.planner import (
    _GATE_N_BOOT,
    _counts_from_idx,
    _gate_read_frames,
    _gen_frames,
    _if_se_tau2,
    _simulated_decisive,
    _tau2_se_from_counts,
)

# planner re-exports F1's SE through its own import; both
# names must be the same function.
assert _if_se_tau2 is _f1_if_se


def _assert_close(fast, ref):
    err = np.abs(fast - ref)
    tol = 1e-10 + 1e-9 * np.abs(ref)
    assert np.all(err <= tol), (
        f"max err {err.max():.3e} exceeds 1e-10 + 1e-9*|ref|")


def test_bootstrap_counts_equivalent_to_gather():
    cases = [
        (30, 1.0, 1.0, 5),
        (100, 0.5, 2.0, 4),
        (200, 2.0, 0.5, 10),
        (50, 0.1, 3.0, 3),
        (80, 1.0, 0.0, 5),
    ]
    n_boot = 300
    for n, tau2, sigma2, R in cases:
        for seed in (11, 23, 97):
            rng = np.random.default_rng(seed * 1000 + n)
            means, noise = _gen_frames(rng, 1, n, R, tau2,
                                       sigma2)
            idx = rng.integers(0, n, size=(n_boot, n))
            mb = means[0][idx]
            qb = noise[0][idx]
            tau_ref = np.var(mb, axis=1, ddof=1) \
                - qb.mean(axis=1)
            se_ref = _if_se_tau2(mb, qb, tau_ref)
            counts = _counts_from_idx(idx, n)
            assert counts.dtype == np.float64
            assert counts.shape == (n_boot, n)
            assert np.all(counts.sum(axis=1) == n)
            means_rep = np.repeat(means, n_boot, axis=0)
            noise_rep = np.repeat(noise, n_boot, axis=0)
            tau_fast, se_fast = _tau2_se_from_counts(
                counts, means_rep, noise_rep)
            _assert_close(tau_fast, tau_ref)
            _assert_close(se_fast, se_ref)


def _gather_boot(idx_queue):
    def boot_fn(rng, means, noise, n_boot):
        idx = idx_queue.pop(0)
        c, n = means.shape
        assert idx.shape == (c * n_boot, n)
        rows = np.repeat(np.arange(c), n_boot)
        mb = means[rows[:, None], idx]
        qb = noise[rows[:, None], idx]
        tau2_b = np.var(mb, axis=1, ddof=1) - qb.mean(axis=1)
        se_b = _if_se_tau2(mb, qb, tau2_b)
        return tau2_b.reshape(c, n_boot), se_b.reshape(c,
                                                      n_boot)
    return boot_fn


def _counts_boot(idx_queue):
    def boot_fn(rng, means, noise, n_boot):
        idx = idx_queue.pop(0)
        c, n = means.shape
        assert idx.shape == (c * n_boot, n)
        counts = _counts_from_idx(idx, n)
        means_rep = np.repeat(means, n_boot, axis=0)
        noise_rep = np.repeat(noise, n_boot, axis=0)
        tau2_b, se_b = _tau2_se_from_counts(counts, means_rep,
                                            noise_rep)
        return tau2_b.reshape(c, n_boot), se_b.reshape(c,
                                                      n_boot)
    return boot_fn


def test_gate_read_identical_verdicts_for_identical_resamples():
    c, n, R = 60, 200, 5
    rng = np.random.default_rng(20261208)
    frames = {
        "real": _gen_frames(rng, c, n, R, 1.0, 1.0),
        "sim": _gen_frames(rng, c, n, R, 0.9, 1.0),
    }
    # One idx matrix per boot_fn call, in call order
    # ("real" first, then "sim"), shared by both runs.
    idx_rng = np.random.default_rng(555)
    idx_list = [idx_rng.integers(0, n,
                                 size=(c * _GATE_N_BOOT, n))
                for _ in range(2)]
    gather_verdicts = _gate_read_frames(
        frames, R, np.random.default_rng(0),
        boot_fn=_gather_boot(list(idx_list)))
    counts_verdicts = _gate_read_frames(
        frames, R, np.random.default_rng(0),
        boot_fn=_counts_boot(list(idx_list)))
    assert len(gather_verdicts) == c
    assert counts_verdicts == gather_verdicts


def test_simulated_decisive_fast_smoke_reproducible():
    gen = {"real": (1.0, 1.0), "sim": (0.9, 1.0)}
    a = _simulated_decisive(np.random.default_rng(2024),
                            100, 4, gen, 20)
    b = _simulated_decisive(np.random.default_rng(2024),
                            100, 4, gen, 20)
    assert 0.0 <= a["decisive"] <= 1.0
    assert a["n_simulated"] == 20
    # Identical seeds give identical verdict counts (the
    # returned proportions and MC SE are count-derived).
    assert a == b
