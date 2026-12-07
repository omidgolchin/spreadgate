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
| mixed_r_normal (noise SD 1.0) | 0.85 | 822 | 178 (17.8%) | 90.5% (1.0) | 0.6% (0.2) | coverage-validated — in band; A1 refusal rate disclosed |
| mixed_r_high_noise (noise SD 1.5) | 0.85 | 6 | 994 (99.4%) | too few produced to measure | 0.0% | cut — the boundary rule refuses (A1); mixed-R designs at this noise level get a refusal, not an answer |

## Study planner validation (v0.2.0, M = 1000)

Design and bars written into the suite RESULTS.md before the
run. Per population: one pilot (n = 200 per side) from a
known-component population, `plan_study` at its defaults, then
1000 fresh studies simulated at the recommended design and read
with the shipped F1 gate. Bars fixed in advance: realised
decisive rate within 0.06 of the projected probability;
realised mean CI width within 12% of the projected width.

| population | pilot ratio (true) | design | projected decisive | realised decisive (±MC SE) | projected width | realised width | outcome |
|---|---|---|---|---|---|---|---|
| planner_balanced_borderline (ratio 0.90, sigma 1.0) | 0.913 (0.90) | n = 400, R = 10 | 0.800 | 0.679 (0.015) | 0.174 | 0.183 | widths pass; decisive FAIL |
| planner_high_seed_share (ratio 1.10, sigma 2.0) | 1.011 (1.10) | n = 300, R = 20 | 0.811 | 0.572 (0.016) | 0.247 | 0.225 | widths pass; decisive FAIL |

The width projections are validated: within 5–9% of the
realised mean bootstrap width in both regimes. The decisive
probabilities are **optimistic in both regimes** (shortfalls
of 0.12 and 0.24 against the 0.06 bar): the projection centres
at the pilot's estimated ratio — one pilot read 1.011 against
a true 1.10 — and the shipped bootstrap-t interval is somewhat
wider in decisive terms than the normal approximation at the
same width. Per the pre-written rule the approximation was not
re-tuned; the planner is labelled accordingly in the README
and in its own output: treat projected decisive probabilities
as upper bounds. Full record: tests/recovery/RESULTS.md and
planner_validation_results.json.

## Study planner fix validation (v0.2.1, M = 1000)

Design, the conservative level (80% one-sided) and bars were
written into the suite RESULTS.md and committed on their own
before any fix code or run (bars commit d0a4101; results in a
later commit). Four regimes, one pilot each: the two v0.2.0
populations, a mixed-R pilot (half R = 1, half R = 5, noise
SD 1.0), and a small-pilot regime engineered so ordinary
pilot sampling error moves the read by about as much as the
case that broke v0.2.0 (pilot n = 100, true ratio 1.15; the
drawn pilot read 1.424, an offset of 0.214 in log, about 1.4
pilot SEs). Bars fixed in advance: realised decisive rate at
the recommended design at least 0.75 (target − 5 points);
width within 12%; a pre-committed fallback removing the
recommendation if the decisive bar failed in any regime with
one.

| regime | pilot ratio (true) | conservative ratio | recommended design | projected decisive (point-based) | projected decisive (conservative, ± MC SE) | realised decisive (± MC SE) | outcome |
|---|---|---|---|---|---|---|---|
| balanced borderline | 0.932 (0.90) | 0.863 | none — grid exhausted | — | — | — | no recommendation |
| high seed share | 1.224 (1.10) | 1.353 | none — grid exhausted | — | — | — | no recommendation |
| mixed-R pilot | 0.829 (0.90) | 0.732 | n = 1200, R = 8 | 0.227 | 0.870 (0.024) | 0.978 (0.005) | decisive bar PASS; width bar FAIL |
| pilot ratio off | 1.424 (1.15) | 1.256 | none — grid exhausted | — | — | — | no recommendation |

The decisive bar passed in the only regime with a
recommendation (realised 0.978 against the 0.75 bar; the
planner's conservative projection for that design was
0.870), so the recommendation survives and the fallback
does not trigger. The width bar failed in that regime: the
projected width (0.133) overstated the realised mean width
(0.108) by 18.4% — outside the 12% bar, in the conservative
direction. Widths therefore stand as: validated from
uniform-R pilots (the v0.2.0 regimes), conservative from a
mixed-R pilot by the amount measured here. The three
no-recommendation regimes are reported as outcomes, not
smoothed over: from pilots of 100–200 units per side, the
conservative simulated projection often cannot promise a
decisive verdict at the 0.80 target anywhere in the default
grid, and the planner declines rather than pricing a design
off the pilot's point read. Full record:
tests/recovery/RESULTS.md and
planner_validation_results_v021.json.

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
