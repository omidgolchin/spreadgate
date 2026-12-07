# Validation

What spreadgate claims, and the Monte Carlo evidence for each
claim. Everything below comes from the v0.1.1 confirmatory
recovery run (`tests/recovery/run_recovery.py`, M = 1000,
bootstrap 1000; machine-readable results in
`tests/recovery/results.json`, run log in
`tests/recovery/RESULTS.md`). This file is rewritten from
that run only. A claim whose regime misses its bar is cut —
the package refuses or abstains there — never shipped with a
weakened interval.

## The run

The v0.1.0 cut-offs were frozen before this run and were not
re-tuned on it: boundary truncation fraction 2%, relative SE
of tau2 0.20, heavy-tail kurtosis 2, interior-regime
n >= 100, gate floor 100 units. Fresh base seeds (the
20270101 series; the series that tuned the cut-offs was not
reused), with separate random streams for data generation and
the package bootstrap (`SeedSequence(base + m).spawn(2)` per
replication). Every rate is reported with its Monte Carlo SE,
sqrt(p(1-p)/M) (coverage uses the produced count as its
denominator). Any regime within one MC SE of a band edge was
re-run once at M = 4000; both runs are reported. A regime
with fewer than 100 produced intervals reports "too few
produced to measure" instead of a coverage figure.

Note: every non-`seed_only` replicate scope refuses (A8) in
this version — the seed+<dimension> path is not validated;
declare `seed_only` within a single configuration, or run
each configuration separately. The suite was run with
`seed_only` throughout.

## The bars

- **Interval coverage.** Nominal 90%; a regime passes if its
  measured coverage lands in [88%, 92%].
- **Wrong-decisive verdicts.** For truths at a standard
  distance from the equivalence bounds, at most 2%.
- **Refusal rate.** At most 5% in regimes where the gate is
  meant to decide.
- **Near-bound and at-bound truths are judged against the
  nominal size.** False accepts at true ratios 0.78, 1.30
  (near-bound) and exactly 0.80, 1.25 (at-bound) are read
  against the 5% nominal TOST size, not the 2% bar.

## F1 recovery suite (confirmatory, M = 1000)

| regime | truth | produced | refused | coverage (±MC SE) | wrong-decisive (±SE) | outcome |
|---|---|---|---|---|---|---|
| balanced_normal | 0.85 | 1000 | 0 | 88.5% (1.0) | 1.5% (0.4) | pass |
| bounded_outcome_mean_shift | 0.66 | 1000 | 0 | 89.6% (1.0) | 0.0% | pass — the one clipped design in the validated domain |
| many_units_n500 | 0.85 | 1000 | 0 | 89.7% (1.0) | 0.4% (0.2) | pass |
| seed_share_zero | 0.85 | 1000 | 0 | 89.4% (1.0) | 0.5% (0.2) | pass |
| boundary_large_n | 0.85 | 997 | 3 | 90.4% (0.9) | 0.5% (0.2) | pass |
| boundary_n600_r4 | 0.85 | 995 | 5 | 89.2% (1.0) | 1.0% (0.3) | pass — boundary design at a new size (n = 600, R = 4) |
| paired_units_percentile | 0.85 | 1000 | 0 | 90.7% (0.9) | 0.9% (0.3) | pass (percentile path) |
| reference_summary_percentile | 0.85 | 1000 | 0 | 89.6% (1.0) | 0.0% | in band in this run — the mode's shipped output still carries its "not coverage-validated" label from the earlier marginal result; that label is unchanged in this version |
| unbalanced_heteroscedastic | 0.85 | 932 | 68 (6.8%) | 90.9% (0.9) | 0.7% (0.3) | partial cut — coverage passes; refusal above the 5% standard, disclosed |
| unbalanced_n150 | 0.85 | 908 | 92 (9.2%) | 91.4% (0.9) | 0.6% (0.2) | partial cut — same pattern at n = 150 |
| near_bound_low_078 | 0.78 | 1000 | 0 | 88.1% (1.0) | 2.9% false accepts (0.5) | within the 5% near-bound bar |
| near_bound_low_078_n500 | 0.78 | 1000 | 0 | 89.9% (1.0) | 1.6% false accepts (0.4) | within the 5% near-bound bar |
| near_bound_high_130 | 1.30 | 1000 | 0 | 89.1% (1.0) | 1.8% false accepts (0.4) | within the 5% near-bound bar |
| at_bound_low_080 | 0.80 | 1000 | 0 | 87.4% (1.0) | accept rate 6.2% (0.8) | read against the 5% TOST size |
| at_bound_high_125 | 1.25 | 1000 | 0 | 90.5% (0.9) | accept rate 3.9% (0.6) | read against the 5% TOST size |
| lognormal_unit_effects | 0.85 | 1000 | 0 | 87.0% (1.1) | 0.0% | skewed outcomes usually abstain: A9 on 744/1000; coverage in band at M = 4000 (below) |
| units_n60 | 0.85 | 1000 | 0 | 90.4% (0.9) | 0.0% | gate abstains A10 on 979/1000 — evidence for the 100-unit floor |
| units_n80 | 0.85 | 1000 | 0 | 87.4% (1.0) | 0.0% | gate abstains A10 on 983/1000 — evidence for the floor |
| few_units_n20 | 0.90 | 985 | 15 | 89.0% (1.0) | 0.0% | gate never decides below 100 units |
| crossed_seeds | 0.75 | 1000 | 0 | 96.0% (0.6), diagnostic | 0.0% | cut as a gate — A4 abstains 1000/1000 |
| heavy_tailed | 0.85 | 1000 | 0 | 83.0% (1.2) | 0.2% (0.1) | cut — A9 abstains 921/1000 |
| cluster_correlated_units | 0.94 | 1000 | 0 | 72.8% (1.4) | 0.6% (0.2) | scope exclusion — units must be independent; undetectable from the input schema |
| boundary_moderate_n | 0.85 | 43 | 957 | too few produced to measure | 0.0% | cut at this n — the precision rule refuses |
| r2_at_high_seed_share | 0.86 | 0 | 1000 | too few produced to measure | — | cut (A1) |
| tau2_near_zero | 0.17 | 0 | 1000 | too few produced to measure | — | cut (A1) |
| likert_ceiling_piled | 0.76 | 0 | 1000 | too few produced to measure | — | cut (A7) |

### M = 4000 re-runs (regimes within one MC SE of a band edge)

| regime | coverage (±SE) | wrong-decisive / accept rate (±SE) | reading |
|---|---|---|---|
| balanced_normal | 89.2% (0.5) | 1.2% (0.2) | in band |
| at_bound_low_080 | 89.4% (0.5) | accept rate 5.1% (0.3) | at the 5% TOST size |
| near_bound_low_078 | 89.0% (0.5) | 2.5% false accepts (0.3) | within the 5% near-bound bar |
| near_bound_high_130 | 89.6% (0.5) | 1.8% false accepts (0.2) | within the 5% near-bound bar |
| lognormal_unit_effects | 88.1% (0.5) | 0.5% (0.1) | in band; A9 abstains 2944/4000 |
| units_n80 | 87.9% (0.5) | 0.0% | interval coverage just below band; the gate abstains A10 regardless (3951/4000) |
| unbalanced_n150 | 90.6% (0.5) | 0.5% (0.1) | refusal 9.2% (0.5): partial cut stands |

### Mixed-R regimes (v0.1.2, M = 1000)

Designs written into the suite RESULTS.md before the run:
200 units per side, half the units R = 1 (the pooled
imputation path), half R = 5; true ratio 0.85; fresh seeds,
split data/bootstrap streams.

| regime | truth | produced | refused | coverage (±MC SE) | wrong-decisive (±SE) | outcome |
|---|---|---|---|---|---|---|
| mixed_r_normal (noise SD 1.0) | 0.85 | 822 | 178 (17.8%) | 90.5% (1.0) | 0.6% (0.2) | partial cut — coverage passes (in band, wrong-decisive under the bar); refusal 17.8% is above the suite's 5% standard |
| mixed_r_high_noise (noise SD 1.5) | 0.85 | 6 | 994 (99.4%) | too few produced to measure | 0.0% | cut — the boundary rule refuses (A1); mixed-R designs at this noise level get a refusal, not an answer |

## F3 interval validation

Spec, written before the runs: the interval is a PPI-style
Wald interval at the user's actual calibration size n —
rectified variance ± 1.645 · sqrt(V_cal/n + V_full/N +
2·cross/N) from the rectified variance's influence-function
pieces. Target = the true Var(y); fresh population draws per
replication (not subsamples of one fixed sample); n = 50,
100, 300 with N = 1000; M = 2000; band [88%, 92%]; the
interval ships only if all three regimes land in band.

| construction | n = 50 | n = 100 | n = 300 | shipped? |
|---|---|---|---|---|
| Wald, single-fit tuning | 84.1% (0.8) | 88.0% (0.7) | 89.3% (0.7) | no — n = 50 below band |
| Wald, cross-fitted tuning (tune on one half, estimate on the other) | 85.7% (0.8) | 88.6% (0.7) | 88.9% (0.7) | **no** — n = 50 still below band |

Cross-fitting improved every regime but did not bring
n = 50 into the band, so F3 intervals remain **withheld**:
F3 reports point estimates only, its interval field is null,
and the candidate interval is labelled
`candidate_pending_validation` wherever it appears. The
earlier outer-bootstrap construction was not re-validated:
it covered the mean over subsamples of one fixed sample, a
quantity no user computes. Curve points are labelled as that
average; repeat precision is finite-population corrected
(divided by sqrt(1 − n/N)) and labelled as such.
