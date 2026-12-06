# Recovery suite results — spreadgate Stage 2

Reproduce: `python run_recovery.py --M 1000 --boot 1000 [--regimes a,b]
[--audit] [--f3 --f3-M 200]` from this directory. Every regime has a
fixed base seed; per-replication seeds derive from it. All rows below
are M = 1000 Monte Carlo replications at the package's default
bootstrap size (n_boot = 1000), run against the shipped Stage 2 code,
except the F3 rows (M = 200 / M = 500, labelled) and the audit
rows (labelled). The last two F1 table rows and the F3 redesign
rows are from the follow-up runs, against the code
state of those fixes.

**Pass standard** (per regime, for regimes where intervals ship):
coverage of the nominal 90% interval within [88%, 92%] among produced
intervals; refusal rate ≤ 5%; wrong decisive verdict rate ≤ 2%
(accept when the truth is outside the bounds [0.80, 1.25], or refine
when it is inside). A regime that fails is cut: the package refuses or
the gate abstains in that regime, with the detection encoded in the
code. Intervals were never weakened to make a regime pass.

**Interval shipped:** studentized bootstrap-t (influence-function SEs)
in the interior regime; labelled percentile otherwise. The design
record's BCa interior default was tried first and failed the balanced
regime (86.1% at M = 1000, n_boot = 250; percentile and a
Satterthwaite log-chi-square variant landed in the same range).
Bootstrap size matters: at n_boot = 250 several regimes read ~2pp
lower than at the shipped default n_boot = 1000 (small-B endpoint
noise), so the suite's canonical runs use n_boot = 1000.

## F1 regimes

| Regime | True ratio | Produced | Refused | Coverage (produced) | Coverage (gated) | Wrong decisive | Outcome |
|---|---|---|---|---|---|---|---|
| crossed_seeds | 0.75 | 1000 | 0 | 0.962 (diagnostic interval) | — (gate never decides) | 0.0% | **CUT** — A4 gate abstention whenever the crossed-seed screen is material (1000/1000 here) |
| bounded_outcome_mean_shift | 0.664 | 1000 | 0 | 0.900 | 0.900 | 0.0% | PASS |
| r2_at_high_seed_share | 0.857 | 0 | 1000 | — | — | 0.0% | **CUT** — refused 1000/1000 by the regime detection |
| tau2_near_zero | 0.173 | 0 | 1000 | — | — | 0.0% | **CUT** — refused 1000/1000 (A1 boundary: τ̂² at/below the seed-noise floor) |
| balanced_normal | 0.85 | 1000 | 0 | 0.882 | 0.882 | 1.1% | PASS |
| unbalanced_heteroscedastic | 0.85 | 922 | 78 | 0.903 | 0.903 | 0.5% | **PARTIAL CUT** — coverage and wrong-decisive pass, but the A1 boundary refusal rate is 7.8% (> 5% standard); the sim side's true τ̂²/noise ≈ 1.6 borders the boundary regime |
| few_units_n20 | 0.90 | 983 | 17 | 0.901 | — (gate never decides) | 0.0% | **CUT (gate)** — A10 abstention below 50 units (797 reps), A4 (154), A9 (32); the interval is reported but the gate does not decide at n = 20 |
| many_units_n500 | 0.85 | 1000 | 0 | 0.901 | 0.901 | 0.8% | PASS |
| heavy_tailed | 0.85 | 1000 | 0 | 0.823 | 0.851 | 0.1% | **CUT** — not coverage-validated under heavy tails; A9 kurtosis screen is a partial guard only (see below) |
| seed_share_zero | 0.85 | 1000 | 0 | 0.902 | 0.902 | 0.0% | PASS |
| likert_ceiling_piled | 0.760 | 0 | 1000 | — | — | 0.0% | **CUT** — refused 1000/1000 (A7 bounded/discrete-scale detection) |
| cluster_correlated_units | 0.943 | 1000 | 0 | 0.724 | 0.724 | 1.0% | **SCOPE EXCLUSION** — undetectable from the schema; documented limit (units must be independent), not a code refusal |
| paired_units_percentile | 0.85 | 1000 | 0 | 0.897 | 0.897 | 1.6% | PASS — follow-up run : the paired percentile path, previously not a named regime |
| reference_summary_percentile | 0.85 | 1000 | 0 | 0.877 | 0.877 | 0.0% | **FAIL (marginal)** — follow-up run: 87.7% is just below the [88%, 92%] band (Monte Carlo SE ≈ 1.0pp); the reference-summary interval ships labelled **not coverage-validated** (field + rendering line), not as a validated interval |

Notes on individual regimes:

- **crossed_seeds.** With cuts disabled (pre-A4 behaviour), the
  correlation-preserving two-way bootstrap interval covered 95.0% —
  outside the band on the high side. A seed-component noise
  adjustment to τ̂² did not fix it. Shipped behaviour: a material
  screen forces gate abstention (A4); the ratio and the two-way
  interval (96.2% coverage in the final run) are reported for
  diagnosis only.
- **tau2_near_zero.** Without the boundary refusal, produced
  intervals covered 94.6% with a further 9.9% refused on truncation;
  split by bootstrap truncation fraction, coverage ran from 81%
  (low truncation) to 100% (high truncation) — outside the band in
  both directions. The shipped detection refuses when a corrected
  side's τ̂² is at or below its mean seed noise.
- **unbalanced_heteroscedastic.** A boundary threshold of 0.5× the
  noise floor was tried: it readmits exactly the selected low draws
  and the regime then fails (coverage 86.8%, wrong decisive 2.8%,
  no refusals). The refusal at threshold 1.0 is what ships; its
  7.8% rate in this regime is disclosed rather than engineered away.
- **few_units_n20.** At n_boot = 250 the n = 20 percentile interval
  covered 87.1% with a 5.0% wrong-decisive rate — the evidence for
  the A10 cut. At the shipped n_boot = 1000 the interval itself
  covers 90.1% and no wrong decisive occurs, but the gate stays
  withheld below 50 units: the small-B result shows how fragile
  decisive verdicts are at this unit count.
- **heavy_tailed** (t(3) unit effects). Produced intervals covered
  82.3%. Gated coverage under three kurtosis screens: 85.8%
  (screen > 10; wrong decisive 2.6%), 87.5% (> 5; 1.3%), 85.1%
  (> 2; 0.1%, only 87/1000 replications gated). No screen restored
  the band — a heavy-tailed sample can look tame while its fourth
  moment is infinite. The shipped A9 screen (> 2) is a partial
  guard; under heavy-tailed unit effects the interval is **not
  coverage-validated** in v0.1.
- **likert_ceiling_piled, audit mode** (cuts disabled): coverage
  88.8% (inside the band) but wrong-decisive rate 2.1% (> 2%
  standard; 21 wrong accepts at true ratio 0.760). The A7 cut
  stands on the wrong-decisive failure.
- **r2_at_high_seed_share, audit mode** (cuts disabled): 564/1000
  replications still refuse on A1 truncation; among the 436
  produced, coverage is 99.3%, i.e. 43.3% counting refusals as
  misses. The correction is not decidable at this design; the cut
  stands.
- **many_units_n500 DGP correction:** the truth was originally 0.80,
  exactly on the lower gate bound, where the wrong-decisive rate
  measures the boundary rather than error (it read 6.8%). The DGP
  now uses 0.85, like the other normal regimes.
- **Degenerate inputs** (single unit, zero variance, constant
  columns, missing values, unpaired F3 inputs) are covered by unit
  tests in `tests/`, listed there rather than re-run here.

## F3 interval validation

| Check | Setting | M | Nominal | Achieved |
|---|---|---|---|---|
| F3 rectified-variance pointwise interval (original shipped construction) | paired n = 300, calibration n = 100, true Var(y) = 1.25 | 200 | 90% | **43.5% — FAIL** |
| F3 nested-bootstrap redesign candidate | paired n = 300, calibration n = 100, true Var(y) = 1.25 | 500 | 90% | **86.0% — FAIL** (Monte Carlo SE ≈ 1.6pp) |
| F3 nested-bootstrap redesign candidate | paired n = 300, calibration n = 50, true Var(y) = 1.25 | 500 | 90% | **86.2% — FAIL** (Monte Carlo SE ≈ 1.5pp) |

The originally shipped pointwise interval was a bootstrap interval
for the **median across curve repeats**, not for the rectified
variance itself: it quantified Monte Carlo spread of the repeat
median and understated the sampling uncertainty of the estimate.

The redesign followed the design record's spec: an **outer unit
bootstrap of the curve statistic itself** — paired units resampled
with replacement, (λ₁, λ₂) re-tuned inside every repeat, the
statistic recomputed on each resample (median over 20 inner
repeats), the interval taken as the percentile spread of that
bootstrap distribution of the estimate. (A spec-literal variant —
the percentile spread of single-repeat rectified variances —
over-covered at 94.6%, M = 500, in prototyping, because a single
repeat is noisier than the reported median statistic.) The nested
candidate improved coverage from 43.5% to 86.0% / 86.2% but still
misses the [88%, 92%] band in both regimes, so **the redesign has
not landed**: the shipped curve withholds intervals entirely
(`rectified_variance_ci90_pointwise` is null, with an
`interval_status` of "withheld") and reports point estimates only.
The candidate implementation is kept in `run_recovery.py`
(`_nested_f3_interval`) so the check is reproducible
(`--f3 --f3-M 500`). The F3 point estimates are unaffected by
either interval finding.

## Machine-readable results

`results.json` in this directory carries the same rows, plus the
audit rows, in structured form.
