# Validation

What spreadgate claims, and the Monte Carlo evidence for each
claim. Everything below comes from the recovery suite in
`tests/recovery/` (`python run_recovery.py --M 1000 --boot 1000
--f3 --write`; machine-readable results in
`tests/recovery/results.json`, run log in
`tests/recovery/RESULTS.md`). A claim whose regime misses its
bar is cut — the package refuses or abstains there — never
shipped with a weakened interval.

## The bars

- **Interval coverage.** Nominal 90%; a regime passes if its
  measured coverage lands in [88%, 92%] at M = 1000.
- **Wrong-decisive verdicts.** For truths at a standard distance
  from the equivalence bounds, a wrong decisive verdict
  (`accept` when the truth is outside the bounds, or `refine`
  when it is inside) must occur in at most 2% of runs.
- **Near-bound truths are judged against the nominal size.**
  The near-bound regimes (true ratios 0.78 and 1.30, about
  0.025 in log terms outside the 0.80 / 1.25 bounds) sit within
  the test's own resolution: an equivalence test rejects a true
  null at its boundary at the nominal rate, so false accepts
  there are read against the **5% nominal TOST size**, not the
  2% standard-distance bar. The suite reports them separately
  for exactly this reason.

Note (v0.1.1): every non-`seed_only` replicate scope refuses (A8) — the seed+<dimension> path is not validated in this version; declare `seed_only` within a single configuration, or run each configuration separately. The recovery suite below was run with `seed_only` throughout.

## F1 recovery suite (M = 1000, bootstrap 1000, nominal 90%)

| regime | truth | produced | refused | coverage | wrong-decisive | outcome |
|---|---|---|---|---|---|---|
| balanced_normal | 0.85 | 1000 | 0 | 88.2% | 1.1% | pass |
| unbalanced_heteroscedastic | 0.85 | 923 | 77 (7.7%) | 90.4% | 0.5% | partial cut — coverage passes; the refusal rate is above the 5% standard, disclosed here and in the report |
| bounded_outcome_mean_shift | 0.66 | 1000 | 0 | 90.0% | 0.0% | pass |
| many_units_n500 | 0.85 | 1000 | 0 | 90.1% | 0.8% | pass |
| seed_share_zero | 1.00 | 1000 | 0 | 90.2% | 0.0% | pass |
| boundary_large_n | 0.85 | 989 | 11 (1.1%) | 88.1% | 1.1% | pass — both sides' τ̂² sit below the seed-noise floor, but at n = 1000 the estimates are precise enough to resolve the boundary, so the interval ships (the previous floor-only rule refused 100% of such datasets) |
| boundary_moderate_n | 0.85 | 42 | 958 (95.8%) | 90.5% of produced | 0.0% | cut at this n — the same boundary design at n = 300 is refused by the precision rule; with all cuts disabled the interval covers only 83.8% |
| near_bound_low_078 | 0.78 | 1000 | 0 | 89.8% | 3.0% false accepts | within the 5% near-bound bar (see "The bars") |
| near_bound_low_078_n500 | 0.78 | 1000 | 0 | 89.6% | 1.6% false accepts | within the 5% near-bound bar |
| near_bound_high_130 | 1.30 | 1000 | 0 | 89.8% | 1.8% false accepts | within the 5% near-bound bar |
| paired_units_percentile | 0.85 | 1000 | 0 | 89.7% | 1.6% | pass (percentile path, paired bootstrap) |
| reference_summary_percentile | 0.85 | 1000 | 0 | 87.7% | 0.0% | marginal fail — the reference-summary mode is labelled "interval not coverage-validated" in its own output |
| crossed_seeds | 0.75 | 1000 | 0 | 96.2% (diagnostic) | 0.0% | cut as a gate — the crossed-seed screen abstains (A4) on 1000/1000 |
| few_units_n20 | 0.85 | 983 | 17 | 90.1% | 0.0% decisive | the gate never decides below 100 units (A10) |
| tau2_near_zero | 0.17 | 0 | 1000 | — | 0.0% | cut (A1) — with cuts disabled, coverage is 91.3% among produced but 82.3% counting refusals as misses |
| r2_at_high_seed_share | 0.32 | 0 | 1000 | — | — | cut (A1) |
| likert_ceiling_piled | 0.66 | 0 | 1000 | — | — | cut (A7) |
| heavy_tailed | 0.85 | 1000 | 0 | 82.3% | 0.1% | cut — the A9 abstention absorbs 913/1000; the interval is not validated under heavy tails and the gate does not decide there |
| cluster_correlated_units | 0.85 | 1000 | 0 | 72.4% | 1.0% | scope exclusion — cluster-correlated units must be declared at cluster level; undetectable from the input schema |

Audit runs (all regime cuts disabled, M = 1000) are the evidence
that the cuts earn their keep: boundary_moderate_n covers 83.8%
with a 5.5% wrong-decisive rate when nothing refuses;
boundary_large_n covers 87.3% (the shipped rule produces 88.1%
there while refusing only 1.1%); tau2_near_zero covers 82.3%
counting refusals as misses.

## F3 interval validation

The curve reports point estimates and the spread across single
calibration draws (its precision at each n). An interval ships
only when a construction passes the coverage bar in **both**
validation regimes (paired n = 300; calibration n = 100 and
n = 50; true Var(y) = 1.25; M = 500).

| construction | n = 100 | n = 50 | shipped? |
|---|---|---|---|
| outer unit bootstrap of the bias-corrected curve point (current candidate) | 87.8% | 89.8% | **no** — one regime in band, one just below |
| nested unit bootstrap of the median-of-repeats statistic (earlier redesign) | 86.0% | 86.2% | no |
| bootstrap interval for the median across curve repeats (original) | 43.5% (M = 200) | — | no |

So F3 remains **point estimates only**: its interval field is
null and every report says so, with the measured numbers, in
the caveat attached to the curve. The point estimates
themselves were re-derived in v0.1.0 (bias correction for the
plug-in variance; the tuning variance now accounts for the
calibration sample being a subset of the full sample) and are
unaffected by the interval findings.

## F3 Wald interval validation spec (v0.1.1, pre-registered before runs)

The PPI-style Wald interval in `spreadgate.f3.rectified_variance`
(rectified variance +/- 1.645 * sqrt(V_cal/n + V_full/N +
2*cross/N) at the tuned weights) is a CANDIDATE only
(`interval_status: candidate_pending_validation`; the public
interval field stays null/withheld). Validation, run by the
coordinator after v0.1.1 phase 1 with
`tests/recovery/run_f3_validation.py`:

- target = true Var(y)
- FRESH population draws per replication (not subsamples of one
  fixed sample)
- calibration sizes n = 50, 100, 300; full paired sample N = 1000
  sim units
- M = 2000 replications per regime
- band [88%, 92%] at nominal 90%
- the interval ships only if ALL THREE regimes land in band,
  else it stays withheld, with the numbers recorded in the table
  below

| regime (n) | N | M | coverage | MC SE | in band? |
|---|---|---|---|---|---|
| 50 | 1000 | 2000 | TBD | TBD | TBD |
| 100 | 1000 | 2000 | TBD | TBD | TBD |
| 300 | 1000 | 2000 | TBD | TBD | TBD |
