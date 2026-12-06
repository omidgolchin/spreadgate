# spreadgate

Does a simulated population reproduce how much real units **differ** —
the spread — and how much paired real data would a correction need?

`spreadgate` works on any paired or unpaired real/simulated outputs
(LLM survey panels, digital twins, LLM coders, agent-based simulations,
simulation metamodels vs real runs). No dataset, model, or paper is
baked into the core; demos live in `demos/`, separate from the package.

## Where F1 works (and where it refuses)

F1, the seed-corrected spread, is validated for balanced or
unbalanced replicate designs with moderate seed share and bounded
outcomes: the gate decides with ≳ 50 units per side, and the
interior (bootstrap-t) interval applies at ≳ 100 units per side.
It **refuses or abstains** on ceiling-piled / Likert-type scales
(A7), on R = 2 replicates at high seed share, when τ² sits at the
seed-noise floor (A1), on crossed seeds (the gate abstains, A4),
and below 50 units per side the gate does not decide (A10). It is
**not** coverage-validated under heavy-tailed unit effects, and
cluster-correlated units are out of scope — the declared units
must be independent. In reference-summary mode (the real side
enters as a published SD) the interval is reported but labelled
**not coverage-validated**: it measured 87.7% at nominal 90% in
the recovery suite, just outside its band. Most real one-draw
panel data has no
replicates at all and will use the one-draw mode and F3, not F1.
Details and the recovery-suite evidence are in the F1 section
below.

## Input

One long table (a pandas DataFrame):

| column | meaning |
|---|---|
| `unit_id` | the unit (person, firm, scenario, run configuration) |
| `source` | `real` or `sim` |
| `value` | numeric outcome |
| `replicate` | optional seed/run id within a unit |
| `item` | optional item/question/task id (used for the `n_items` disclosure) |
| `config` | optional configuration column (required by the replicate contract for non-seed scopes) |

The core aggregates the table **once** to unit-level sufficient
statistics (one row per unit × source: unit value = mean of the unit's
rows, row count, within-unit variance, item count). All resampling
operates on that aggregated frame.

## What Stage 2 adds

### F1 — seed-corrected spread

When each unit has **replicate draws** (repeated generations under
the same configuration), part of the observed spread is run-to-run
noise. F1 removes it, per source, with a unit-specific subtraction:

> τ̂² = Var(unit means) − (1/n) Σ sᵢ²/Rᵢ

where sᵢ² is unit i's within-unit variance across its Rᵢ replicates.
The subtraction is unbiased under heteroscedastic within-unit noise
and unbalanced replicate counts. Per source the report carries τ̂²,
the uncorrected variance, and the seed-noise share. The corrected
spread ratio is √(τ̂²_sim / τ̂²_real) when both sides have
replicates; when only one side does, that side is corrected and the
other is marked uncorrected, and the directional gate table applies
(accept abstains; only the bias-robust far-bound refine survives).

- **Interval.** Bootstrap over units on the log scale; each unit's
  replicates travel together, and the two sides are resampled
  independently (they are two populations) unless the caller
  declares `paired=True` for the same physical units on both sides.
  In the **interior regime** (bootstrap truncation fraction ≤ 2% per
  side and the smaller side has n ≥ 100 units) the interval is a
  studentized bootstrap-t with influence-function standard errors;
  otherwise it is a percentile interval, labelled as such. The
  design's original BCa default for the interior regime was tried
  first and failed its coverage band in the recovery suite's
  balanced regime (86.1% at nominal 90%, M = 1000), so it does not
  ship; the bootstrap-t replaces it and is itself suite-gated.
  The percentile interval used outside the interior regime was
  checked in the small and boundary cases where it applies: at
  n = 20 units it covered 87.1% at n_boot = 250 (5.0% wrong
  decisive — the evidence for the A10 gate cut below 50 units)
  and 90.1% at the shipped n_boot = 1000 with the gate withheld;
  at the τ² boundary its produced intervals covered 94.6% overall
  but 81%–100% split by bootstrap truncation bucket — outside
  the band in both directions — which is why that regime is
  refused (A1) rather than shipped with the percentile interval.
  The other two percentile paths were also checked as named
  regimes (follow-up run, M = 1000, n_boot = 1000): **paired unit
  resampling covered 89.7%** — inside the band, validated;
  **reference-summary mode covered 87.7%** — just outside the
  [88%, 92%] band (Monte Carlo SE ≈ 1.0pp), so in that mode the
  interval is reported but labelled "not coverage-validated" in
  the package output (a field in the JSON and a line in the
  rendering).
- **Refusal A1.** When a corrected side's τ̂² truncates at 0 — or
  sits at or below its own seed-noise floor (the boundary regime
  `tau2_near_zero`, cut in the suite) — F1 reports the components
  and produces **no ratio**.
- **Crossed-seed screen.** When replicate labels align across units,
  a two-way (unit + seed + residual) decomposition estimates the
  seed variance component. If crossed-seed dependence is material
  (seed share of non-unit variance > 5%), the gate **abstains (A4)**
  rather than gating: a correlation-preserving two-way bootstrap
  interval is computed and reported for diagnosis, but in the
  recovery suite it over-covered (95.0% at nominal 90%), outside its
  band, so v0.1 does not gate in this regime. What is implemented:
  the screen, the seed-component noise adjustment to τ̂², and the
  two-way (units × seeds) resampling bootstrap. What triggers
  abstention: a material screen on an incomplete unit × seed grid,
  or a material seed share of residual variance ≥ 25% even on a
  complete grid.
- **Reference-summary mode.** When the real side exists only as a
  published SD and n (no unit rows), F1 corrects the sim side and
  propagates the reference SD's sampling uncertainty by jitter; the
  real side is marked uncorrected and the interval is labelled.
- **Cut regimes (named; the package refuses or abstains in each).**
  `likert_or_ceiling_piled` — outcomes piled on a bounded/discrete
  scale (≤ 7 distinct values, or ≥ 50% of draws on one boundary
  value): refusal A7. `r2_at_high_seed_share` — median replicate
  count 2 with a corrected side's seed share ≥ 0.5: refusal (the
  correction is not decidable at this design). `tau2_near_zero` —
  refusal A1 (above). One partial cut: in the suite's unbalanced
  heteroscedastic regime (sim-side true τ̂²/noise ≈ 1.6, near the
  boundary), the A1 boundary refusal fires on 7.8% of
  replications — above the 5% refusal standard — while produced
  intervals cover 90.3% with a 0.5% wrong-decisive rate. The
  refusal, not a weakened interval, absorbs those replications;
  the rate is disclosed here and in the suite table.
  `crossed_seeds` material — gate abstention
  A4 (above). `few_units` — smaller side below 50 units: gate
  abstention A10; the ratio and interval are reported but are not
  coverage-validated at that unit count. `heavy_tailed` — a side's
  unit means with sample excess kurtosis > 2: gate abstention A9.
  Honest limit: in the suite's heavy-tailed regime (t(3) unit
  effects) produced intervals covered 82.3%, and **no kurtosis
  screen restored the band** among gated replications (85.8% at a
  > 10 screen, 87.5% at > 5, 85.1% at > 2) — a heavy-tailed sample
  can look tame while its fourth moment is infinite. The A9 screen
  is a partial guard, not a certification: under heavy-tailed unit
  effects, F1's interval is not coverage-validated in v0.1, with or
  without an abstention.
- **Scope exclusion (not a cut — it cannot be detected from the
  data).** F1 assumes the declared units are independent. If the
  rows are sub-units nested in correlated clusters (e.g. students
  within schools declared as units), the unit bootstrap understates
  the uncertainty: in the suite's cluster regime (clusters of 5,
  intra-cluster correlation ≈ 0.5) coverage was 72.4% at nominal
  90%. Declare the cluster as the unit, or do not use F1.

### Recovery suite

`tests/recovery/` runs every named regime at M = 1000 Monte Carlo
replications with fixed seeds, at the package's default bootstrap
size (n_boot = 1000). Pass standard: coverage of the nominal 90%
interval within [88%, 92%] among produced intervals, refusal rate
≤ 5%, wrong decisive verdict rate ≤ 2%. Regimes that fail are cut
(above) rather than shipped with a weakened interval. The full
table is in `tests/recovery/RESULTS.md`. Summary: balanced normal
88.2%, bounded outcome with a mean shift 90.0%, many units (n = 500)
90.1%, seed share 0 90.2% — all pass. Unbalanced heteroscedastic
covers 90.3% among produced but is a partial cut (boundary refusal
7.8%, above the 5% standard). Cut outright: crossed seeds (gate
abstains, A4), R = 2 at high seed share (refused), τ² near zero
(refused, A1), Likert/ceiling-piled (refused, A7), few units (gate
abstains below 50 units, A10), heavy tails (not coverage-validated;
A9 is a partial guard only). Cluster-correlated units are a scope
exclusion (72.4% — undetectable from the data; units must be
independent). Two percentile paths were added as named regimes in
a follow-up run (M = 1000): paired unit resampling passed (89.7%);
reference-summary mode measured 87.7%, just outside its band, and
its interval is labelled not coverage-validated in the package
output. F3 curve intervals are **withheld**: the original interval
covered 43.5% at nominal 90% (M = 200), and a redesigned nested
unit bootstrap covered 86.0% / 86.2% (M = 500), still below the
[88%, 92%] band — the curve ships point estimates only. See the
F3 section.

## What Stage 1 provides

### F3 — recalibration curve (lead)

Requires **paired** units: the same `unit_id` on the real and sim
sides. Pairing failures — partial, duplicated, or zero overlap — are a
refusal (A6), never a silent drop. The curve truncates at the available
paired n.

- **Rectified variance (one functional).** The real mean and second
  moment are estimated jointly by a PPI-style rectifier on the sim
  values: weights (λ₁, λ₂) are power-tuned jointly on the influence
  function of the variance itself, Var = E[Y²] − E[Y]². Weights are
  re-tuned inside every resample. Negative rectified variances are
  reported as computed, never truncated.
- **Curve.** For each calibration size n in the grid, the point
  estimate is the median rectified variance over repeats that each
  resample units, draw a calibration subsample of size n, re-tune
  the weights inside the repeat, and evaluate against held-out
  units. **Intervals are withheld** (see the validation status
  below): the curve reports point estimates only. The curve is
  not asserted to be monotone in n.
- **Affine rescaling is a different estimand** (transportability of
  an affine map). It is cross-fitted and reported in its own fields,
  never on the curve's axis. What its ratio measures is the strength
  of the per-unit coupling between sim and real: it fits
  real ~ a + b·sim per paired unit on a training fold, rescales
  held-out sim values, and reports SD(a + b·sim)/SD(real), which
  equals |b| × the raw spread ratio — so when the raw ratio is near
  1, the number is essentially the per-unit sim–real correlation. An
  affine map fitted by regression shrinks spread by its slope by
  construction (regression to the mean); a low rescaled ratio is that
  shrinkage, **not a verdict on spread fidelity**.

> **Validation status (measured):** F3 intervals are **withheld
> pending redesign and re-validation** — the curve reports point
> estimates only. Two interval constructions have failed coverage
> validation at nominal 90% in the recovery suite: the originally
> shipped interval (a bootstrap interval for the median across
> curve repeats, not for the rectified variance itself) covered
> **43.5%** (M = 200; paired n = 300, calibration n = 100, true
> Var(y) = 1.25); and a redesigned nested unit bootstrap — an
> outer unit bootstrap of the curve statistic itself, weights
> re-tuned inside every repeat, per the design record's spec —
> covered **86.0%** in that regime and **86.2%** at calibration
> n = 50 (M = 500 each), still below the [88%, 92%] band. No
> interval ships until a construction passes; the point estimates
> are unaffected by the interval findings.

### Honest one-draw mode + F2 gate

With one draw per unit there is nothing to correct with, and the tool
says so: the spread ratio SD(sim)/SD(real) is uncorrected and flagged.

The gate is a TOST read of a 90% bootstrap CI for the log spread ratio
against log-symmetric bounds, default **[0.80, 1.25]**. Directional
gating:

| correction status | behaviour |
|---|---|
| both sides corrected | full gate: accept / refine / abstain |
| exactly one side corrected | only the bias-robust far-bound refine survives; accept always abstains |
| neither side corrected | the gate never fires: descriptive ratio + bias directions only |

Bias directions are arithmetic: an uncorrected sim side biases the
ratio **up** (its spread still contains run-to-run noise); an
uncorrected real side biases it **down**.

An abstention is computed, never bare: it carries the interval, the
bias directions, and projected CI widths under 2×/4× unit counts
(width scales as 1/√n). The projection itself abstains at a boundary
(zero spread) or under high kurtosis (excess kurtosis > 10).

### Enforced replicate contract

Any replicate-using path requires an explicit `replicate_scope`
declaration — there is no default. A scope other than `seed_only`
requires the `config` column, or the tool refuses (A8); when a
config column is present, estimation pools within (unit × config)
cells. The declared scope is printed inside the verdict block; in
the one-draw mode the scope reads `none / one draw`. The
replicate-corrected spread estimator this contract governs is F1
(Stage 2, above), and F1 does not run without the declaration.

### Report

`build_report(df)` returns a JSON document; `render_markdown(report)`
renders the same numbers. The verdict block is inseparable: verdict
word + ratio + CI + bounds + correction status + declared replicate
scope + the gate level + "conditional on the declared unit and
replicate definitions", with corrected and uncorrected spreads side
by side and a "what this does not check" line. The gate level is
stated explicitly in the verdict block: **the gate operates on the
unit-level score (the unit's mean across its rows/items)**. When the
input table has an `item` column, the report also carries a per-item
spread section by default (per-item sim/real SD ratios: count,
median, IQR) in both the JSON and the rendering, because the two
levels can disagree — averaging items into a unit score cancels
item-level noise.

## Statistical choices (all of them)

- Unit value: mean of the unit's rows within a source.
- Spread: standard deviation (ddof=1) of unit values.
- Per-item spread (when an `item` column is present): per item, a
  unit's item value is the mean of its rows for that item and source;
  the item's ratio is SD(sim)/SD(real) of those values across units;
  the section reports the count, median, and IQR of the item ratios.
  The gate never operates at this level.
- Gate interval: percentile bootstrap over units (paired resampling
  when the report is paired), 90%, on the log-ratio scale; TOST
  against [0.80, 1.25] by default.
- F1 estimator: unit-specific seed-noise subtraction
  τ̂² = Var(unit means) − (1/n) Σ sᵢ²/Rᵢ per source; pooling within
  (unit × config) cells when a config column is present.
- F1 interval: bootstrap over units on the log scale; bootstrap-t
  (studentized, influence-function SEs) in the interior regime
  (truncation ≤ 2% per side, smaller side n ≥ 100), labelled
  percentile otherwise; two-way (units × seeds) resampling when the
  crossed-seed screen is material on a complete grid.
- Rectifier weights: grid λ ∈ [0, 1.5] in steps of 0.05, tuned jointly
  on the variance influence function; re-tuned per resample.
- Curve intervals: **withheld** — no construction has passed
  coverage validation (original 43.5%, M = 200; nested-bootstrap
  redesign 86.0% / 86.2%, M = 500; band [88%, 92%] at nominal
  90%). The curve reports point estimates only.
- Refusals: A1 τ̂² truncation/boundary, A5 degenerate inputs, A6
  pairing failures, A7 bounded/discrete-scale cut, A8 replicate
  contract violations. Gate abstentions: A4 material crossed seeds,
  A9 heavy-tailed unit means, A10 few units — each computed, never
  bare.

## Demo limits (stated plainly)

- The Twin-2K-500 demo (`demos/twin2k/`) exercises F3 and the gate in
  **labelled fallback mode**: the shipped simulated file is one draw
  per person, so the gate runs with neither side corrected on the main
  battery. No replicate-corrected result is presented in this README:
  replicate correction is F1's job and appears only when F1 produces
  it through the package (Stage 2).
- The demo's F3 curve carries the same validation status as
  everywhere else in this README: intervals are withheld pending
  redesign and re-validation (original 43.5% at nominal 90%,
  M = 200; nested-bootstrap redesign 86.0% / 86.2%, M = 500);
  the point estimates are unaffected.
- The Keough corpus cannot carry F3: its reference is cell-matched,
  not unit-paired, so there is no pairing for a rectifier. The
  Stage 2 demo (`demos/keough/`) runs F1 through the package per
  model × prompt-condition slice. Its NHANES reference file carries
  summary statistics only (no respondent rows), so the demo uses
  F1's reference-summary mode: the sim side is seed-corrected, the
  reference side is a published SD and is marked uncorrected, and
  every verdict is therefore a one-side-corrected read — accept
  always abstains and the below-bound refine is withheld. The
  reference-summary interval is labelled not coverage-validated
  (87.7% at nominal 90%, M = 1000) in the package output and in
  the demo report. The units
  are designed profiles, not sampled respondents; that declaration
  is in the demo report. Pre-committed verdict-contrast check: no
  decisive verdict (accept or refine) occurred in either the
  full-depth (R = 30) or the labelled small-R (R = 2) arm, for
  corrected or uncorrected reads — the correction moves the ratio
  materially at small R, but no gate decision flips. Its data are
  CC BY-NC-SA 4.0 and are fetched at runtime, never redistributed
  here.

## Install

```
pip install .
```

MIT licence. CPU only; dependencies are numpy, pandas, scipy.
