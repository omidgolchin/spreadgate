# Recovery suite — results

Reproduce: `python run_recovery.py --M 1000 --boot 1000 --f3
--write` (writes `results.json`). The user-facing summary of
these results is `../../VALIDATION.md`. This file is the run
log: what was run, what passed, what was cut, and the method
notes behind the shipped choices.

## v0.1.0 run (M = 1000, bootstrap 1000, nominal 90%)

Pass standard: coverage in [88%, 92%] where intervals ship, and
a wrong-decisive rate ≤ 2% for truths at a standard distance
from the bounds. Near-bound truths (0.78, 1.30) are read
against the 5% nominal TOST size instead — see VALIDATION.md.

| regime | produced | refused | coverage | wrong-decisive | outcome |
|---|---|---|---|---|---|
| balanced_normal | 1000 | 0 | 88.2 | 1.1% | PASS |
| unbalanced_heteroscedastic | 923 | 77 | 90.4 | 0.5% | PARTIAL CUT — coverage passes; refusal 7.7% > 5% standard |
| bounded_outcome_mean_shift | 1000 | 0 | 90.0 | 0.0% | PASS |
| many_units_n500 | 1000 | 0 | 90.1 | 0.8% | PASS |
| seed_share_zero | 1000 | 0 | 90.2 | 0.0% | PASS |
| boundary_large_n | 989 | 11 | 88.1 | 1.1% | PASS (new in v0.1.0) |
| boundary_moderate_n | 42 | 958 | 90.5 of produced | 0.0% | CUT at this n (new in v0.1.0) |
| near_bound_low_078 | 1000 | 0 | 89.8 | 3.0% | within the 5% near-bound bar (new) |
| near_bound_low_078_n500 | 1000 | 0 | 89.6 | 1.6% | within the 5% near-bound bar (new) |
| near_bound_high_130 | 1000 | 0 | 89.8 | 1.8% | within the 5% near-bound bar (new) |
| paired_units_percentile | 1000 | 0 | 89.7 | 1.6% | PASS |
| reference_summary_percentile | 1000 | 0 | 87.7 | 0.0% | MARGINAL FAIL — mode labelled not coverage-validated |
| crossed_seeds | 1000 | 0 | 96.2 diagnostic | 0.0% | CUT as a gate (A4 abstains 1000/1000) |
| few_units_n20 | 983 | 17 | 90.1 | 0.0% decisive | gate never decisive (A10) |
| tau2_near_zero | 0 | 1000 | — | 0.0% | CUT (A1) |
| r2_at_high_seed_share | 0 | 1000 | — | — | CUT (A1) |
| likert_ceiling_piled | 0 | 1000 | — | — | CUT (A7) |
| heavy_tailed | 1000 | 0 | 82.3 | 0.1% | CUT (A9 abstains 913/1000) |
| cluster_correlated_units | 1000 | 0 | 72.4 | 1.0% | SCOPE EXCLUSION |

Audit runs (all cuts disabled, M = 1000): boundary_moderate_n
coverage 83.8%, wrong-decisive 5.5% — the precision-based
boundary refusal is what stands between that regime and a
shipped interval. boundary_large_n audit coverage 87.3%,
wrong-decisive 1.5% (shipped rule: 88.1% produced, 1.1%
refused). tau2_near_zero audit: 91.3% among produced, 82.3%
counting refusals as misses.

### What changed in v0.1.0

- The boundary rule is precision-based. The old rule refused
  every dataset whose corrected τ̂² sat at or below its
  seed-noise floor, at any n. The new rule refuses only when
  the boundary is unresolved — bootstrap truncation fraction
  > 2% or relative SE of τ̂² > 0.20. At n = 1000 (both sides
  below the floor, R = 3) 98.9% of datasets now ship at 88.1%
  coverage; at n = 300 the same design is refused 95.8% of the
  time, and its audit coverage (83.8%) shows why.
- Near-bound regimes added at truths 0.78 and 1.30 (n = 200,
  R = 5; 0.78 also at n = 500): false accepts 3.0%, 1.6%,
  1.8%. These exceed the 2% standard-distance bar at n = 200
  and are within the 5% nominal size — the two bars and which
  applies are stated in VALIDATION.md.
- All pre-existing regimes re-run against the fixed code;
  every previously reported number reproduced (balanced 88.2,
  bounded 90.0, many_units 90.1, seed_share_zero 90.2, paired
  percentile 89.7, reference-summary 87.7, heavy-tailed 82.3,
  cluster 72.4; the three full cuts still refuse 1000/1000).

## F3 interval validation (M = 500, paired n = 300, true Var(y) = 1.25)

| construction | coverage at n = 100 | coverage at n = 50 |
|---|---|---|
| outer unit bootstrap of the bias-corrected curve point | 87.8% | 89.8% |
| nested unit bootstrap of the median-of-repeats statistic | 86.0% | 86.2% |
| interval for the median across curve repeats (original) | 43.5% (M = 200) | — |

No construction passes in both regimes, so F3 ships point
estimates and repeat precision only; the interval field is
null. The v0.1.0 estimator changes (bias correction; tuning
variance with the calibration/full cross term; single-draw
curve statistic) are validated by the fast tests in
`tests/test_f3.py`, including a known-truth bias check.

## Method notes (shipped choices and why)

- **Interior interval: bootstrap-t, not BCa.** BCa measured
  86.1% in the balanced regime (M = 1000) and was replaced
  under the suite-gating rule; the bootstrap-t measures 88.2%
  there. "Interior" requires ≥ 100 units on the smaller side,
  truncation ≤ 2% on both corrected sides, and a non-boundary
  unit count; otherwise the labelled percentile interval is
  used.
- **Small samples use the percentile interval too.** At
  n = 100 with boot = 250 the percentile path measured 87.1%;
  small-sample gating is separately absorbed by the A10
  abstention below 50 units.
- **Crossed seeds use a two-way (unit × seed) bootstrap** for
  the reported diagnostic interval, and the gate abstains (A4)
  whenever the shared seed component is material.
- **Reference-summary mode** (real side given as a published SD
  and n) uses the percentile interval and is labelled not
  coverage-validated (87.7%).
- **Heavy tails:** a kurtosis screen did not restore the band
  for any threshold tried; the regime stays cut and the A9
  abstention is the shipped behaviour.
- **Cluster-correlated units** cannot be detected from the
  input schema (the DGP's cluster column is simply absent), so
  this is a documented scope exclusion, not a cut the code can
  make.
