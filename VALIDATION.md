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
| reference_summary_percentile | 0.85 | 1000 | 0 | 89.6% (1.0) | 0.0% | in band in this run; the label was settled by the fresh-seed M = 4000 run below (89.3%), and the mode is now labelled coverage-validated in the tested regime shape |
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

## Reference-summary label run (M = 4000, fresh seeds)

The reference-summary percentile interval first measured
87.7% coverage at nominal 90% (M = 1000), just outside the
[88%, 92%] band, and shipped labelled not coverage-validated.
The confirmatory run measured 89.6% (M = 1000), in band, but
the label was left unchanged. A rule written and pushed
before the run (tests/recovery/RESULTS.md) settled it: same
regime, M = 4000, fresh base seed 20281210, suite bars —
coverage in [88%, 92%], refusals at most 5%, wrong-decisive
at most 2% — flip the label only if all three pass.

Result: produced 4000/4000, refused 0, coverage 89.3%
(MC SE 0.5), wrong-decisive 0.0%. All three bars pass, so
the mode's output now labels the interval coverage-validated
in the tested regime shape (reference n = 400, sim 200 units
x R = 5, near-Gaussian unit effects). Small reference samples
are outside the measurement; the output note says so.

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

One correction, added in v0.3.0: the 5–9% figure above
covers only the two v0.2.0 uniform-R regimes. The v0.2.2
run later measured a uniform-R width 13.3% too narrow
(near_edge at level 0.70 — the first anti-conservative
miss, outside the 12% bar), and the mixed-R pilots
overstated widths by about 18–19% (conservative
direction). The standing claim is therefore narrower:
projected widths are usually within about 5–9% from
uniform-R pilots but can miss in both directions.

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
mixed-R pilot by the amount measured here. (corrected in
v0.3.0 — a uniform-R pilot in v0.2.2 also produced a
width 13.3% too narrow; see the v0.2.2 section below and
the correction in the v0.2.0 section.) The three
no-recommendation regimes are reported as outcomes, not
smoothed over: from pilots of 100–200 units per side, the
conservative simulated projection often cannot promise a
decisive verdict at the 0.80 target anywhere in the default
grid, and the planner declines rather than pricing a design
off the pilot's point read. Full record:
tests/recovery/RESULTS.md and
planner_validation_results_v021.json.

One correction of emphasis, added in v0.2.2: the mixed-R
pass shows the recommendation is **safe**, not that the
projection is well calibrated. In that regime the
conservative ratio was 0.732 — below the 0.80 lower band
edge — so the planner sized the design (n = 1200, R = 8,
the largest in the grid) for a REFINE verdict. The true
ratio was 0.90, inside the band, and the fresh studies
were decisive the other way: 978 accepts, 22 abstentions,
no refines. The realised rate (0.978) overshot the 0.80
target by 0.178 — the design was far larger than a
decisive verdict at the truth required. A projection that
prices the wrong side of the band and still clears its
bar because the truth happens to be decisive in the
opposite direction has demonstrated safety under pilot
error, not calibration. The v0.2.2 validation therefore
reports, per regime, the accept/refine split and the
oversizing alongside the realised rate.

## Study planner round validation (v0.2.2, M = 1000)

Design, bars and the level decision rule were written
into the suite RESULTS.md, committed on their own, and
pushed to GitHub on their own before any replication ran
(GitHub bars commit 5776f70d, 2026-12-08T03:21:37Z; a
seed-series correction followed in 31ede8d2, also before
the run — the first-named seed arithmetic collided with
the v0.2.1 streams). Three regimes, each read at both
conservative levels (0.80 and 0.70) on the same pilot;
per regime × level, M = 1000 fresh studies at the
recommended design — or, where none was recommended, at
the best design — read with the shipped F1 gate. Bars:
realised decisive rate at least 0.75 wherever a design
was recommended; width within 12% at every measured
design; the default level moves to 0.70 only if 0.80
fails the decisive bar somewhere it recommends and 0.70
passes everywhere it recommends.

| regime | level | pilot (true) | conservative | design (status) | projected decisive (± SE) | realised decisive (± SE) | accept / refine | oversizing | width |
|---|---|---|---|---|---|---|---|---|---|
| opposite_side (mixed-R pilot) | 0.80 | 0.459 (0.85) | 0.552 | n = 100, R = 4 (recommended) | 0.835 (0.026) | 0.058 (0.007) | 39 / 19 | −0.742 | FAIL 19.1% |
| opposite_side | 0.70 | 0.459 (0.85) | 0.515 | n = 100, R = 4 (recommended) | 0.900 (0.021) | 0.065 (0.008) | 41 / 24 | −0.735 | FAIL 19.4% |
| near_edge (true 1.22) | 0.80 | 1.201 (1.22) | 1.277 | n = 2400, R = 20 (best, grid edge) | 0.275 (0.032) | 0.320 (0.015) | 318 / 2 | −0.480 | pass 11.8% |
| near_edge | 0.70 | 1.201 (1.22) | 1.248 | n = 300, R = 8 (best) | 0.165 (0.026) | 0.124 (0.010) | 101 / 23 | −0.676 | FAIL 13.3% |
| pilot_error | 0.80 | 0.982 (1.15) | 0.881 | n = 1200, R = 5 (recommended) | 0.800 (0.028) | 0.643 (0.015) | 643 / 0 | −0.157 | pass 8.8% |
| pilot_error | 0.70 | 0.982 (1.15) | 0.918 | n = 400, R = 15 (recommended) | 0.830 (0.027) | 0.432 (0.016) | 429 / 3 | −0.368 | pass 5.2% |

Wrong-verdict rates, stated explicitly: all six
regime × level truths sit inside the band, so every
refine verdict was a wrong verdict. The rates (refines
per 1000 fresh studies, recovered from
planner_validation_results_v022.json) are: opposite_side
19 at level 0.80 and 24 at level 0.70; near_edge 2 at
0.80 and 23 at 0.70; pilot_error 0 at 0.80 and 3 at
0.70. The table's refine column is this count — the
accept / refine splits in the table (39/19, 41/24,
318/2, 101/23, 643/0, 429/3) are the same numbers.

The decisive bar **failed in every regime × level where
the planner recommended a design** (four of four). In
opposite_side the drawn pilot read −2.8 SEs from the
truth, the conservative centres sat far below the band,
and the cheapest design the projection priced as
decisive-by-refine at those centres — n = 100, R = 4,
not the smallest grid design (100 x 2 and 100 x 3 were
in the grid and cost less) — while studies at the truth
mostly abstained: the conservative centre insures against a
pilot reading flatteringly toward the near edge, not
against a pilot reading far past the far side. In
pilot_error the pilot read −1.2 SEs the other way and the
projection still overstated (0.80 → 0.64 at the 0.80
level; 0.83 → 0.43 at 0.70, whose milder centre chose a
much smaller design and fell further short). The level
decision rule, applied as written, keeps the default at
0.80: 0.70 failed everywhere 0.80 did. Where the planner
declined (near_edge, both levels), it declined correctly —
realised rates at the best designs were 0.32 and 0.12 —
and the new output (best design with its SE, the
grid-edge flag, the marked extrapolation) was exercised
as designed, including an extrapolation that returned
None where the centre sits on the band edge and the
priced size passes the ladder cap. Widths passed in
three of six measured designs; the opposite_side misses
repeat the mixed-R pattern (projected overstates,
conservative direction), and the near_edge 0.70 miss
(13.3%) is the first in the other direction. The shipped
label, carried in the README and the planner's own
output: a recommended design is the cheapest the
projection prices as decisive, and in this validation
that projection was optimistic in every recommending
regime — a recommendation can be too big or too small:
v0.2.1 overshot (realised decisive rate 0.978 at a 0.80
target, on the largest grid design), and v0.2.2
undershot in every recommending regime, so neither
"floor" nor "promise" alone is the right label. Full
record: tests/recovery/
RESULTS.md and planner_validation_results_v022.json.

## Study planner rebuild validation (v0.3.0, M = 200)

The planner was rebuilt rather than patched again:
the single-centre projections (point-based in v0.2.0,
conservative-centre in v0.2.1/0.2.2) are replaced by
ASSURANCE — for each design, the true log ratio is
drawn from the pilot's sampling distribution (normal,
centred at the pilot's estimated log ratio with its
influence-function SE), studies are simulated at each
drawn ratio from the pilot's fitted variance
components and read with the shipped gate, and the
decisive probability is averaged over draws. Each
design also reports a wrong-verdict probability under
the same averaging. A two-stage option ships alongside:
plan_study returns a stage-1 design (the recommended
design's R, half its units per side, at least the gate
floor), plan_stage2 refits on stage-1 data and sizes
stage 2, and the final verdict reads all the data with
the shipped gate. Design, bars and decision rules were
frozen in tests/recovery/RESULTS.md, committed on
their own and pushed to GitHub on their own before the
run (GitHub bars commit 0516ccb6). Validation settings:
grid n in (100, 250, 600, 1500), R in (4, 10); 12
assurance draws x 20 studies per design; planner gate
bootstrap 500; realised studies read with the shipped
F1 gate at n_boot = 1000; M = 200 fresh pilots per
regime x pipeline, run once, nothing re-tuned. Bars:
decisive — realised decisive rate at least the mean
reported assurance minus 5 points, per judged cell
(judged = at least 50 of 200 pilots recommended);
wrong-verdict — realised rate at most 0.08 over all
200; width — mean realised width within 12% of the
mean projected width.

| regime | pipeline | recommended / 200 | mean reported assurance | realised decisive (± SE) | decisive bar | wrong-verdict (bar 0.08) | width diff (bar 12%) |
|---|---|---|---|---|---|---|---|
| balanced | one-stage | 108 | 0.842 | 0.843 (0.035) | pass | 0.000 pass | 1.1% pass |
| balanced | two-stage | 108 | 0.842 | 0.972 (0.016) | pass | 0.000 pass | 9.6% pass |
| high_seed_share | one-stage | 62 | 0.843 | 0.871 (0.043) | pass | 0.000 pass | 0.5% pass |
| high_seed_share | two-stage | 62 | 0.843 | 0.968 (0.022) | pass | 0.000 pass | 3.9% pass |
| mixed_r | one-stage | 103 | 0.838 | 0.961 (0.019) | pass | 0.000 pass | 4.0% pass |
| mixed_r | two-stage | 103 | 0.838 | 0.961 (0.019) | pass | 0.000 pass | 2.9% pass |
| near_edge | one-stage | 48 | 0.832 | 0.083 (0.040) | not judged (< 50) | 0.000 pass | 0.2% pass |
| near_edge | two-stage | 48 | 0.832 | 0.208 (0.059) | not judged (< 50) | 0.010 pass | 15.7% FAIL |
| opposite_side | one-stage | 95 | 0.834 | 0.568 (0.051) | FAIL (bar 0.784) | 0.005 pass | 4.6% pass |
| opposite_side | two-stage | 95 | 0.834 | 0.642 (0.049) | FAIL (bar 0.784) | 0.005 pass | 23.3% FAIL |
| pilot_error | one-stage | 84 | 0.838 | 0.702 (0.050) | FAIL (bar 0.788) | 0.000 pass | 0.1% pass |
| pilot_error | two-stage | 84 | 0.838 | 0.857 (0.038) | pass | 0.000 pass | 6.8% pass |

The decisive bar failed in 2 of the 5 judged one-stage
cells — opposite_side (0.568 against a 0.784 bar) and
pilot_error (0.702 against 0.788) — fewer than half,
so the pre-written widths-only experimental fallback
does NOT trigger: the planner ships with assurance,
and the failing regimes are named here, in the README
and in the planner's own output. Assurance was
calibrated in balanced (0.843 realised against 0.842
reported) and close in high_seed_share (0.871 against
0.843). In mixed_r it passed the bar but ran about 12
points too cautious (0.961 realised against 0.838
reported): the bar only requires the realised rate to
land no more than 5 points below the reported figure,
so passing it is not calibration, and mixed_r is not
counted as calibrated here. Assurance remains
optimistic where the pilot is small and its ratio
estimate sits across the band from the truth
(opposite_side: a mixed-R pilot of 120 units, truth
0.85) and for small noisy pilots (pilot_error: 100
units, truth 1.15). near_edge recommended in only 48
of 200 pilots — below the judged floor — and realised
0.083 among those: at a truth 0.024 in log from the
band edge the planner usually declines, which is the
correct behaviour, and the cell is reported unjudged
rather than counted for or against the bars. The
wrong-verdict bar passed in every cell (highest rate
0.010, near_edge two-stage, against the 0.08 bar).
The two-stage variant rule, applied as frozen: the
full refit's wrong-verdict rate breached the bar in
no judged regime, so the FULL REFIT ships as
plan_stage2's default; the nuisance-only and
fixed-split variants were not run, as the rule runs
them only on a breach. The centre-retention criterion
required assurance to fail the decisive bar in at
least half of the judged one-stage cells before any
conservative-centre machinery could return; it failed
in 2 of 5, so the conservative centre and the level
parameter stay dropped, and the conservative-centred
diagnostic was not run. The width bar failed in two
two-stage cells (near_edge 15.7%, opposite_side
23.3%): the two-stage realised width is read at the
combined stage-1 + stage-2 design against the
one-stage plan's projected width, and in those
regimes the re-plan's combined width ran narrower than
projected (realised 0.097 against 0.115 projected in
near_edge; 0.106 against 0.138 in opposite_side); all
six one-stage widths passed (at most 4.6%). The
two-stage pipeline decided at least as often as
one-stage in every judged regime — more often in four
of them, tied in mixed_r (0.961 under both pipelines)
— without inflating wrong verdicts. Full record:
tests/recovery/RESULTS.md and
planner_validation_results_v030.json.

Planner status, plainly (carried in the README and the
planner's own output as well): the full planner shipped
but FAILED 2 of the 5 judged setups (opposite_side
under both pipelines, pilot_error one-stage), and
near_edge was unjudged — 48 of 200 pilots recommended,
below the 50 floor — and reached a verdict only 8% of
the time (realised decisive 0.083) against a reported
assurance of 83% (0.832). The recommendation is marked
experimental; the projected widths are the more
reliable output.

## Study planner rebuild validation (v0.3.0, M = 200)

The planner was rebuilt: the decisive probability is no
longer priced at a single pilot-derived ratio (point or
conservative centre — the v0.2.0–v0.2.2 failure). Each
design now reports ASSURANCE: the probability of a
decisive verdict averaged over the ratios the pilot
cannot rule out (draws from Normal(pilot log ratio,
pilot SE²); studies simulated at each draw and read with
the shipped gate), plus a per-design wrong-verdict
probability under the same averaging. The estimand is
the whole pipeline over pilot draws: per regime ×
pipeline (one-stage, two-stage full refit), M = 200
fresh pilots → plan → run the recommended study from the
true population → read with the shipped gate. Design,
bars and decision rules were frozen in the suite
RESULTS.md, committed on their own and pushed to GitHub
on their own before any replication ran (GitHub bars
commit 0516ccb6). Bars: per judged cell (≥ 50 of 200
replications recommending), realised decisive rate at
least the mean reported assurance minus 5 points;
wrong-verdict rate at most 0.08 in every cell; mean
realised width within 12% of the mean projected width.
Pre-written fallback: widths-only, marked experimental,
if the decisive bar fails in at least half of the judged
one-stage cells.

| regime (truth) | pipeline | recommended / 200 | mean assurance | realised decisive (± SE) | decisive bar | wrong rate (bar 0.08) | width (bar 12%) |
|---|---|---|---|---|---|---|---|
| balanced (0.90) | one-stage | 108 | 0.842 | 0.843 (0.035) | PASS | 0.000 pass | 1.1% pass |
| balanced | two-stage | 108 | 0.842 | 0.972 (0.016) | PASS | 0.000 pass | 9.6% pass |
| high_seed_share (1.10) | one-stage | 62 | 0.843 | 0.871 (0.043) | PASS | 0.000 pass | 0.5% pass |
| high_seed_share | two-stage | 62 | 0.843 | 0.968 (0.022) | PASS | 0.000 pass | 3.9% pass |
| mixed_r (0.90) | one-stage | 103 | 0.838 | 0.961 (0.019) | PASS | 0.000 pass | 4.0% pass |
| mixed_r | two-stage | 103 | 0.838 | 0.961 (0.019) | PASS | 0.000 pass | 2.9% pass |
| near_edge (1.22) | one-stage | 48 | 0.832 | 0.083 (0.040) | not judged (< 50 recommended) | 0.000 pass | 0.2% pass |
| near_edge | two-stage | 48 | 0.832 | 0.208 (0.059) | not judged | 0.010 pass | **15.7% FAIL** |
| opposite_side (0.85) | one-stage | 95 | 0.834 | 0.568 (0.051) | **FAIL** (bar 0.784) | 0.005 pass | 4.6% pass |
| opposite_side | two-stage | 95 | 0.834 | 0.642 (0.049) | **FAIL** (bar 0.784) | 0.005 pass | **23.3% FAIL** |
| pilot_error (1.15) | one-stage | 84 | 0.838 | 0.702 (0.050) | **FAIL** (bar 0.788) | 0.000 pass | 0.1% pass |
| pilot_error | two-stage | 84 | 0.838 | 0.857 (0.038) | PASS | 0.000 pass | 6.8% pass |

Every failed bar, named: the decisive bar failed in
opposite_side (both pipelines: realised 0.568 and 0.642
against a 0.784 bar) and in pilot_error one-stage (0.702
against 0.788); the width bar failed in near_edge
two-stage (15.7%) and opposite_side two-stage (23.3%).
No other bar failed: the wrong-verdict bar passed in
every cell (highest rate 0.010), and one-stage widths
were within 5% in all six regimes.

Frozen rules, applied as written. The decisive bar
failed in 2 of 5 judged one-stage cells — fewer than
half — so the widths-only experimental fallback does
**not** trigger: the planner ships with assurance, and
opposite_side and pilot_error are named as the regimes
where its assurance ran optimistic, in the README, here,
and in the planner's own output note. The two-stage
full-refit variant breached the wrong-verdict bar in no
judged regime (and never exceeded the one-stage rate in
the same regime), so two-stage ships as the **full
refit**; the nuisance-only and fixed-split variants were
not run, per the rule. The conservative-centre machinery
stays dropped: restoring any of it required assurance to
fail the decisive bar in at least half of the judged
one-stage cells, and it failed in 2 of 5, so the
diagnostic variant was not run either. near_edge is
reported unjudged, not counted for or against the bars:
at a truth 0.024 in log from the band edge the planner
recommended in only 48 of 200 pilots, and studies at the
recommended designs decided rarely (0.083 one-stage) —
the reluctance is the correct behaviour there. Full
record: tests/recovery/RESULTS.md and
planner_validation_results_v030.json.

Process note (added in v0.4.0; it corrects the record's
presentation, not its numbers): in the v0.3.0 round the
bars were committed and pushed to GitHub on their own
before the run, as required — but the planner
implementation itself was committed locally while the
run executed and reached GitHub only afterwards, in the
pushes that carried the results and the release. The
order of commits on GitHub therefore does not by itself
show that the shipped code is the code the validation
ran. From v0.4.0 on, the standing rule is: push the code
before any validation run, so the pushed order proves
it.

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
