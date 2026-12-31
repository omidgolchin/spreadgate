# Recovery suite — results

Reproduce: `python run_recovery.py --M 1000 --boot 1000
--write` (writes `results.json`). The user-facing summary of
these results is `../../VALIDATION.md`. This file is the run
log: what was run, what passed, what was cut, and the method
notes behind the shipped choices.

## Reference-summary label run — rule frozen BEFORE the run (2026-12-10)

The reference-summary percentile interval carries a "not
coverage-validated" label from its first measurement: 87.7%
coverage at nominal 90% (M = 1000), just outside the
[88%, 92%] band. The v0.1.1 confirmatory run measured 89.6%
(M = 1000, fresh seeds), inside the band, but the label was
deliberately left unchanged: flipping it was not in that
round's spec. This run settles the label under a rule written
before any replication:

- Regime unchanged: `reference_summary_percentile` exactly as
  defined in `run_recovery.py` (sim side 200 units x R = 5,
  tau = 0.85, noise SD 1.0; reference sample n_ref = 400 from
  a population with SD 1.0, its sample SD and n passed to F1;
  true ratio 0.85). No DGP, estimator, interval, or cut-off
  changes.
- M = 4000, n_boot = 1000, nominal 90%. Fresh base seed
  20281210 — neither the 20261205 series that tuned the
  cut-offs nor the 20270101 confirmatory series. Separate
  data and bootstrap streams per replication, as in the
  confirmatory run:
  `python run_recovery.py --regimes reference_summary_percentile
  --M 4000 --boot 1000 --base-seed 20281210
  --out results_reference_summary_label.json`
- Pass bars (the suite standards): coverage among produced
  within [88%, 92%]; refusal rate at most 5%; wrong-decisive
  rate at most 2%. At M = 4000 the coverage Monte Carlo SE
  is about 0.5 percentage points.
- Decision, fixed in advance: all three bars pass, the mode's
  output label flips to coverage-validated
  (`interval_coverage_validated: true`, with the measured
  number in the note) and README, docs, and VALIDATION.md are
  updated to match. Any bar fails, the label stays "not
  coverage-validated", the measured numbers are recorded here
  and in VALIDATION.md, and there is no re-run and no tuning
  follow-up in this round.
- Scope: a pass validates the interval in this regime shape
  (reference n in the hundreds, sim side 200 x 5,
  near-Gaussian unit effects). It claims nothing for small
  reference samples or heavy-tailed unit effects; the shipped
  note text will state what was measured.

RESULT (2026-12-10; `results_reference_summary_label.json`):
produced 4000/4000, refused 0 (0.0%), coverage 89.25%
(MC SE 0.49), wrong-decisive 0.0%, verdicts abstain 4000/4000
(the directional gate withholds decisive verdicts in this
mode at truth 0.85, as designed). All three bars pass. Per
the frozen rule, the mode's output label flips to
coverage-validated in the tested regime shape, with the
measured number and scope in the note; README, docs, and
VALIDATION.md updated to match.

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

## Planner fix validation (v0.2.1) — design and bars, written before the run

This section is committed on its own, before any fix code or
any validation replication exists, so the commit order (bars
first, results later) is verifiable from the history. The
v0.2.0 planner chose its recommended design — the headline
"cheapest design reaching 0.80" — on a normal-approximation
decisive probability centred at the pilot's point ratio, and
that projection failed its validation above (realised 0.679
and 0.572 against projected 0.800 and 0.811). An "upper bound"
label does not repair a recommendation users act on, so
v0.2.1 changes how the decisive probability is produced:

- Fix 1 (pilot uncertainty): the decisive projection no
  longer centres at the pilot's point ratio. It centres at a
  CONSERVATIVE ratio: the end of the pilot's confidence
  interval for the log ratio closest to the nearest
  equivalence-band edge, at a one-sided level of 80%
  (z = 0.8416), with the interval built from the pilot's
  influence-function standard error for the log ratio. The
  design table reports both the point-based projection (the
  v0.2.0 analytic number, kept for comparison) and the
  conservative one; the recommended design is chosen on the
  conservative projection.
  Why 80% one-sided: (i) it covers the pilot error actually
  observed in the failed regime — the high-seed-share pilot
  read 1.011 against a true 1.10, an offset of 0.084 on the
  log scale, about 0.57 of that pilot's standard error —
  with roughly 50% margin; (ii) it is a planning centre, not
  a confidence claim: it states plainly that there is about
  a 20% chance the true ratio is worse (nearer to or beyond
  the edge) than the centre the designs are priced from, and
  the realised-rate bar below is the empirical check on
  whether that caution suffices; (iii) materially higher
  levels (90–95%) push the recommended design to the edge of
  the grid in ordinary regimes — the cost of the insurance
  exceeds what a planning aid can ask — while levels near
  50% repeat the v0.2.0 failure mode of pricing designs
  from the pilot's most flattering read.
- Fix 2 (gate mismatch): the decisive probability is no
  longer read off a normal approximation. For each candidate
  design, studies are simulated from the pilot's fitted
  components (per-side tau2 and per-draw noise variance;
  unit effects normal, as fitted), centred at the
  conservative ratio (the sim side's tau2 is set so the
  population ratio equals the conservative ratio; the real
  side keeps its fitted components), and each simulated
  study is read with the shipped gate — the same bootstrap
  interval construction, boundary rule, cut regimes and
  directional decision the F1 report applies. Studies are
  generated at the unit level (unit means and noise terms:
  the sufficient statistics the gate itself resamples), so
  the gate's own resampling machinery runs on them
  unchanged. The analytic influence-function variance is
  kept for the projected CI width only (it validated in
  v0.2.0: 5.2% and 9.0% against a 12% bar). The simulation
  count is caller-settable; the output reports the Monte
  Carlo SE of each simulated decisive probability and the
  simulation runtime at the settings used.

Regimes (known components; unit effects and draws normal;
one pilot per regime, drawn from the pilot stream
`SeedSequence(20290101 + 10000*j).spawn(2)[0]`, j the regime
index; fresh-study streams `SeedSequence(20290501 + 10000*j
+ m).spawn(2)`, data and package bootstrap separate, as in
the confirmatory run):

- `planner_fix_balanced_borderline` (j = 0): tau_real = 1.00,
  sigma_real = 1.00; tau_sim = 0.90, sigma_sim = 1.00; true
  ratio 0.90 (the v0.2.0 balanced regime). Pilot: n = 200
  per side, R = 5.
- `planner_fix_high_seed_share` (j = 1): tau_real = 1.00,
  sigma_real = 2.00; tau_sim = 1.10, sigma_sim = 2.00; true
  ratio 1.10 (the v0.2.0 high-seed-share regime, whose pilot
  read 1.011). Pilot: n = 200 per side, R = 4.
- `planner_fix_mixed_r_pilot` (j = 2): tau_real = 1.00,
  sigma_real = 1.00; tau_sim = 0.90, sigma_sim = 1.00; true
  ratio 0.90. Pilot: n = 200 per side with half the units at
  R = 1 and half at R = 5 (the mixed-R shape whose imputation
  path v0.1.2 coverage-validated at this noise level), so the
  pilot's components pass through the imputation machinery.
  The recommended design is a uniform (n, R) design, as
  everywhere in the planner; fresh studies are drawn at that
  design.
- `planner_fix_pilot_ratio_off` (j = 3): tau_real = 1.00,
  sigma_real = 1.50; tau_sim = 1.15, sigma_sim = 1.50; true
  ratio 1.15, near the upper band edge. Pilot: n = 100 per
  side (the smallest pilot the planner accepts), R = 5. The
  pilot's influence-function SE for the log ratio at these
  components is about 0.14, larger than the 0.084 offset of
  the v0.2.0 failure case, so ordinary pilot sampling error
  at this size is expected to move the pilot's read by
  about as much as the case that broke v0.2.0 — the offset
  arises from the drawn pilot's own sampling error at the
  frozen seed, not from any planted bias, and the drawn
  pilot's read and its offset from the truth are reported
  with the results.

Protocol, per regime: draw the one pilot; run `plan_study`
with its defaults (target decisive probability 0.80, costs
1.0 per unit / 0.1 per draw, default grids, default
simulation count and seed); take the recommended design
(n*, R*) — chosen, under the fix, on the conservative
simulated projection; then simulate M = 1000 fresh datasets
at (n*, R*) from the true population and read each with the
shipped F1 gating on the full table, exactly as
`run_recovery.run_regime` does (n_boot = 1000, cuts on,
A4/A9/A10 screens, directional gate). Realised decisive
rate = share of verdicts in {accept, refine} over the 1000
replications (refusals and abstentions count as not
decisive). Realised CI width = mean over produced
replications of the log-scale 90% interval width, compared
with the planner's analytic projected width at (n*, R*).

Bars, fixed in advance:

- Decisive: in every regime where the planner recommends a
  design, the realised decisive rate at that design is at
  least the target minus 5 points: >= 0.75 for the 0.80
  target. The Monte Carlo SE of the realised rate (about
  0.013 at M = 1000) is reported alongside. The projected
  point-based and conservative decisive probabilities are
  both reported for the record; the bar is on the realised
  rate, not on agreement with either projection.
- Width: |realised mean width − projected width| /
  projected width <= 0.12, as in v0.2.0.
- No-recommendation clause: if a regime's grid contains no
  design reaching the target on the conservative projection,
  the planner returns no recommendation for that pilot; that
  outcome is reported as "no recommendation (grid
  exhausted)" and is neither a pass nor a failure of the
  decisive bar. If NO regime produces a recommendation, the
  recommendation feature has no validated use as shipped
  and the fallback below triggers.

Fallback rule, pre-committed: if the decisive bar fails in
any regime with a recommendation (or the no-recommendation
clause triggers), the "cheapest design reaching target"
recommendation is removed from the planner output entirely
and the planner ships the design table with widths (and the
simulated decisive rates shown descriptively, labelled as
not a basis for a recommendation) — labelled as such in
README.md, VALIDATION.md and the planner's own output. The
run is reported as it comes out; M = 1000 per regime, run
once, no re-tuning after the run.

RESULTS (M = 1000 per regime with a recommendation, run
once, reported as it came out; nothing was re-tuned after
the run). The bars and regimes above were committed first
(d0a4101), the fix and the runner next (2820bbf, 3f93606);
these results land in a later commit, so the order is
verifiable from the history.

| regime | pilot ratio (true) | pilot SE (log) | conservative ratio | recommended design | projected decisive: point-based | projected decisive: conservative (± MC SE) | realised decisive (± MC SE) | decisive bar 0.75 | projected width | realised mean width | width bar 0.12 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| planner_fix_balanced_borderline | 0.932 (0.90) | 0.092 | 0.863 | none — grid exhausted | — | — | — | — | — | — | — |
| planner_fix_high_seed_share | 1.224 (1.10) | 0.119 | 1.353 | none — grid exhausted | — | — | — | — | — | — | — |
| planner_fix_mixed_r_pilot | 0.829 (0.90) | 0.147 | 0.732 | n = 1200, R = 8 | 0.227 | 0.870 (0.024) | 0.978 (0.005) | PASS | 0.133 | 0.108 | FAIL (rel. diff 18.4%) |
| planner_fix_pilot_ratio_off | 1.424 (1.15) | 0.149 | 1.256 | none — grid exhausted | — | — | — | — | — | — | — |

Verdicts in the one measured regime (mixed-R pilot,
n = 1200, R = 8): accept 978, abstain 22, no refusals.

Reading, in three parts.

(1) The recommendation survives. The decisive bar — the
bar the fallback rule hangs on — passed in the only regime
where the planner recommended a design: realised decisive
0.978 against a 0.75 bar (and against the planner's own
conservative projection of 0.870: the projection was, as
designed, conservative — the pilot had read the ratio low,
0.829 against a true 0.90, and the recommended design is
decisive at the truth by accept rather than by the refine
the conservative centre priced). The fallback does not
trigger: no regime with a recommendation failed the
decisive bar, and one regime did recommend.

(2) The planner now declines more often than it recommends,
and that is the honest headline of this run. In three of
four regimes — pilots of n = 100–200 per side, including
two whose reads were near the truth — no design in the
default grid reached the 0.80 target on the conservative
simulated projection, so the planner returned no
recommendation rather than pricing a design off the
pilot's flattering read (the v0.2.0 failure). The pilot
reads themselves show why: at these pilot sizes the log-
ratio SE is 0.09–0.15, the conservative centre sits
0.08–0.21 in log from the point read, and two of the four
pilots (high seed share: 1.224 against 1.10;
pilot-ratio-off: 1.424 against 1.15, an offset of 0.214 in
log, about 1.4 pilot SEs) read far enough toward or past
an edge that promising a decisive verdict at 0.80 from the
largest grid design would have been over-promising. A
larger grid, a lower target, or a bigger pilot is the
user's lever; the planner's table still shows what every
design buys.

(3) The width bar failed in the measured regime, in the
conservative direction. From the mixed-R pilot the
projected width at the recommended design was 0.133
against a realised mean of 0.108 — an 18.4% overstatement
against the 12% bar (the v0.2.0 uniform-R pilots measured
5.2% and 9.0%). The mixed-R pilot's components pass
through the imputation path (half its units contribute a
single draw), and its fitted components overstate the
width the shipped gate actually produces at a uniform
design; the error direction is safe for planning (the
planner promises a wider interval than the study gets)
but it is outside the frozen bar, so it is labelled, not
smoothed over: widths are validated from uniform-R
pilots; from a mixed-R pilot they are conservative by an
amount this run measured at about 18%. The full
per-regime summary is in
planner_validation_results_v021.json.

Separately, an internal agreement check run before this
validation (not part of the frozen protocol): the
planner's unit-level simulated gate read and the full-table
shipped read agreed on the decisive rate within 0.4 and
0.5 combined Monte Carlo SEs at two designs (K = 300
studies each; 0.677 vs 0.693 and 0.623 vs 0.643), so the
unit-level generation the planner simulates from is not
where the v0.2.0 optimism lived — the centre and the
normal approximation were.

## Planner round validation (v0.2.2) — design and bars, written before the run

This section is committed on its own and PUSHED to GitHub
on its own, before any v0.2.2 validation replication runs,
so the order (bars first, run later) is verifiable from
GitHub's own timestamps, not only from the local history.
(The v0.2.1 round's bars were committed separately locally
but landed on GitHub inside a single snapshot commit, so
the order could not be shown there; this round corrects
that.) The GitHub bars commit SHA and its timestamp are
recorded with the results below.

What v0.2.2 changes in the planner, and what this
validation therefore has to check:

- No dead ends: when no design in the grid reaches the
  target on the conservative simulated projection,
  `plan_study` still returns the best design in the grid
  (highest conservative decisive probability, with its
  Monte Carlo SE) and a rough extrapolated (n x R) that
  would reach the target, marked as an extrapolation in
  the JSON and the rendering. The status remains "no
  recommendation"; the extrapolated design is not a
  recommendation. The extrapolation is a rough planning
  aid and carries no bar in this validation; its output
  shape is pinned by the unit tests.
- Wider grid: the default grids become n in (100, 150,
  200, 300, 400, 600, 800, 1200, 1600, 2400) and R in (2,
  3, 4, 5, 8, 10, 15, 20, 30). Whenever the recommended
  or best design sits on the grid edge (largest n or
  largest R in the grid), the output says so.
- The conservative level becomes a caller parameter
  (`level`, default 0.80). This validation runs BOTH the
  0.80 and the 0.70 level on every regime, on the same
  pilot, and the level decision rule below — written here,
  before the run — decides whether the default moves.
- A quick mode (smaller default simulation count, Monte
  Carlo SE printed as everywhere) ships as a convenience;
  it changes only the default `n_sim`, and this validation
  runs the full mode throughout, so quick mode carries no
  bar here.

Regimes (known components; unit effects and draws normal;
one pilot per regime, drawn from the pilot stream
`SeedSequence(20410101 + 100000*j).spawn(2)[0]`, j the
regime index; fresh-study streams
`SeedSequence(20410501 + 100000*j + 1000*li + m).spawn(2)`,
li the level index (0 for level 0.80, 1 for level 0.70),
data and package bootstrap separate, as in the
confirmatory run):

Seed-series correction, recorded before any replication
ran: this section as first pushed named the 20300101 /
20300501 bases with a 10000*j spacing. That arithmetic
collides with the v0.2.1 series — 20300101 + 10000*2 is
v0.2.1's j = 3 pilot stream (20320101), and a pre-run
inspection draw on it reproduced v0.2.1's pilot read
exactly (1.424, SE 0.149), so the "fresh seeds" property
above did not hold as written. The bases and spacing
were changed to 20410101 / 20410501 with 100000*j —
outside every earlier series (20270101, 20280101,
20290101 and their spacings) — before the pilot step or
any replication ran. The regimes, protocol, bars and the
level decision rule are unchanged; only the stream
arithmetic moved.

- `planner_v022_opposite_side` (j = 0): tau_real = 1.00,
  sigma_real = 1.00; tau_sim = 0.85, sigma_sim = 1.00;
  true ratio 0.85, inside the band, 0.061 in log above the
  lower edge. Pilot: n = 120 per side, mixed-R — half the
  units at R = 1, half at R = 5 (the v0.1.2-validated
  mixed-R shape at this noise level). This regime
  engineers, on purpose, the configuration the v0.2.1
  mixed-R pass turned on: the conservative centre on the
  OTHER side of the band edge from the truth. At this
  pilot size and shape the pilot's log-ratio SE is about
  0.19 (the v0.2.1 mixed-R pilot measured 0.147 at
  n = 200; scaling by sqrt(200/120) gives about 0.19), so
  the 80% conservative centre sits about 0.84 SE — about
  0.16 in log — below the pilot's read, whose centre
  log(0.85) = -0.163 is itself only 0.061 above the lower
  edge log(0.80) = -0.223. The expected conservative
  centre is therefore about exp(-0.32) = 0.72: below the
  band, while the truth (0.85) is inside it, so the
  planner sizes for a refine the truth will rarely deliver
  and the decisive results, if any, arrive as accepts —
  the mirror of the v0.2.1 pass (conservative 0.732
  against a true 0.90). The drawn pilot's read, SE and
  conservative centres (both levels) are reported as they
  come out; if the draw does not produce the straddle,
  that is reported, not re-drawn.
- `planner_v022_near_edge` (j = 1): tau_real = 1.00,
  sigma_real = 1.00; tau_sim = 1.22, sigma_sim = 1.00;
  true ratio 1.22, near the upper band edge (1.25).
  Pilot: n = 200 per side, R = 5.
- `planner_v022_pilot_error` (j = 2): the v0.2.1
  pilot-ratio-off construction — tau_real = 1.00,
  sigma_real = 1.50; tau_sim = 1.15, sigma_sim = 1.50;
  true ratio 1.15. Pilot: n = 100 per side (the smallest
  pilot the planner accepts), R = 5. Fresh seeds (the
  20410101 series; see the seed-series correction above),
  so the drawn pilot's read will differ from v0.2.1's
  1.424; the read and its offset from the truth are
  reported as they come out.

Protocol, per regime and per level (0.80 and 0.70 — the
same pilot read at both levels): run `plan_study` with
its defaults except `level` (target decisive probability
0.80, costs 1.0 per unit / 0.1 per draw, the wider default
grids above, full mode with n_sim = 200, planner seed
20261205); take the recommended design — or, if none, the
best design the new output returns; then simulate
M = 1000 fresh datasets at that design from the true
population and read each with the shipped F1 gating on
the full table, exactly as `run_recovery.run_regime` does
(n_boot = 1000, cuts on, A4/A9/A10 screens, directional
gate; via `run_planner_validation._gating_read`).

Reported per regime and level: the pilot's read and
log-ratio SE; the conservative ratio; the design measured
(with its status — recommended, or best-with-no-
recommendation — and whether it sits on the grid edge);
the projected conservative decisive probability with its
Monte Carlo SE; the realised decisive rate with its
Monte Carlo SE; the ACCEPT vs REFINE split of the
decisive verdicts; the oversizing (realised decisive rate
minus the 0.80 target); and the projected vs realised
mean CI width.

Bars, fixed in advance:

- Decisive: in every regime x level where the planner
  recommends a design, the realised decisive rate at that
  design is at least the target minus 5 points: >= 0.75
  for the 0.80 target (the v0.2.1 bar, unchanged). Where
  no design is recommended, the realised rate at the best
  design is reported against the same line for the record;
  a shortfall there is not a bar failure — the planner
  made no promise — but it is reported, with the
  oversizing, not smoothed over.
- Width: |realised mean width - projected width| /
  projected width <= 0.12 at every measured design (the
  v0.2.0/v0.2.1 bar, unchanged).
- Level decision rule: the shipped default level changes
  from 0.80 to 0.70 ONLY if the 0.80 level FAILS the
  decisive bar in at least one regime where it produced a
  recommendation AND the 0.70 level PASSES the decisive
  bar in every regime where it produced a recommendation.
  In every other case — 0.80 passing everywhere it
  recommends, both levels failing, or neither level
  recommending anywhere — the default stays 0.80. The
  rule is applied as written, from this run's numbers.
- The run is reported as it comes out; M = 1000 per
  regime x level, run once, no re-tuning after the run.
  A failed bar is labelled in README.md, VALIDATION.md
  and the planner's own output note, never re-tuned away.

RESULTS (M = 1000 fresh studies per regime x level at the
measured design, run once, reported as it came out;
nothing was re-tuned after the run). The bars above were
committed on their own (locally 7f834cd) and pushed to
GitHub on their own BEFORE any replication ran: GitHub
bars commit 5776f70d5d2f5e96a7642a93c19aaa106d289b5e,
timestamped 2026-12-08T03:21:37Z; the seed-series
correction followed in GitHub commit
31ede8d27a70c19ab3d0e21f6b3c325b3af4ebcb, timestamped
2026-12-08T03:27:45Z, also before any replication. These
results land in a later commit than both, so the order is
verifiable from GitHub's own timestamps. (One operational
note: a runtime restart killed the first pilot-step
processes about 15 minutes in, before any rec file was
written; the pilot step is deterministic — seeded pilot
draw, fixed planner seed — and was re-run as written.
The shard steps are resumable and lost nothing.)

| regime | level | pilot ratio (true) | pilot SE (log) | conservative ratio | measured design (status) | projected decisive, conservative (± MC SE) | realised decisive (± MC SE) | accept / refine | oversizing (realised - 0.80) | decisive bar 0.75 | projected width | realised mean width | width bar 0.12 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| planner_v022_opposite_side | 0.80 | 0.459 (0.85) | 0.219 | 0.552 | n = 100, R = 4 (recommended) | 0.835 (0.026) | 0.058 (0.007) | 39 / 19 | -0.742 | FAIL | 0.542 | 0.439 | FAIL (19.1%) |
| planner_v022_opposite_side | 0.70 | 0.459 (0.85) | 0.219 | 0.515 | n = 100, R = 4 (recommended) | 0.900 (0.021) | 0.065 (0.008) | 41 / 24 | -0.735 | FAIL | 0.542 | 0.437 | FAIL (19.4%) |
| planner_v022_near_edge | 0.80 | 1.201 (1.22) | 0.073 | 1.277 | n = 2400, R = 20 (best — no recommendation; on grid edge) | 0.275 (0.032) | 0.320 (0.015) | 318 / 2 | -0.480 | n/a — no recommendation | 0.062 | 0.070 | PASS (11.8%) |
| planner_v022_near_edge | 0.70 | 1.201 (1.22) | 0.073 | 1.248 | n = 300, R = 8 (best — no recommendation) | 0.165 (0.026) | 0.124 (0.010) | 101 / 23 | -0.676 | n/a — no recommendation | 0.186 | 0.211 | FAIL (13.3%) |
| planner_v022_pilot_error | 0.80 | 0.982 (1.15) | 0.128 | 0.881 | n = 1200, R = 5 (recommended) | 0.800 (0.028) | 0.643 (0.015) | 643 / 0 | -0.157 | FAIL | 0.123 | 0.134 | PASS (8.8%) |
| planner_v022_pilot_error | 0.70 | 0.982 (1.15) | 0.128 | 0.918 | n = 400, R = 15 (recommended) | 0.830 (0.027) | 0.432 (0.016) | 429 / 3 | -0.368 | FAIL | 0.177 | 0.186 | PASS (5.2%) |

Level decision rule, applied as written: the 0.80 level
failed the decisive bar in both regimes where it
recommended (opposite_side, pilot_error), and the 0.70
level also failed in both regimes where it recommended —
so the rule's condition for moving (0.80 fails AND 0.70
passes everywhere it recommends) is not met, and the
shipped default level stays 0.80.

Reading, in three parts.

(1) The decisive bar failed in every regime x level
where the planner recommended a design — four of four.
The conservative simulated projection remains optimistic
when the pilot's read is far from the truth, in both
directions this run probed. In opposite_side the drawn
pilot read 0.459 against a true 0.85 (an offset of -0.62
in log, about -2.8 pilot SEs — a more extreme draw than
the regime was engineered for, reported as it came out):
the conservative centres (0.552, 0.515) sat far below the
band, where even the smallest grid design prices as
decisive-by-refine, so the planner recommended
n = 100, R = 4 — and at the truth, studies that size
mostly abstain (realised 0.058 and 0.065, split between
accepts and refines). The conservative centre insures
against a pilot that reads flatteringly toward the near
edge; it does not insure against a pilot that reads far
past the far side, where small designs look decisive at
the centre and are not decisive at the truth. In
pilot_error the pilot read 0.982 against a true 1.15
(about -1.2 SEs, the mirror direction of v0.2.1's +1.4):
the centres (0.881, 0.918) priced accept at designs whose
realised rates were 0.643 and 0.432 — the truth sits
closer to the upper edge than the centre does, leaving
the interval less room than the projection allowed. The
milder 0.70 centre chose a much smaller design
(n = 400, R = 15 against n = 1200, R = 5) and fell
further short, which is the concrete evidence behind the
level rule keeping 0.80.

(2) Where the planner declined, it declined correctly.
In near_edge neither level recommended: at the 0.80
level the best in-grid design (n = 2400, R = 20, on the
grid edge, as the output flags) projected only 0.275 and
realised 0.320 — decisive verdicts at a truth 0.024 in
log from the edge are mostly a matter of interval luck,
and the planner said so instead of recommending; the
extrapolated size it printed (n = 18259, R = 4) is
labelled an extrapolation and is priced accordingly in
any reading. At the 0.70 level the best design
(n = 300, R = 8) is the argmax of a noisy low-probability
table (projected 0.165 ± 0.026, realised 0.124) — at
these probabilities the identity of the "best" design is
largely Monte Carlo noise, which the reported SE makes
visible. Its extrapolated design was None: the centre
(1.248) sits 0.002 in log from the band edge, so the size
the extrapolation prices passes the ladder's cap — the
output says that instead of printing a number.

(3) Widths: three of six measured designs inside the
12% bar (near_edge at 0.80: 11.8%; pilot_error: 8.8% and
5.2%). The opposite_side misses (19.1%, 19.4%) repeat the
v0.2.1 mixed-R pattern — the projected width overstates
the realised, in the conservative direction, from a
mixed-R pilot. The near_edge 0.70 miss (13.3%) is the
first width miss in the other direction (realised wider
than projected, from a uniform-R pilot); it is labelled,
not explained away. The full per-regime summary is in
planner_validation_results_v022.json.

The labels this run puts on the planner (carried in
README.md, VALIDATION.md and the planner's own output
note): the recommendation is the cheapest design the
conservative simulated projection prices as decisive, and
in this validation that projection was optimistic in
every recommending regime — realised decisive rates ran
0.16 to 0.74 below the target the designs were chosen to
meet. Treat a recommended design as a floor to plan
around, not a promise: where the pilot's read may be far
from the truth (small or noisy pilots), the realised
decisive rate can fall well short, and the planner's own
no-recommendation output — best design, extrapolation,
and their SEs — is the more informative read.

## Planner rebuild validation (v0.3.0) — design, bars and rules, written before the run

Decision (Omid, 2026-12-08, after the 0.2.2 check): rebuild
the planner before launch rather than ship it widths-only.
Three rounds (v0.2.0 point projection, v0.2.1 conservative
centre, v0.2.2 conservative centre at two levels) all show
the same failure: a decisive probability priced at ONE
pilot-derived ratio — point or conservative — overstates
the realised decisive rate exactly when the pilot is a few
SEs off, which is when a planner matters. The centring
approach is not patched again; it is replaced.

### The replacement: assurance

For each candidate design the planner reports ASSURANCE:
the probability of a decisive verdict averaged over the
ratios the pilot cannot rule out. Construction, fixed here:

- The true log ratio is drawn from the pilot's sampling
  distribution: theta_draw ~ Normal(theta_pilot, se_pilot^2),
  where theta_pilot is the pilot's estimated log ratio and
  se_pilot its influence-function SE at the pilot's design
  (the same SE the v0.2.1 conservative centre used). The
  normal form is chosen over a parametric bootstrap of the
  pilot fit because the pilot estimator's own interval is
  built on this asymptotic normality, and a bootstrap of
  the fit would re-derive the same distribution at far
  higher cost; the choice and its limit are documented in
  the planner. Variance components stay at the pilot fit
  (real side as fitted; the sim side's tau2 is set per draw
  so the population ratio is exp(theta_draw), its noise
  the pilot's fitted noise) — component uncertainty beyond
  what the ratio's SE already aggregates is not averaged,
  and the output says so.
- At each draw, n_sim studies are simulated from those
  components at the candidate design and read with the
  shipped gate (the planner's unit-level gate read, as
  since v0.2.1). Assurance is the decisive share averaged
  over draws and studies; its Monte Carlo SE is reported.
  Draw streams are shared across designs (common random
  numbers per draw index), so designs are compared on the
  same drawn ratios.
- WRONG-VERDICT probability is reported per design under
  the same averaging: a simulated verdict is wrong when it
  is refine and the drawn truth is inside the band, or
  accept and the drawn truth is outside it. It appears in
  the JSON and the rendering, next to the assurance.
- The recommendation is the cheapest design whose
  assurance reaches the target (default 0.80). When none
  does, the no-dead-ends output (best design, marked
  extrapolation) is computed from assurance instead.
- Projected CI widths stay analytic (influence-function),
  unchanged.

### Two-stage option

plan_study can return a stage-1 design: the recommended
(or best) design's R, with stage-1 units = ceil(0.5 x the
design's n) per side (at least the gate's unit floor).
A re-plan entry point refits on the stage-1 data and sizes
stage 2 (additional units at the re-plan's chosen design);
the final verdict uses all data with the shipped gate.
Re-planning on an estimated ratio can inflate wrong-verdict
rates, so the validation measures the two-stage pipeline's
wrong-verdict rate directly, under this frozen rule:

- The FULL-REFIT variant (stage-2 sizing from a plan fitted
  on the stage-1 data alone, ratio included) ships unless
  its realised wrong-verdict rate breaches the wrong bar
  (below) in any judged regime where the one-stage
  pipeline's rate in the same regime does not, or in two
  or more judged regimes outright.
- If it breaches, the NUISANCE-ONLY variant is run in the
  breaching regimes: components refit on the stage-1 data,
  but the ratio the stage-2 sizing centres on is the
  ORIGINAL pilot's (taken from the pilot fit, not the
  stage-1 fit). It ships if it meets the wrong bar in
  those regimes, and the docs say re-planning refits
  nuisance parameters only.
- If nuisance-only also breaches there, two-stage ships as
  a FIXED SPLIT: stage 2 is the remainder of the original
  plan's recommended design, no refit at all, and the docs
  say re-planning is not supported beyond that.

### Conservative-centre machinery: the criterion for keeping any

The level parameter and the conservative simulated
projection are DROPPED in v0.3.0. Any of that machinery
earns its place back only if BOTH hold in this run:

- assurance fails the decisive bar (below) in at least
  half of the judged one-stage cells, AND
- a diagnostic variant — assurance draws centred at the
  80% conservative end of the pilot interval instead of
  the pilot estimate, run in the same harness on the same
  pilots at the same settings — passes the decisive bar
  in every one-stage cell where assurance failed.

Otherwise nothing of the centring machinery returns. The
point-based normal projection may be kept as a labelled
comparison column or dropped; that is a documentation
choice, not a validation question.

### Validation design (the whole pipeline, over pilot draws)

The estimand changes from the earlier rounds: the planner
is no longer read at one pilot. Per regime and per
pipeline (one-stage, two-stage):

1. draw a FRESH PILOT from the regime's population;
2. plan from it (assurance planner, validation settings
   below); record the recommended design (or best design
   if none) and its reported assurance and projected
   width;
3. run the recommended study from the TRUE population and
   read it with the shipped F1 gate (full-table read,
   n_boot = 1000, as in every prior round). Two-stage:
   run stage 1 at the stage-1 design, re-plan on the
   stage-1 data, run stage 2 at the re-plan's design,
   combine all data, read with the shipped gate;
4. record the verdict, its correctness against the TRUE
   ratio (wrong = refine with the truth inside the band,
   or accept with the truth outside it), and the realised
   CI width.

M = 200 replications per regime x pipeline. The planner's
cost at shipped defaults makes M = 1000 infeasible for a
pipeline estimand (each replication runs the planner
itself); M = 200 keeps the MC SE of a decisive rate near
0.80 at about 0.028, and every rate below is reported with
its MC SE. Validation planner settings (stated, fixed):
grid n in (100, 250, 600, 1500), R in (4, 10); assurance
draws = 12, studies per draw = 20; gate bootstrap 500 as
shipped in the planner. Realised reads: full shipped read,
n_boot = 1000. Seeds: pilot base 20510101, study base
20510501, per-replication SeedSequence spawn(2) splits of
data and bootstrap streams, continuing the prior rounds'
convention; no seed series used before (2027x-2041x) is
reused. Estimated compute: on the order of a few
core-hours across six regimes, sharded per replication
with resumable logs, as before.

Regimes (constructions as in the rounds named):

- balanced (v0.2.0): tau_real 1.00, sig 1.00; tau_sim
  0.90, sig 1.00; pilot 200 x 5; true ratio 0.90 (inside).
- high_seed_share (v0.2.0): sig 2.00 both sides; tau_sim
  1.10; pilot 200 x 4; true ratio 1.10 (inside).
- mixed_r (v0.2.1): pilot 200 units, half R = 1, half
  R = 5; tau_sim 0.90, sig 1.00; true ratio 0.90 (inside).
- near_edge (v0.2.2): tau_sim 1.22, sig 1.00; pilot
  200 x 5; true ratio 1.22 (inside, near the 1.25 edge).
- opposite_side (v0.2.2): mixed-R pilot of 120 units;
  tau_sim 0.85, sig 1.00; true ratio 0.85 (inside).
- pilot_error (v0.2.1/v0.2.2): sig 1.50 both sides;
  tau_sim 1.15; pilot 100 x 5; true ratio 1.15 (inside).

All six truths sit inside the band, so a realised refine
is a wrong verdict and a realised accept is a correct
one; the wrong-verdict rate is the refine rate in these
regimes, and the bars below are written against that.

### Bars (frozen)

- DECISIVE BAR, per regime x pipeline cell: the realised
  decisive rate, over the replications where the planner
  recommended a design, is at least the mean reported
  assurance at the recommended designs minus 5 points.
  A cell is JUDGED when at least 50 of its 200
  replications produced a recommendation; the
  recommendation rate itself is reported for every cell,
  judged or not.
- WRONG-VERDICT BAR, per cell: the realised wrong-verdict
  rate over all 200 replications is at most 0.08 — the
  gate's nominal 0.05 (the 90% TOST read: at a truth on a
  band edge each wrong direction is a 5% one-sided test)
  plus about two Monte Carlo SEs at the nominal rate and
  M = 200 (SE 0.015). Applies to one-stage and two-stage
  alike; the two-stage rule above reads its breaches off
  this bar.
- WIDTH BAR, per cell: the mean realised CI width at the
  recommended design within 12% of the mean projected
  width for that design (as in prior rounds).

### Fallback (pre-written)

If the decisive bar fails in at least half of the judged
one-stage cells, the planner ships as WIDTHS ONLY, marked
EXPERIMENTAL in the README, in VALIDATION.md, in the
CHANGELOG and in the planner's own output: no assurance
recommendation, no best/extrapolated design — the design
table with analytic widths and the analytic point-based
decisive column only, labelled as unvalidated for
decisiveness. If the bar fails in fewer than half, the
planner ships with assurance and the failing regimes are
named in every label. No re-tuning after the run: no
change to the draw distribution, the target, the bars,
the settings or the regimes in response to the results.

### Label fixes (independent of the outcome)

From the 0.2.2 check, regardless of what this run shows:
the "widths validated within 5-9%" claim is corrected
(the near_edge 0.70 width was 13.3% too narrow on a
uniform-R pilot — the first anti-conservative miss);
the "smallest grid design" descriptions of the
opposite_side pick are corrected (the design picked was
100 x 4; 100 x 2 and 100 x 3 were in the grid and cost
less — it was the cheapest design the projection priced
as decisive, not the smallest); "floor, not a promise"
is replaced — a recommendation can be too big or too
small (v0.2.1 oversized: realised 0.978 at a 0.80 target
on the largest grid design); and VALIDATION.md reports
the 0.2.2 wrong-verdict rates (refines with the truth
inside the band: opposite_side 19/1000 at level 0.80 and
24/1000 at 0.70; near_edge 2/1000 and 23/1000;
pilot_error 0/1000 and 3/1000), recovered from
planner_validation_results_v022.json.

RESULTS (M = 200 fresh pilots per regime x pipeline, run
once, reported as it came out; nothing was re-tuned after
the run). The bars above were committed on their own
(locally fc4ad11) and pushed to GitHub on their own BEFORE
any replication ran: GitHub bars commit
0516ccb660f9f527c26bb92f2ddee70b76fe9b73. These results
land in a later commit than the bars, so the order is
verifiable from GitHub's own timestamps. Per-replication
logs: notes-internal/runs/planner_v030_reg{0..5}_
main_full.log (200 unique replications per regime,
m = 0..199; the console .out logs carry one duplicated
line per regime from an earlier concurrent-shard race —
the JSON records were verified to hold exactly one record
per m, and the summariser dedupes by m and asserts any
duplicate is identical). Full per-cell summary:
planner_validation_results_v030.json.

| regime | pipeline | recommended / 200 | judged | mean reported assurance | realised decisive (± MC SE) | decisive bar (assurance − 0.05) | wrong-verdict rate (bar 0.08) | width rel. diff (bar 0.12) |
|---|---|---|---|---|---|---|---|---|
| balanced | one-stage | 108 | yes | 0.842 | 0.843 (0.035) | PASS | 0.000 PASS | 1.1% PASS |
| balanced | two-stage (full refit) | 108 | yes | 0.842 | 0.972 (0.016) | PASS | 0.000 PASS | 9.6% PASS |
| high_seed_share | one-stage | 62 | yes | 0.843 | 0.871 (0.043) | PASS | 0.000 PASS | 0.5% PASS |
| high_seed_share | two-stage (full refit) | 62 | yes | 0.843 | 0.968 (0.022) | PASS | 0.000 PASS | 3.9% PASS |
| mixed_r | one-stage | 103 | yes | 0.838 | 0.961 (0.019) | PASS | 0.000 PASS | 4.0% PASS |
| mixed_r | two-stage (full refit) | 103 | yes | 0.838 | 0.961 (0.019) | PASS | 0.000 PASS | 2.9% PASS |
| near_edge | one-stage | 48 | no (< 50) | 0.832 | 0.083 (0.040) | not judged | 0.000 PASS | 0.2% PASS |
| near_edge | two-stage (full refit) | 48 | no (< 50) | 0.832 | 0.208 (0.059) | not judged | 0.010 PASS | 15.7% FAIL |
| opposite_side | one-stage | 95 | yes | 0.834 | 0.568 (0.051) | FAIL (bar 0.784) | 0.005 PASS | 4.6% PASS |
| opposite_side | two-stage (full refit) | 95 | yes | 0.834 | 0.642 (0.049) | FAIL (bar 0.784) | 0.005 PASS | 23.3% FAIL |
| pilot_error | one-stage | 84 | yes | 0.838 | 0.702 (0.050) | FAIL (bar 0.788) | 0.000 PASS | 0.1% PASS |
| pilot_error | two-stage (full refit) | 84 | yes | 0.838 | 0.857 (0.038) | PASS | 0.000 PASS | 6.8% PASS |

Frozen rules, applied as written:

- FALLBACK: the decisive bar failed in 2 of the 5 judged
  one-stage cells (opposite_side, pilot_error) — fewer
  than half — so the widths-only experimental fallback
  does NOT trigger. The planner ships with assurance, and
  the two failing regimes are named in every label
  (README.md, VALIDATION.md, the planner's own output).
- TWO-STAGE VARIANT: the full-refit variant's realised
  wrong-verdict rate breached the 0.08 bar in NO judged
  regime (its rates: 0.000, 0.000, 0.000, 0.005, 0.000 —
  never above the one-stage pipeline's rate in the same
  regime), so the FULL-REFIT variant ships. The
  nuisance-only and fixed-split variants were not run:
  the frozen rule runs them only on a breach.
- CENTRE MACHINERY: the criterion for restoring any of it
  required assurance to fail the decisive bar in at least
  half of the judged one-stage cells; it failed in 2 of
  5, so the criterion's first condition is not met and
  the conservative-centre / level machinery stays
  dropped. The conservative-centred diagnostic was not
  run, per the criterion as written.

Reading, in three parts.

(1) Assurance met its decisive bar in three of five
judged regimes, and was calibrated in one of them
(corrected in v0.4.0: this paragraph originally called
all three calibrated). In balanced the realised
decisive rate matched the mean reported assurance
(0.843 vs 0.842) and in high_seed_share it was close
(0.871 vs 0.843). In mixed_r the realised rate also
exceeded the reported figure (0.961 vs 0.838) — but by
about 12 points, which is too cautious to call
calibrated: the bar only requires realised >= reported
- 5, so a 12-point overshoot passes it while
overstating the design's cost. Averaging over the
ratios the pilot cannot rule out prices the pilot's own
uncertainty into the design, which is what the point
and conservative centres failed to do in v0.2.0–v0.2.2.

(2) It still fails in two regimes, and both failures are
named, not smoothed over. In opposite_side (mixed-R
pilot of 120 units, truth 0.85) the realised decisive
rate was 0.568 against a mean reported assurance of
0.834; in pilot_error (pilot of 100 units, truth 1.15)
it was 0.702 against 0.838. Both are regimes where the
pilot is small and its ratio SE is large; the assurance
average is taken over the pilot's own sampling
distribution, so when that distribution is itself a poor
map of where the truth can sit — a small pilot whose
fitted components misstate the noise — the average
inherits the error. The recommendation rate in these
regimes is also the honest context: the planner
recommended in only 95/200 and 84/200 of pilots there.

(3) The wrong-verdict bar passed everywhere — the
highest realised rate in any cell is 0.010 (near_edge
two-stage) against a 0.08 bar — and the two-stage
full-refit pipeline decided at least as often as
one-stage in every judged regime: more often in four
(0.972, 0.968, 0.642, 0.857 against one-stage 0.843,
0.871, 0.568, 0.702) and tied in mixed_r (0.961 under
both pipelines) — without inflating wrong verdicts,
which is why the frozen rule ships it (corrected in
v0.4.0: this paragraph originally said "more often in
every judged regime"). The width bar failed in two
two-stage cells (near_edge 15.7%, opposite_side 23.3%):
the two-stage realised width is read at the combined
stage-1 + stage-2 design against the one-stage plan's
projected width, and in those regimes the re-plan chose
designs whose combined width ran NARROWER than
projected (realised 0.097 vs 0.115 projected; 0.106 vs
0.138) — both misses are in the narrower direction
(corrected in v0.4.0: this paragraph originally said
"wider"). near_edge's one-stage cell is
not judged (48 of 200 pilots recommended, below the
frozen 50 floor): at a truth 0.024 in log from the band
edge the planner usually declines, and where it did
recommend, the realised decisive rate was 0.083 — the
planner's reluctance there is the correct behaviour, and
the cell is reported unjudged rather than counted for or
against the bars.

## Planner fix validation (v0.5.0) — diagnosis, design, bars and rules, written before the run

### Diagnosis (2026-12-11/12, before any code change)

The v0.3.0 per-replication logs survived, so the diagnosis
re-priced the exact 500 recommended pilots of that run
(`diagnose_planner_v030.py`, same regimes and frozen seeds)
instead of re-running the validation. For each recommended
design: fresh assurance (same pilot fit, fresh draws/studies),
truth-centred assurance (draws centred at the true log ratio,
pilot SE and components), oracle decisive probability (1000
studies at the true components and ratio), and — in
opposite_side, pilot_error, near_edge, mixed_r — assurance
with the whole pilot fit parametric-bootstrapped. Means over
recommended pilots; gaps decompose reported − oracle into
Monte Carlo noise in the pick (reported − fresh),
pilot-error/selection (fresh − truth-centred) and estimand
(truth-centred − oracle: assurance averages over pilot
uncertainty, the bar reads one fixed truth).

| regime | reported | fresh | truth-centred | oracle | realised | MC noise | selection | estimand | components-fixed |
|---|---|---|---|---|---|---|---|---|---|
| balanced | 0.842 | 0.793 | 0.719 | 0.871 | 0.843 | +0.049 | +0.074 | −0.152 | — |
| high_seed_share | 0.843 | 0.727 | 0.715 | 0.918 | 0.871 | +0.117 | +0.012 | −0.203 | — |
| mixed_r | 0.838 | 0.758 | 0.747 | 0.927 | 0.961 | +0.081 | +0.011 | −0.180 | +0.008 |
| near_edge | 0.832 | 0.771 | 0.570 | 0.178 | 0.083 | +0.062 | +0.201 | +0.392 | +0.008 |
| opposite_side | 0.834 | 0.738 | 0.685 | 0.492 | 0.568 | +0.096 | +0.053 | +0.192 | +0.013 |
| pilot_error | 0.838 | 0.751 | 0.685 | 0.712 | 0.702 | +0.087 | +0.066 | −0.027 | +0.003 |

Findings, against the hypotheses written before the diagnosis:

- **Monte Carlo noise in the pick is the largest uniform
  term: +0.05 to +0.12 in every regime.** Fresh re-pricing of
  the recommended design lands at 0.73–0.79 everywhere: the
  cheapest-design-over-0.80 rule, priced at 12 draws x 20
  studies, systematically selects designs whose assurance is
  below target. Supported.
- **The estimand gap flips sign at the band edge.** Truth
  comfortably inside the band: assurance averaging is
  conservative (−0.15 to −0.20; why balanced, high_seed_share
  and mixed_r pass or overshoot). Truth near the edge:
  optimistic and large (near_edge +0.39, opposite_side
  +0.19); at truth 1.22 the oracle decisive rate of the
  recommended designs is 0.18 — no grid design decides there,
  and assurance averaging cannot see it. Supported; this is
  definitional, not a simulation defect.
- **Selection on a lucky pilot is real, second-order except
  near_edge** (+0.20 there; +0.01 to +0.07 elsewhere).
- **Pilot SE too small: not supported.** Standardised pilot
  error SD 0.94–1.09 across regimes; 90% interval coverage
  0.85–0.93, with the failing regimes at 0.88
  (opposite_side) and 0.925 (pilot_error). No SE inflation.
- **Variance components held fixed: not supported.**
  Bootstrapping the whole pilot fit moves assurance by
  +0.003 to +0.013. No parametric bootstrap of components.
- The shipped defaults were never validated (validation:
  12x20 sims, 4x2 grid; shipped: 25x8, 10x9 grid). This
  round validates the shipped defaults exactly, or ships
  the validated settings.

### The fix (planner, v0.5.0)

Chosen from the diagnosis; nothing else changes. Estimator,
gate, assurance definition (draws from the pilot's sampling
distribution, studies read with the shipped gate) and
wrong-verdict pricing are unchanged.

1. **Analytic pre-screen, simulate the shortlist.** Analytic
   assurance (closed form, already in the planner) is
   computed for every grid design. The shortlist is the 12
   cheapest designs with analytic assurance at least
   target − 0.20; if none qualifies, the 4 designs with the
   highest analytic assurance. Only the shortlist is
   simulated (shipped shape: 25 draws x 8 studies, common
   draws across designs). The design table lists the
   simulated shortlist; analytic assurance is reported for
   every shortlisted design alongside. A cheapest-reaching
   design excluded by the screen makes the recommendation
   larger, never smaller; the slack is frozen here, not
   tuned on results.
2. **Independent re-pricing of the recommendation.** The
   picked design (cheapest shortlisted with simulated
   assurance at least target, as now) is re-priced on
   independent fresh draws and studies (50 draws x 20
   studies). The reported assurance and wrong-verdict
   probability are the re-priced values, with their Monte
   Carlo SEs. If the re-priced assurance is below target,
   step up to the next-cheapest shortlisted design whose
   pick-simulation assurance reached target and re-price it
   independently; at most 3 step-ups. If no stepped design
   confirms, the last stepped design stands as the
   recommendation with its re-priced assurance printed and
   the status stating the target was not confirmed on
   re-pricing. Best-design (no design reaches target) is
   also re-priced before reporting.
3. **Two-stage is the default recommendation.** The
   recommendation presents the two-stage pipeline (stage-1
   design, re-plan with `plan_stage2`, verdict on all data)
   as the recommended route; the one-stage design is
   reported alongside. Projected width for the two-stage
   route is the width at the recommended (combined) design.
4. **Band-edge warning.** When the pilot's 90% interval for
   the spread ratio crosses either equivalence bound, the
   plan carries a warning, in the dict and the rendering:
   the truth may sit near the band edge, assurance averages
   over ratios the pilot cannot rule out, and a decisive
   verdict may not come at any affordable size.
5. Quick mode keeps its shape for the pick simulation
   (10 draws x 5 studies), shortlist cap 8, re-pricing
   20 draws x 10 studies, and stays labelled approximate
   with Monte Carlo SEs printed. Quick mode is not part of
   this validation; the validated configuration is the
   shipped default.

### Validation design (frozen before code and run)

- Regimes: the six v0.3.0 regimes, definitions unchanged.
  Fresh seed bases, no series reused: pilot base 20710101,
  study base 20710501, same spawn structure as v0.3.0.
- Estimand: whole pipeline over pilot draws, both pipelines
  per replication (one-stage realised study; two-stage
  stage-1 + re-plan + combined read), as v0.3.0.
- Planner settings are the shipped defaults exactly:
  `plan_study` and `plan_stage2` called with default
  arguments (grid, draws, studies, target 0.80, planner gate
  bootstrap 500). Realised studies read with the shipped
  gate at its default n_boot = 1000.
- M = 500 pilots per regime. Judged cell: at least 50
  recommendations. Recommendation rate and band-edge
  warning rate reported per regime (diagnostics, not bars).
- Power, recorded honestly: at v0.3.0 recommendation rates
  (0.24–0.54) M = 500 gives 120–270 recommended pilots per
  cell, realised-rate SE 0.025–0.04; the 0.05 bar slack is
  roughly 1.3–2 SE. Cells near the boundary can pass or
  fail on noise; the rule below is frozen regardless.
- Compute: per-replication cost measured after
  implementation, before the run; sharded by regime,
  resumable per-replication logs, watchdog relaunches
  stalled shards. No result-dependent stopping.

### Bars and decision rules (frozen)

Per judged cell (regime x pipeline):

- **Decisive:** realised decisive rate at least mean
  reported (re-priced) assurance minus 0.05. The two-stage
  cell is read against the original plan's reported
  assurance — the promise the user acted on.
- **Wrong verdict:** rate at most 0.08, over all M pilots,
  every cell judged or not.
- **Width:** |mean realised width − mean projected width| /
  mean projected width at most 0.12; two-stage projected
  width is the width at the recommended design.

Near-edge reading, decided now: near_edge is read by the
same bars if judged. The recorded expectation is that a
calibrated planner mostly declines to recommend there
(oracle decisive 0.18 at the v0.3.0 recommended designs); if
it recommends at least 50 times and fails the decisive bar,
that is a failure like any other, with no special pleading.
The bar's wording stands as written: assurance averages over
pilot uncertainty while the realised rate reads one fixed
truth, and near the band edge the two cannot match exactly
even with no selection — the 0.05 slack and the decline-to-
recommend behaviour are how the design answers that, not a
bar exemption.

Fallback, written before the run: if any judged cell fails
the decisive bar, the recommendation stays **experimental**
and the planner output, README and VALIDATION.md name the
failing regimes, as now. Only if every judged cell passes
all three bars does the experimental label come off. No
re-tuning after the results: any further fix iteration
needs a new frozen design, fresh seeds, and this section's
successor written before its run. Planner code is pushed to
GitHub before the validation run starts, so the tested code
is the public code (missed in v0.3.0).

### Addendum (2026-12-12, before the validation run)

Written after a review of the frozen section above and
before any validation replication has run. Disclosure: the
planner code implementing the frozen design was pushed
(GitHub 42d0682) shortly before this addendum was drafted,
so the addendum does not precede every code push; it does
precede the validation run and the revised code that
implements it, which is pushed before the run starts. The
review's prediction, recorded so the result can be read
against it: as frozen above, the fix removes only the Monte
Carlo pick-noise term (+0.05 to +0.12). The estimand term
(near_edge +0.39, opposite_side +0.19) and the selection
term (+0.20, +0.05) remain, because re-pricing reuses the
same pilot. near_edge would be judged (48/200 recommended
in v0.3.0, about 120 at M = 500, floor 50), with realised
decisive about 0.08–0.21 against a bar near 0.72–0.77;
opposite_side realised about 0.57–0.64 against a similar
bar. The run as frozen would very likely end experimental.
Three changes follow. Bar formulas, M = 500, seed bases,
the fallback and no-re-tuning-after-results are unchanged
from the frozen section.

**A2. Band-edge gate: price at the edge.** When the pilot's
90% interval for the spread ratio crosses either
equivalence bound, a design may be recommended only if its
edge assurance also reaches the target. Edge assurance is
the assurance construction with draws centred at the bound
nearer the pilot centre (log scale), the pilot SE
unchanged, the same standardised draws as the pick
simulation, priced at the pick-simulation shape. The pick
is the cheapest shortlisted design whose pick-simulation
assurance reaches the target and, when the gate triggers,
whose edge assurance also reaches it. If no shortlisted
design passes both, there is no recommendation; the best
design is reported with its edge assurance as information.
Four things stated plainly, as required: (i) this brings
back a conservative centre of the kind v0.3.0 dropped —
deliberately, and only as a gate, because the diagnosis
shows the estimand gap is concentrated at the edge;
(ii) it jumps when it triggers: the draw centre can move
up to 1.645 pilot SEs as the interval starts to cross;
(iii) it is still optimistic in near_edge, where the truth
(1.22) sits about 0.024 in log from the bound (1.25), so
edge-centred draws are easier than the truth there;
(iv) the assurance reported for a gated pick is the
independent third pricing at the pilot centre (item B),
not the edge assurance; edge assurance is reported
alongside as the gate value.

Trigger rates, estimated from the v0.3.0 logs (no new
simulation): interval crosses a bound in 0.64 of balanced
pilots (0.35 among recommended), 0.95 high_seed_share
(0.92), 0.88 mixed_r (0.81), 0.93 near_edge (0.69), 0.99
opposite_side (0.99), 0.98 pilot_error (0.95). The
alternative A1 (decline whenever triggered) was rejected
because it would leave about 70/200 balanced, 20/200
mixed_r and at most 15/200 elsewhere recommended — the
planner would decline for roughly nine pilots in ten in
five regimes and the validation would judge almost
nothing. Trigger rate per regime is reported as a
diagnostic in the run.

**B. Third, independent pricing for the reported number.**
Accept/step-up decisions use the re-price as frozen. The
assurance and wrong-verdict numbers shown to the user, and
compared against the bars, come from a further independent
pricing of the final design on new draws and studies (same
50 x 20 shape), with its Monte Carlo SE. Decision and
reported number never share draws. This removes the
step-up reporting bias: stepping up until a re-price
reaches 0.80 and reporting that same re-price overstates
assurance by about +0.02 to +0.03 at re-price MC SE
0.03–0.045, half the bar slack. Stated openly: B lowers
reported assurance by about that amount, so the decisive
bar drops by the same amount.

**C. What counts as a recommendation.** A pick that fails
every re-price (target not confirmed) does not count as a
recommendation for the 50 floor or the decisive bar; it is
reported like best-design (no recommendation), and its
rate is reported per regime. Stated openly: A2 and C
remove recommendations and can push near_edge below the
50 floor. near_edge's realised decisive rate is therefore
always reported, judged or not, and falling below 50 is
read against the expectation below, not treated as an
escape from the any-judged-cell-fails rule.

**D. Expectation, stated before the run.** balanced:
recommends often, mostly ungated or lightly gated, larger
designs than v0.3.0, realised decisive at or above the
reported assurance (estimand term conservative there).
high_seed_share, mixed_r: gate triggers in most pilots;
recommendations fewer and at larger designs; mixed_r's
caution deepens. pilot_error: gate almost always on;
recommendation rate falls, designs larger; the cell is
the closest call. opposite_side: gate almost always on;
recommendations much fewer and larger, possibly below the
judged floor; if judged, realised decisive is expected
near the bar, not clearly above it. near_edge: mostly no
recommendation (gate fails or re-price unconfirmed);
realised decisive among the few recommendations still
expected below reported assurance, because edge pricing
remains optimistic there (item A2(iii)). If near_edge is
judged and fails, or any other judged cell fails, the
recommendation stays experimental with failing regimes
named, and there is no further fix this round.

## Planner redefinition validation (v0.6.0) — design, bars and rules, frozen before code push and run

Frozen 2026-12-23, after the v0.5.0 validation completed and was
diagnosed, and before the v0.6.0 code is pushed and before any
v0.6.0 validation replication is run. This section is pushed alone
first; the code follows in a separate push; the run starts only
after both.

### What v0.5.0 showed (disclosure)

3,000 replications, recommendations 0-12 per 500 pilots per regime,
no judged cells; the summariser's `experimental_stays: false` was
vacuous (empty judged and failed lists), not a pass, and the
experimental label stayed. Diagnosis from the logs: the best grid
design's reported averaged assurance had median 0.68-0.72 in every
regime and only 4-10% of pilots had any design reaching the 0.80
averaged target, so the target was unreachable in over 90% of
pilots before any other layer applied; the band-edge gate
(bound-centred assurance >= 0.80, triggered in 63-98% of pilots)
double-counted the averaging over pilot uncertainty; confirmation
pricing blocked 61 picks in total and was not the main blocker
except in balanced. Wrong-verdict rates were near zero (maximum
0.004 against the 0.08 bar). The thresholds below are informed by
that diagnosis — disclosed openly, not hidden. Validation uses
fresh seed bases (below); v0.5.0 logs are never re-used as
validation evidence, and no threshold is tuned on v0.6.0 results.

### The redefinition (plain sentence)

Recommend the cheapest grid design with at least 80% decisive
chance if the pilot ratio is right AND at least 70% decisive chance
averaging over ratios the pilot cannot rule out; otherwise decline
and say why. The headline promise is the 70% averaged figure
("about 7 in 10 decisive, averaging over ratios the pilot cannot
rule out — plan a top-up"); the 80% centre figure is an auxiliary
filter, never the headline. The averaging centre is the pilot
estimate. There is no band-edge gate: edge assurance and the
band-edge warning are diagnostics only and never block a
recommendation. Confirmation: the pick is re-priced on 1,000 fresh
independent draws (one simulated study per draw); it counts as a
recommendation only if confirmed averaged assurance >= 0.68 and
pooled screen+confirm averaged assurance >= 0.70, with at most
three step-ups to the next-cheapest design that passed the joint
screen rule in the pick simulation (25 draws x 8 studies per
shortlisted design at shipped defaults); each step-up candidate
gets its own fresh 1,000-draw confirmation, and pooled assurance
is the study-count-weighted mean of screen and confirmation
assurance. An unconfirmed pick is reported like the best design,
not as a recommendation. The reported averaged assurance is a
further independent 1,000-draw pricing of the final design, so
the confirmation decision and the reported number never share
draws; hierarchical calibration compares realised decisive
against that reported number. Output always carries both numbers, the
assurance-vs-cost curve with thresholds marked, the grid ceiling,
edge assurance with the band-edge warning, a warning when 0.80
averaged assurance is unreachable in the grid,
and, on decline, the reason and remedy. Averaged target 0.80
remains available opt-in with the ceiling warning; the shipped
default averaged target is 0.70 and the shipped centre filter is
0.80. The recommendation stays labelled experimental until this
validation passes every bar below.

### Preflight (exploratory, not evidence)

Go/no-go before freezing: projected interior-regime recommendation
rate under the joint rule >= 0.20, else do not freeze or run and
ship curve-only experimental. Exploratory analysis 2026-12-23
(labelled exploratory, discarded/logged pilots only): exact
analytic averaged assurance over the 3,000 logged v0.5.0 pilots
(pilot ratio and SE per pilot; design SE scaled by
sqrt(n_pilot/n) with R-effect factor a in {0, 1, 3}, a = 0 worst
case; full default grid to n = 2400). Confirmation and shortlist
cuts are not estimated by this preflight; the -0.05 sensitivity
is the stated allowance for them and for the analytic-vs-
simulated gap. Joint-rule
grid eligibility, worst-case R-effect: balanced 0.778,
high_seed_share 0.476, mixed_r 0.608; with a pessimistic -0.05
correction to analytic averaged assurance: 0.698 / 0.264 / 0.474 —
all above 0.20. At -0.10 high_seed_share falls to 0.08 (recorded
limit). This is a grid-eligibility upper bound, not a
shipped-pipeline rate. Verdict: GO.

### Validation design (frozen)

Shipped defaults exactly: averaged target 0.70, centre filter
0.80, costs 1.0 per unit and 0.1 per draw, n grid (100, 150,
200, 300, 400, 600, 800, 1200, 1600, 2400), R grid (2, 3, 4, 5,
8, 10, 15, 20, 30), pick simulation 25 draws x 8 studies,
confirmation and reported pricing 1,000 draws x 1 study, gate
bootstrap 500 in pricing and 1,000 in realised reads. Primary pipeline: two-stage (stage 1 at
the plan's stage-1 design, re-plan with plan_stage2 full refit,
stage 2, combined read with the shipped gate). One-stage pipeline
(recommended study read directly) is descriptive only and carries
no pass/fail bar. Per replication: fresh pilot, plan, then the
pipelines above; verdict correctness is read against the true
ratio (accept is wrong when the truth is outside [0.80, 1.25],
refine is wrong when the truth is inside). Wrong-verdict and
decisive bars below are computed among recommended pilots on the
primary pipeline unless stated otherwise; all-pilot wrong rates
are also reported. Per-design centre and averaged values from the
plan's assurance curve are logged on every replication so
comparator eligibility and chosen design (centre-only >= 0.80,
averaged-only >= 0.70) can be derived offline on the same
pilots; comparator realised outcomes are not simulated and no
comparator decisive claim is made. Joint utility (recommended
and decisive and correct and realised width within 12% of
projected, per pilot) is reported for the shipped rule.
Comparators and joint utility are secondary and are not pass
gates. Edge-warning rate is reported by regime.

Fresh seed bases, never used before: pilot base 21710101, study
base 21710501. Per (regime j, replication m): pilot chain
SeedSequence(21710101 + 100000*j + m).spawn(3) — [0] pilot data
(and, in the hierarchical regime, the true-ratio draw first),
[1] plan seed, [2] re-plan seed; study chain
SeedSequence(21710501 + 100000*j + m).spawn(2) — [0] study data
(one-stage, then stage 1, then stage 2, sequentially), [1]
bootstrap seed of the realised reads. Regime indices: 0 balanced,
1 high_seed_share, 2 mixed_r, 3 near_edge, 4 opposite_side,
5 pilot_error, 6 hierarchical, 7 perturbation. Seeds depend only
on (regime, m), so shards are resumable and order-independent.

Regimes 0-5 keep their v0.5.0 population and pilot definitions
exactly (balanced ratio 0.90 pilot 200x5; high_seed_share 1.10,
seed SD 2.00, pilot 200x4; mixed_r 0.90, pilot 200 mixed-R half
R=1 half R=5; near_edge 1.22 pilot 200x5; opposite_side 0.85
pilot 120 mixed-R; pilot_error 1.15, seed SD 1.50, pilot 100x5;
real tau 1.00 throughout, sim tau = true ratio, seed SDs as
v0.5.0).

- Hierarchical calibration regime (j=6): real tau 1.00, seed SD
  1.00 both sides, pilot 200x5. True log ratio theta drawn per
  replication from a predeclared mixture, not identical to the
  planner's averaging distribution: with probability 0.50
  interior, theta ~ Uniform(-0.15, 0.15); with probability 0.30
  near-edge, theta = sign * Uniform(0.17, log 1.25); with
  probability 0.20 outside, theta = sign * Uniform(log 1.25,
  0.35); sign randomised equally. Sim tau = exp(theta). Draw
  order from pilot chain [0]: component uniform, sign uniform
  (near-edge and outside only), magnitude uniform, then pilot
  data; populations are normal unit effects and normal seed
  noise as in the fixed regimes. The 0.15-0.17 gap between
  interior and near-edge ranges is intentional. Reporting strata
  by log-distance to the nearer bound: inside by >0.05, inside
  within 0.05, outside. 800 outer replications; if recommendations < 250,
  extend on recommendation count only, outcomes uninspected,
  until recommendations reach 250 or 1,200 replications,
  whichever first.
- Five fixed regimes (balanced, high_seed_share, mixed_r,
  opposite_side, pilot_error): inverse sampling to 125
  recommendations per regime, cap 625 replications per regime,
  stopping on recommendation count only, outcomes uninspected
  while running. Replications run in increasing m order within
  each regime (parallelism is across regimes, never within), so
  the stopping point is deterministic; reaching 125
  recommendations exactly at the 625th replication is not a
  cap-hit.
- near_edge (j=3): fixed 500 replications, judged by a
  calibration bar (below), not by a decline bar: under a 70%
  averaged promise a near-edge recommendation can be honest, so
  silence is not the behaviour being tested. Realised decisive
  rate is always reported.
- Held-out perturbation regime (j=7, exploratory, no bar):
  balanced population (ratio 0.90) with a half-size pilot,
  100x5 instead of 200x5; fixed 300 replications, reported
  exploratory. The validated claim, if bars pass, is scoped to
  the tested regimes.

### Bars (frozen; primary pipeline, among recommended)

- Hierarchical: realised decisive >= 0.70;
  |realised decisive - mean predicted averaged assurance| <= 0.07;
  wrong-verdict <= 0.08. Fewer than 250 recommendations at the
  1,200 cap leaves the primary unjudged, which counts as failure
  under the kill switch.
- Five fixed regimes: utility (recommendation rate) >= 0.20 in
  the interior three (balanced, high_seed_share, mixed_r) — a
  cap-hit (625 replications before 125 recommendations) in an
  interior regime is a utility failure blocking label removal,
  regime named; a cap-hit in opposite_side or pilot_error leaves
  its 0.60 floor judged on the recommendations obtained (at
  least 50 required, else unjudged and failure under the kill
  switch) and is reported as a utility warning, not a utility
  bar; pooled realised decisive >= 0.70; per-regime realised
  decisive floor >= 0.60 in each of the five; pooled wrong
  <= 0.08 and no regime wrong > 0.12; width within 12% in each
  of the five regimes, where width error is |mean realised
  width - mean projected width| / mean projected width among
  recommended, projected width at the recommended design.
- near_edge: realised decisive >= 0.70; wrong-verdict <= 0.08;
  realised decisive always reported. Fewer than 50
  recommendations leaves this bar unjudged, which counts as
  failure under the kill switch.
- The experimental label comes off only if every bar above
  passes. An independent checker reproduces the summary from the
  logs before any label change.

### Kill switch (pre-committed)

Any bar failure, cap-hit, or unjudged primary: the experimental
label stays, failing regimes are named in the docs, and the
single-recommendation planner dies to curve-only output. No third
redesign without demand evidence from real users. No re-tuning on
results, and no re-running with different seeds to chase a pass.

### Size, power and runtime

Expected replications: hierarchical 800, five fixed regimes
about 360 each at projected recommendation rates (cap 625 each),
near_edge 500, perturbation 300 — about 3,400 expected, worst
case 1,200 + 5x625 + 500 + 300 = 5,125. Power basis: 125
recommendations give SE 0.044 at the 0.60 floor; hierarchical
about 250 recommendations give SE 0.029, so the 0.07 calibration
bar is about 2.4 SE; near_edge at projected recommendation rates
gives roughly 200 recommendations, SE about 0.032 at 0.70. Below
these counts the work would be labelled exploratory and no
pass/fail rule frozen; the caps above are the frozen remedy.
Runtime at the v0.5.0 mean of 419 s per replication: about 16.5
core-days expected, about 12.5 days wall at observed throughput
with a watchdog (at most 3 shards, rotation); worst case about
25 core-days, about 19 days wall. Per-replication runtime under
the new pricing is measured in a labelled smoke run on discarded
seeds before launch and reported; the smoke run is not counted.

### Expectation, stated before the run

Interior regimes recommend often (preflight upper bounds
0.48-0.78, shipped-pipeline rates expected lower but above the
0.20 utility bar); realised decisive is expected near or above
0.70 in balanced and mixed_r and closest to the bar in
high_seed_share and pilot_error, where pilot uncertainty is
largest. opposite_side is expected to recommend less often than
the interior three and to be a close call on the 0.60 floor.
near_edge is expected to recommend in a substantial minority of
pilots (analytic eligibility 0.512) with realised decisive the
closest call against 0.70, because pilot-consistent ratios there
straddle the bound. Hierarchical calibration is expected within
the 0.07 bar if the averaged estimand is honest; the outside
stratum is where wrong-verdict risk concentrates. If these
expectations are wrong in the direction of the bars, the kill
switch applies as written, with no special pleading.

### Execution amendment (2026-12-24, before any outcome inspected)

Execution venue and stopping granularity only; no bar, seed,
regime, threshold, estimand or kill-switch change. The run began
on a single small VM (at most 3 shards); observed throughput
projected about 12 more days. Remaining replications move to
GitHub Actions on this public repository, at most 10 concurrent
jobs. Each replication is deterministic from its (regime, m) seed
pair under the same planner code (ec048f4, unchanged by this
amendment; the runner gains only a block-mode entry point) and
pinned dependencies matching the VM run (Python 3.12,
numpy 2.5.5, pandas 3.1.2, scipy 1.18.1), so venue and order
cannot change its result; the runtime fields
plan_runtime_seconds and rep_runtime_seconds may differ.

Wave stopping replaces rep-by-rep stopping for the count-based
regimes. Waves are predeclared absolute m intervals, counted only
at wave boundaries, every replication in a completed wave
included (overshoot included, never trimmed):

- Five inverse regimes: waves [0, 250), [250, 500), [500, 625).
  After each completed wave, stop if recommendations >= 125;
  the 625 cap and all bars are as frozen. A cap-hit is judged
  exactly as frozen (625 replications before 125
  recommendations).
- Hierarchical: m in [0, 800) first; if recommendations < 250 at
  800, extension waves [800, 1000), then [1000, 1200), stopping
  at a wave boundary once recommendations >= 250, cap 1,200 as
  frozen.
- near_edge [0, 500) and perturbation [0, 300) are fixed counts,
  sharded by m-range directly.

Within a wave, jobs run disjoint (regime, m-block) ranges and
return per-replication JSONL logs, merged by (regime, m). A wave
is complete only when every m in its interval is present exactly
once after de-duplication; missing m values are re-run, never
skipped. Exactly one copy of each (regime, m) is kept; extra
copies are rejected only after mechanical equality of all
non-runtime fields, and any mismatch is a hard error, not a
silent choice (mechanical equality checking at merge is not
outcome inspection). Replications already logged on the VM
before this amendment (226 across the eight regimes at
2026-12-24 08:56 EST, m contiguous from 0 in each regime) are
kept and form part of their waves; the VM shards may keep
running until Actions output is verified, and any overlap is
resolved by the duplicate rule above. The next wave for a regime
launches only after its boundary count. Counts and the summary
include only m below the stopping wave's end for that regime;
any replication logged beyond it (for example by a VM shard
running ahead) is kept in the log but never counted, so no
denominator depends on timing. Denominators are stated plainly:
utility uses replications in completed waves (250, 500 or 625);
among-recommended bars use every recommendation in completed
waves, which can exceed 125 per inverse regime and 250 in the
hierarchical extension; pooled decisive and pooled wrong over
the five fixed regimes are the equal-weight mean of the five
per-regime rates, preserving the frozen equal-125 weighting
rather than weighting by overshoot recommendation counts.
Wave width 250 for the inverse regimes is coarser than the
125-wide example in the execution plan and intentionally trades
extra parallel replications for fewer sequential rounds.
Recommendation counts are read only at wave boundaries to apply
the stopping rule; decisive, wrong-verdict and assurance
outcomes are not inspected until every regime is complete. The
summary, bars and kill switch then apply exactly as frozen
above, with the pooled definition as stated here.

## Joint-rate subgroup/battery simulation (2026-12-30)

Frozen design JOINT_SUBGROUP_DESIGN.md pushed before the run
(75f6a97); runner run_joint_subgroup.py; 8,800 replications
(12 subgroup regimes x 600, 4 battery regimes x 400),
resumable JSONL logs in joint_subgroup_logs/, summary in
joint_subgroup_summary.json, independently recomputed by a
fresh checker with zero count/rate differences. Bar 1
(any-cell-wrong upper Wilson bound <= 10% inside/outside)
passed at <= 0.95% everywhere; bar 2 triggered (edge
any-accept 33.8% at k=8, 55.8% in 16-cell batteries), so no
family verdict is offered and docs state the measured edge
rates. Full table in VALIDATION.md.
