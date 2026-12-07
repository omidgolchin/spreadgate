# Recovery suite — results

Reproduce: `python run_recovery.py --M 1000 --boot 1000
--write` (writes `results.json`). The user-facing summary of
these results is `../../VALIDATION.md`. This file is the run
log: what was run, what passed, what was cut, and the method
notes behind the shipped choices.

## v0.1.1 confirmatory run — regime list frozen BEFORE the run

Written before any confirmatory replication was run. The
cut-offs are frozen from v0.1.0 and are NOT re-tuned on this
run: boundary truncation fraction 2%, relative SE of tau2
0.20, heavy-tail kurtosis 2, interior-regime n >= 100,
FEW_UNITS_FLOOR = 100. M = 1000, bootstrap 1000, nominal 90%.
Fresh base seeds (20270101 series; the 20261205 series that
tuned the cut-offs is not reused). Separate random streams
for data generation and the package bootstrap:
`np.random.SeedSequence(base + m).spawn(2)` per replication.

Regimes (26): every v0.1.0 regime — crossed_seeds,
bounded_outcome_mean_shift, r2_at_high_seed_share,
tau2_near_zero, balanced_normal, unbalanced_heteroscedastic,
few_units_n20, many_units_n500, heavy_tailed,
seed_share_zero, likert_ceiling_piled,
cluster_correlated_units, paired_units_percentile,
reference_summary_percentile, boundary_large_n,
boundary_moderate_n, near_bound_low_078,
near_bound_low_078_n500, near_bound_high_130 — plus seven
confirmatory additions: at_bound_low_080 (truth exactly
0.80, n = 200, R = 5), at_bound_high_125 (truth exactly
1.25, n = 200, R = 5), units_n60 (truth 0.85; evidence for
the floor), units_n80 (truth 0.85), lognormal_unit_effects
(sigma = 0.5, n = 200, R = 5), boundary_n600_r4 (boundary
design at n = 600, R = 4), unbalanced_n150 (unbalanced
design at n = 150).

Reading rules, fixed in advance: every coverage and rate is
reported with its Monte Carlo SE, sqrt(p(1-p)/M) (coverage
uses the produced count as its denominator). Any regime
within one MC SE of a band edge (coverage 88%/92%, refusal
5%, wrong-decisive 2%) is re-run ONCE at M = 4000 and both
runs are reported. At-bound regimes (0.80, 1.25) and
near-bound regimes are read against the 5% TOST size, not
the 2% bar. A regime with fewer than 100 produced intervals
reports "too few produced to measure" instead of a coverage
figure. The run is reported as it comes out; no threshold
changes follow from it.

RESULTS (M = 1000; every rate with its Monte Carlo SE;
coverage SE uses the produced count as denominator; regimes
with fewer than 100 produced report "too few produced to
measure"):

| regime | produced | refused % (±SE) | coverage % (±SE) | wrong-decisive % (±SE) | reading |
|---|---|---|---|---|---|
| balanced_normal | 1000 | 0.0 (0.0) | 88.5 (1.0) | 1.5 (0.4) | in band |
| bounded_outcome_mean_shift | 1000 | 0.0 (0.0) | 89.6 (1.0) | 0.0 (0.0) | in band |
| many_units_n500 | 1000 | 0.0 (0.0) | 89.7 (1.0) | 0.4 (0.2) | in band |
| seed_share_zero | 1000 | 0.0 (0.0) | 89.4 (1.0) | 0.5 (0.2) | in band |
| boundary_large_n | 997 | 0.3 (0.2) | 90.4 (0.9) | 0.5 (0.2) | in band |
| boundary_n600_r4 (new) | 995 | 0.5 (0.2) | 89.2 (1.0) | 1.0 (0.3) | in band |
| paired_units_percentile | 1000 | 0.0 (0.0) | 90.7 (0.9) | 0.9 (0.3) | in band |
| reference_summary_percentile | 1000 | 0.0 (0.0) | 89.6 (1.0) | 0.0 (0.0) | in band this run (mode still labelled not coverage-validated; see VALIDATION.md) |
| unbalanced_heteroscedastic | 932 | 6.8 (0.8) | 90.9 (0.9) | 0.7 (0.3) | coverage in band; refusal above the 5% standard (partial cut, as before) |
| unbalanced_n150 (new) | 908 | 9.2 (0.9) | 91.4 (0.9) | 0.6 (0.2) | coverage in band; refusal above the 5% standard (partial cut) |
| near_bound_low_078 | 1000 | 0.0 (0.0) | 88.1 (1.0) | 2.9 (0.5) | false accepts read vs the 5% near-bound bar |
| near_bound_low_078_n500 | 1000 | 0.0 (0.0) | 89.9 (1.0) | 1.6 (0.4) | within the 5% near-bound bar |
| near_bound_high_130 | 1000 | 0.0 (0.0) | 89.1 (1.0) | 1.8 (0.4) | within the 5% near-bound bar |
| at_bound_low_080 (new) | 1000 | 0.0 (0.0) | 87.4 (1.0) | — | accept rate 6.2 (0.8) vs the 5% TOST size |
| at_bound_high_125 (new) | 1000 | 0.0 (0.0) | 90.5 (0.9) | — | accept rate 3.9 (0.6) vs the 5% TOST size |
| lognormal_unit_effects (new) | 1000 | 0.0 (0.0) | 87.0 (1.1) | 0.0 (0.0) | A9 abstains 744/1000; coverage below band at M = 1000, in band at M = 4000 (below) |
| units_n60 (new) | 1000 | 0.0 (0.0) | 90.4 (0.9) | 0.0 (0.0) | gate abstains A10 979/1000 (floor evidence) |
| units_n80 (new) | 1000 | 0.0 (0.0) | 87.4 (1.0) | 0.0 (0.0) | gate abstains A10 983/1000 (floor evidence) |
| few_units_n20 | 985 | 1.5 (0.4) | 89.0 (1.0) | 0.0 (0.0) | gate abstains (A10/A4/A9) |
| crossed_seeds | 1000 | 0.0 (0.0) | 96.0 (0.6) diagnostic | 0.0 (0.0) | CUT as a gate: A4 abstains 1000/1000 |
| heavy_tailed | 1000 | 0.0 (0.0) | 83.0 (1.2) | 0.2 (0.1) | CUT: A9 abstains 921/1000 |
| cluster_correlated_units | 1000 | 0.0 (0.0) | 72.8 (1.4) | 0.6 (0.2) | scope exclusion (units must be independent) |
| boundary_moderate_n | 43 | 95.7 (0.6) | too few produced to measure | 0.0 (0.0) | CUT at this n (precision rule refuses) |
| r2_at_high_seed_share | 0 | 100.0 (0.0) | too few produced to measure | 0.0 (0.0) | CUT (refused 1000/1000) |
| tau2_near_zero | 0 | 100.0 (0.0) | too few produced to measure | 0.0 (0.0) | CUT (refused 1000/1000) |
| likert_ceiling_piled | 0 | 100.0 (0.0) | too few produced to measure | 0.0 (0.0) | CUT (refused A7 1000/1000) |

M = 4000 re-runs (the seven regimes within one MC SE of a
band edge at M = 1000; same streams extended):

| regime | coverage % (±SE) | wrong-decisive % (±SE) | other |
|---|---|---|---|
| balanced_normal | 89.2 (0.5) | 1.2 (0.2) | in band |
| at_bound_low_080 | 89.4 (0.5) | — | accept rate 5.1 (0.3) vs the 5% TOST size |
| near_bound_low_078 | 89.0 (0.5) | 2.5 (0.3) | false accepts within the 5% near-bound bar |
| near_bound_high_130 | 89.6 (0.5) | 1.8 (0.2) | within the 5% near-bound bar |
| lognormal_unit_effects | 88.1 (0.5) | 0.5 (0.1) | in band; A9 abstains 2944/4000 |
| units_n80 | 87.9 (0.5) | 0.0 (0.0) | interval coverage just below band; the gate abstains A10 regardless (3951/4000) |
| unbalanced_n150 | 90.6 (0.5) | 0.5 (0.1) | refusal 9.2 (0.5): partial cut stands |

Run note: the first shard processes were killed by a runtime
restart after ~72 minutes; per-regime results already written
survived, and the remaining regimes were re-run to completion.
No cut-off was changed at any point.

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

## v0.1.2 mixed-R regimes — design and bars frozen BEFORE the run

Written before any mixed-R replication was run. Motivation:
the pooled-variance imputation for R = 1 cells (merged in
PR #2, after the v0.1.1 confirmatory run) has never been
coverage-validated — every confirmatory regime has R >= 2 in
every cell, so the imputation path is untested by the suite.

Designs (both: 200 units per side; half the units R = 1, half
R = 5; unit effects normal, tau_real = 1.00, tau_sim = 0.85;
true ratio 0.85):

- `mixed_r_normal`: noise SD 1.0.
- `mixed_r_high_noise`: noise SD 1.5 — the regime where the
  old median imputation read mean tau2-hat = 1.17 against a
  true 1.00 (pooled: 0.99).

Bars, fixed in advance: M = 1000, bootstrap 1000, nominal
90%. A regime earns "coverage-validated" only if coverage
among produced intervals lands in [88%, 92%] AND the
wrong-decisive rate is <= 2%, both reported with Monte Carlo
SEs. A regime with fewer than 100 produced intervals reports
"too few produced to measure" instead of a coverage figure.
Fresh base seeds (the 20270101 series continues via the
suite's BASE_SEEDS enumeration; the new regimes take the
next two slots). Separate random streams for data generation
and the package bootstrap:
`np.random.SeedSequence(base + m).spawn(2)` per replication.
The run is reported as it comes out; if a regime fails its
bars it is named a cut, and no cut-off is re-tuned.

RESULTS (M = 1000; every rate with its Monte Carlo SE;
coverage SE uses the produced count as denominator):

| regime | produced | refused % (±SE) | coverage % (±SE) | wrong-decisive % (±SE) | reading |
|---|---|---|---|---|---|
| mixed_r_normal | 822 | 17.8 (1.2) | 90.5 (1.0) | 0.6 (0.2) | coverage-validated — in band, wrong-decisive under the bar; the 17.8% A1 refusal rate is disclosed |
| mixed_r_high_noise | 6 | 99.4 (0.2) | too few produced to measure | 0.0 (0.0) | cut — at noise SD 1.5 the boundary rule refuses (A1) on 994/1000; the imputation path does not answer at this noise level |

Verdicts, mixed_r_normal: abstain 764, accept 47, refine 6,
abstain_A9 5, refused_A1 178. mixed_r_high_noise: refused_A1
994, abstain 6. No cut-off was changed after the run.

## Planner validation (v0.2.0) — design and bars, written before the run

Written before any planner validation replication was run. The
planner's projections are analytic (influence-function variances,
normal approximation on the log scale); this check asks whether
they are honest against the shipped F1 gate, whose interval is a
bootstrap interval and whose verdict passes the A4/A9/A10
screens.

Populations (known components; unit effects and draws normal):

- `planner_balanced_borderline`: tau_real = 1.00,
  sigma_real = 1.00; tau_sim = 0.90, sigma_sim = 1.00; true
  ratio 0.90 — inside the bounds, near the lower one, so a
  decisive verdict needs a genuinely tight interval. Pilot:
  n = 200 per side, R = 5.
- `planner_high_seed_share`: tau_real = 1.00,
  sigma_real = 2.00; tau_sim = 1.10, sigma_sim = 2.00; true
  ratio 1.10; at R = 4 the seed noise is half the unit-mean
  variance, so the draws axis matters. Pilot: n = 200 per side,
  R = 4.

Protocol, per population: draw ONE pilot (data stream
`SeedSequence(20280101 + 10000*j).spawn(2)[0]`, j the population
index); run `plan_study` with its defaults (target decisive
probability 0.80, costs 1.0 per unit / 0.1 per draw, default
grids); take the recommended design (n*, R*); then simulate
M = 1000 fresh datasets at (n*, R*) from the true population
(per-replication streams `SeedSequence(20280501 + 10000*j +
m).spawn(2)`: data and package bootstrap separate, as in the
confirmatory run) and read each with the shipped F1 gating
exactly as `run_regime` does (cuts on, A4/A9/A10 screens,
directional gate). Realised decisive rate = share of verdicts in
{accept, refine} over the 1000 replications (refusals and
abstentions count as not decisive). Realised CI width = mean
over produced replications of the log-scale 90% interval width.

Bars, fixed in advance:

- Decisive-rate agreement: |realised − projected| <= 0.06.
  The Monte Carlo SE of the realised rate at p = 0.8, M = 1000
  is about 0.013; the projection is centred at the pilot's
  estimated ratio and components, not at the truth, so pilot
  sampling error (pilot n = 200) dominates the gap the bar must
  absorb. 0.06 is about 4.6 Monte Carlo SEs.
- Width agreement: |realised mean width − projected width| /
  projected width <= 0.12. The projected width rests on
  pilot-estimated influence-function components; at pilot
  n = 200 the components' own relative sampling error is of
  order 10%, and the bar is set from that, not from the
  simulation's Monte Carlo error.

The run is reported as it comes out. If a population fails a
bar, the planner is labelled accordingly in README.md and
VALIDATION.md (which direction it errs in that regime); the
approximation is not re-tuned to pass.

RESULTS (M = 1000 per population, run once, reported as it
came out; no cut-off or approximation was changed after the
run):

| population | pilot ratio (true) | recommended design | projected decisive | realised decisive (± MC SE) | decisive bar 0.06 | projected width | realised mean width | width bar 0.12 |
|---|---|---|---|---|---|---|---|---|
| planner_balanced_borderline | 0.913 (0.90) | n = 400, R = 10 | 0.800 | 0.679 (0.015) | FAIL (diff 0.121) | 0.174 | 0.183 | pass (rel. diff 5.2%) |
| planner_high_seed_share | 1.011 (1.10) | n = 300, R = 20 | 0.811 | 0.572 (0.016) | FAIL (diff 0.239) | 0.247 | 0.225 | pass (rel. diff 9.0%) |

Verdicts: balanced_borderline — accept 678, refine 1, abstain
321. high_seed_share — accept 572, abstain 428. No refusals in
either population.

Reading: the planner's CI-width projections are honest in both
regimes (within 5–9% of the realised mean bootstrap width).
Its decisive-probability projections are OPTIMISTIC in both:
the realised decisive rate fell short of the projection by
0.12 and 0.24 against a 0.06 bar. Two named drivers, both
stated in the planner's own output note: (i) the projection
centres at the pilot's estimated ratio — in
planner_high_seed_share the pilot read 1.011 against a true
1.10, centring the projection mid-bounds while the truth sits
near the upper bound; (ii) the shipped gate's bootstrap-t
interval is somewhat wider in decisive terms than the normal
approximation at the same width (in
planner_balanced_borderline the realised width was only 5%
larger, but the design sat close enough to the bound that the
accept margin absorbed the difference). Per the pre-written
rule, the approximation was NOT re-tuned: the planner is
labelled in README.md and VALIDATION.md — treat its projected
decisive probabilities as upper bounds; its width projections
are validated. The full per-population summary is in
planner_validation_results.json.
