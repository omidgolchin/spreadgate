# Changelog

All notable changes to spreadgate are recorded here. The format
follows Keep a Changelog; versions follow semantic versioning.

## [Unreleased]

### Changed
- Multiplicity notes for `subgroup_report`/`battery_report`
  now carry measured joint rates from a frozen-design
  simulation (VALIDATION.md): no wrong cell in 400 inside
  4x4 batteries, but at the band edge at least one cell
  accepted in 55.8% of batteries. Still no family verdict.

## [0.5.0] - 2026-12-30

### Removed
- The experimental study planner (`plan_study`, `plan_stage2`,
  `render_planner_markdown`, and the `spreadgate plan` CLI
  command) is removed. Its recommendation failed frozen
  validation bars near the band edge (see VALIDATION.md);
  the core gate is unchanged. Anyone depending on it can pin
  `spreadgate==0.4.2`. Validation history is kept in
  VALIDATION.md and tests/recovery/RESULTS.md.


### Added
- Diagnostics beside the verdict (no new
  headline verdict, no new core dependency):
  `battery_report(df, by=...)` gates every item x subgroup
  cell, all cells shown including missing combinations,
  verdict counts overall/per item/per subgroup, per-cell
  intervals, no family verdict or familywise claim;
  `variance_allocation(df, factors=[...])` allocates
  variance across machine/batch/shift descriptively per side
  (one-way method-of-moments components and shares, marginal
  shares labelled non-additive), optional statsmodels MixedLM
  crossed components with non-convergence and boundary
  components surfaced, few-level factors abstain below
  `min_levels=5`; `tail_panel(y_real, y_sim, ...)` shows
  empirical quantiles, threshold tail fractions and observed
  out-of-spec yield with Wilson intervals, thin tails
  flagged, no fitted-tail capability, never a second gate.
- `subgroup_report(df, by=...)`: pooled verdict plus the gate
  inside each subgroup, all subgroups shown, per-subgroup
  intervals (not simultaneous, no family verdict), small
  subgroups abstain with the reason named.
- Descriptive shape complements in replicates-mode verdict
  blocks (null in reference-summary mode):
  mean-centred Wasserstein and energy distances (scipy),
  explicitly not a gate.
- `plot_verdict(report)`: ratio and interval against the band,
  verdict drawn on the figure; matplotlib is an optional extra.
- Manufacturing / process-twin layer:
  `validate_manufacturing_contract` (unit kind, replicate
  meaning separating Monte Carlo / measurement / process
  noise, group case-mix, units, sentinel/quality counts,
  alignment/compression provenance, JSON-ready, nothing
  silently dropped), `complete_picture_panel` (mean with
  interval and optional statsmodels TOST on a declared band,
  quantiles, out-of-spec fraction, Cp/Cpk only with declared
  within sigma and Pp/Ppk overall; complements, never a
  super-verdict), deterministic integration (versioned JSON
  schema, provenance with seed/input hash, strict sorted
  JSON, plot-data arrays, QQ/ECDF/capability/subgroup-forest
  plots over optional matplotlib), and opt-in CLI
  `--fail-on refine|abstain` (exit 4; default contract
  unchanged). No new hard dependency.
- CLI `--json` attaches provenance and `schema_version`.
- Real-data worked example (`examples/real_data_example.py`,
  Keough corpus, runtime fetch only, CC BY-NC-SA 4.0).

## [0.4.2] - 2026-12-11

### Added
- The three example tables ship inside the package:
  `spreadgate.datasets.load_example("panel" | "replicates" |
  "pilot")` returns them as DataFrames and
  `spreadgate.datasets.example_path(...)` gives the CSV path for
  the command line, so the README and CLI examples run right
  after `pip install spreadgate` with no download. Synthetic
  teaching tables; no validation result rests on them.

### Changed
- README rewritten for a first-time reader (also the PyPI long
  description): who it is for, install moved up with a verify
  step, a plain-words "How it works", a command-line section
  with real output, absolute links throughout so nothing breaks
  on PyPI, planner section cut to the essentials with the
  validation history left in VALIDATION.md, refusal codes in
  their own section (A2/A3 noted as reserved). Packaging
  metadata: `digital-twins` and `silicon-samples` keywords, a
  Mathematics topic classifier. No estimator, interval, gate
  rule, or validation claim changed.

## [0.4.1] - 2026-12-11

### Changed
- Reference-summary mode's interval is now labelled
  coverage-validated in the tested regime shape. It first
  measured 87.7% coverage at nominal 90% (M = 1000), just
  outside the [88%, 92%] band, and shipped labelled not
  coverage-validated; a fresh-seed M = 4000 run under a rule
  frozen before the run measured 89.3% (MC SE 0.5), with no
  refusals and no wrong decisive verdicts. The output note
  states the measurement and its scope (reference n = 400,
  sim 200 units x R = 5); small reference samples remain
  outside the measurement. No estimator, interval, or gate
  rule changed — only the label the record supports.

## [0.4.0] - 2026-12-09

A documentation, CLI and presentation round. No estimator,
interval or gate rule changed; the validation record is
unchanged.

### Added
- Documentation site (MkDocs Material + mkdocstrings):
  getting started, concepts in plain words (including every
  refusal code and how to fix it), five how-to guides, an API
  reference generated from docstrings, the validation record
  and this changelog included verbatim, a CLI reference, an
  FAQ, a page for AI agents, and `docs/llms.txt`. Every public
  function now carries a full docstring (parameters, returns,
  refusals, runnable examples — the examples run as doctests).
- CLI: a `spreadgate` console entry point (argparse, stdlib
  only) — `check`, `gate --band LO HI`, `plan --pilot
  [--quick]`; CSV/Parquet long format with `unit`/`draw`
  aliases and `--real-file`; `--json` on all commands;
  documented exit codes (0 success — abstain and
  descriptive_only are answers; 2 usage/input errors, naming
  the column at fault; 3 refusals, with their code). 16 new
  tests.
- README rewritten as a front page: pitch, the problem, what
  the package answers, a verified quickstart (runs in about
  two seconds), a gate figure generated from the bundled
  example, when not to use it (with the full refusal table),
  and a per-function status table.
- Packaging/hygiene: complete pyproject metadata (project
  URLs incl. Documentation, docs/cli optional extras),
  CODE_OF_CONDUCT.md, SECURITY.md, a PR template,
  `examples/planner_example.py`.

### Changed
- The study planner's recommendation is now marked
  **experimental** everywhere it is summarized (README,
  VALIDATION.md, planner output: a `recommendation_label`
  field and a status line in the rendering). This is a
  labelling correction per the v0.3.0 validation record, not
  a behaviour change: the full planner shipped in 0.3.0 but
  failed 2 of the 5 judged setups (opposite_side in both
  pipelines, pilot_error one-stage), and near_edge was
  unjudged (48 of the 200 pilots produced a recommendation,
  below the 50 floor) with a realised decisive rate of 8%
  against a reported 83%. The projected interval widths are
  the more reliable output.
- Corrections to the record's prose (data tables untouched):
  the two two-stage width misses in the v0.3.0 validation were
  NARROWER than projected, not wider; two-stage decided at
  least as often as one-stage — more often in four regimes,
  TIED in mixed_r — not more often everywhere; the bundled
  0.77 example ratio is just OUTSIDE the default band, not
  inside; mixed_r's assurance ran ~12 points too cautious and
  is no longer described as calibrated. VALIDATION.md also
  gains a process note: the planner code reached GitHub after
  the 0.3.0 results commit, and from v0.4.0 the standing rule
  is to push code before any validation run.

## [0.3.0] - 2026-12-09

### Changed
- Study planner rebuilt: the decisive probability is no
  longer priced at a single pilot-derived ratio (the
  point projection of v0.2.0, the conservative centre of
  v0.2.1/v0.2.2 — each validated as optimistic exactly
  when the pilot was a few SEs off). Each design now
  reports ASSURANCE: the probability of a decisive
  verdict averaged over the ratios the pilot cannot rule
  out — draws from the pilot's sampling distribution of
  the log ratio, with studies simulated at each draw and
  read with the shipped gate. The recommendation is the
  cheapest design whose assurance reaches the target.
  The conservative-centre and `level` machinery is
  removed; the point-based normal projection remains as
  a labelled comparison column and never chooses the
  recommendation. Simulation draws are shared across
  designs (common random numbers), so designs are
  compared on the same drawn ratios.
- Study planner: every design now also reports a
  WRONG-VERDICT probability under the same averaging —
  the chance the gate's verdict is wrong for the drawn
  truth (refine when the truth is inside the bounds,
  accept when it is outside) — in the JSON and the
  rendering, next to the assurance.
- Labels corrected (from the 0.2.2 check, independent of
  the validation outcome): the projected widths are no
  longer described as "validated within 5–9%" (a
  uniform-R width in v0.2.2 was 13.3% too narrow; mixed-R
  pilots overstated widths by about 18–19%); the
  v0.2.2 opposite_side design is no longer called the
  smallest grid design; and a recommendation is described
  as able to be too big or too small, not a "floor".
  VALIDATION.md now states the 0.2.2 wrong-verdict rates.

### Added
- Study planner: a two-stage option. `plan_study` returns
  a stage-1 design (the recommended — or best — design's
  R, with half its units per side); after stage 1,
  `plan_stage2` refits on the stage-1 data and sizes
  stage 2, and the final verdict uses all data with the
  shipped gate. The shipped default refit is the FULL
  refit (ratio included), per the frozen v0.3.0 rule:
  its realised wrong-verdict rate breached the bar in no
  judged regime. `refit="nuisance"` (components only,
  centre from the original pilot) and `refit="none"`
  (fixed split, no refit) remain available.

### Validation
- Planner rebuild validation (design, bars and decision
  rules frozen in tests/recovery/RESULTS.md, committed
  on their own and pushed to GitHub on their own before
  the run — GitHub bars commit 0516ccb6; the whole
  pipeline over fresh pilot draws, M = 200 per regime ×
  pipeline, six regimes): the decisive bar (realised
  decisive rate at least the mean reported assurance
  minus 5 points, per judged cell) PASSED in balanced,
  high_seed_share and mixed_r and FAILED in
  opposite_side (realised 0.568 one-stage against a
  0.784 bar) and pilot_error one-stage (0.702 against
  0.788) — 2 of 5 judged one-stage cells, fewer than
  half, so the pre-written widths-only experimental
  fallback does not trigger and the failing regimes are
  named in every label. The wrong-verdict bar (at most
  0.08) passed in every cell (highest 0.010). The width
  bar failed in two two-stage cells (near_edge 15.7%,
  opposite_side 23.3%); one-stage widths were within 5%
  in all six regimes. near_edge recommended in only 48
  of 200 pilots and is reported unjudged. Full record in
  VALIDATION.md and tests/recovery/RESULTS.md.

## [0.2.2] - 2026-12-08

### Added
- Study planner: the conservative level is now a caller
  parameter (`level`, default 0.80 — unchanged). A quick
  mode (`quick=True`) lowers the default simulation count
  to 50 for interactive use; an explicit `n_sim` always
  wins, and the mode and count used are printed in the
  output with the Monte Carlo SEs.
- Study planner: no more dead ends. When no grid design
  reaches the target, the output returns the best design
  in the grid (highest conservative simulated decisive
  probability, with its Monte Carlo SE) and a rough
  extrapolated (n × R) that would reach the target,
  marked as an extrapolation in the JSON field and the
  rendering. The status remains "no recommendation" —
  neither the best design nor the extrapolation is a
  recommendation. Recommended and best designs flag when
  they sit on the grid edge (the largest n or R in the
  grid).

### Changed
- Study planner: the default grids are wider — n up to
  2400 (was 1200), R up to 30 (was 20). A full-mode call
  at defaults takes roughly 500 seconds on the validation
  machine (was about 200); every call prints its own
  runtime.

### Validation
- Planner round validation (design, bars and the level
  decision rule frozen in tests/recovery/RESULTS.md,
  committed on their own and pushed to GitHub on their
  own before the run — GitHub bars commit 5776f70d,
  2026-12-08T03:21:37Z, with a pre-run seed-series
  correction in 31ede8d2; three regimes × two levels,
  M = 1000 fresh studies per cell): the decisive bar
  (realised rate at least 0.75 wherever a design was
  recommended) FAILED in all four regime × level cells
  where a design was recommended — realised 0.058 and
  0.065 in the opposite-side regime (the pilot read
  −2.8 SEs past the far side of the band, so the smallest
  grid design priced as decisive at the conservative
  centre) and 0.643 and 0.432 in the pilot-error regime.
  The 0.70 level failed wherever 0.80 did, so the
  pre-written decision rule keeps the default level at
  0.80. Where the planner declined to recommend (the
  near-edge regime), realised rates at the best designs
  (0.320, 0.124) confirmed the decline. Widths passed in
  three of six measured designs. The planner's labels are
  updated in the README, in VALIDATION.md and in its own
  output note: a recommended design is a floor to plan
  around, not a promise.
- VALIDATION.md: the v0.2.1 planner section gains the
  plain statement that its mixed-R pass shows the
  recommendation is safe, not that the projection is well
  calibrated (conservative centre 0.73 below the band,
  sized for refine; truth 0.90 delivered accepts;
  overshoot 0.978 against the 0.80 target), mirrored in
  the README.

## [0.2.1] - 2026-12-06

### Fixed
- Study planner: the decisive probability that chooses the
  recommended design is no longer the v0.2.0 normal
  approximation centred at the pilot's point ratio — the
  projection that failed its validation (realised 0.679 and
  0.572 against projected 0.800 and 0.811). `plan_study` now
  reports two decisive projections per design: the point-based
  normal approximation (kept, for comparison, never the basis
  of the recommendation) and a conservative simulated one —
  studies simulated from the pilot's fitted components,
  centred at a conservative ratio (the end of the pilot's
  interval for the log ratio closest to the nearest
  equivalence-band edge, at a one-sided 80% level), each read
  with the shipped gate itself (bootstrap interval, boundary
  rule, cut regimes, directional decision) on unit-level
  sufficient statistics. The recommended design is chosen on
  the conservative simulated probability. The simulation count
  is caller-settable (`n_sim`, default 200, with a `seed`
  argument); each design reports the Monte Carlo SE of its
  simulated probability, and the output states the simulation
  runtime at the settings used (about 200 seconds for the
  full default grid at the default count on the validation
  machine). The analytic influence-function CI widths are
  unchanged.

### Validation
- Planner fix validation (design, conservative level and
  bars frozen in tests/recovery/RESULTS.md in their own
  commit before the run; four regimes, M = 1000 fresh
  studies at the recommended design where one was made):
  the decisive bar (realised rate at least target − 5
  points, 0.75) PASSED in the one regime where the planner
  recommended a design — realised 0.978 (± 0.005) at
  n = 1200, R = 8 from a mixed-R pilot, against the
  planner's conservative projection of 0.870. The
  pre-committed fallback (removing the recommendation) does
  not trigger. In the other three regimes (pilots of
  100–200 units per side) no grid design reached the 0.80
  target on the conservative projection, so the planner
  made no recommendation — reported as such, not smoothed
  over. The width bar FAILED in the measured regime: from
  the mixed-R pilot the projected width overstated the
  realised mean width by 18.4% (bar 12%), in the
  conservative direction; widths remain validated from
  uniform-R pilots (5–9% in v0.2.0). Both labels are
  carried in the README, in VALIDATION.md, and in the
  planner's own output note.

## [0.2.0] - 2026-12-06

### Added
- Study planner: `plan_study(pilot, replicate_scope="seed_only")`
  projects units × draws for a decisive gate verdict from a
  pilot table. Per candidate design it reports the projected
  90% CI width for the log spread ratio and the projected
  probability of a decisive verdict (accept or refine), and
  marks the cheapest design reaching a caller-set target
  (default 0.80) under a caller-set per-unit / per-draw cost
  model. The projections are analytic — influence-function
  variances decomposed into a between-unit part (empirical,
  rescaled to the design) and a noise part (normal theory) —
  with no bootstrap and no F3 repeat SDs. The planner emits no
  verdict and refuses in F1's vocabulary (A8 scope, A5
  no-replicates, A1 tau2 at the boundary, A10 pilot below the
  gate's 100-unit floor).

### Validation
- Planner validation (designs and bars frozen in
  tests/recovery/RESULTS.md before the run; M = 1000 simulated
  studies per regime at the recommended design, read with the
  shipped gate): projected CI widths are validated — within
  5–9% of the realised mean width in both regimes. Projected
  decisive probabilities are optimistic in both regimes
  (realised 0.679 and 0.572 against projected 0.800 and
  0.811, against a pre-written 0.06 bar), and are labelled as
  upper bounds in the README, in VALIDATION.md, and in the
  planner's own output. The approximation was not re-tuned.

## [0.1.2] - 2026-12-06

### Validation
- Mixed-R coverage validation (new suite regimes, bars
  frozen before the run): designs with half the units at
  R = 1 — the imputation path — are coverage-validated at
  noise SD 1.0 (coverage 90.5% among produced at M = 1000,
  wrong-decisive 0.6%; A1 refuses 17.8% of datasets). At
  noise SD 1.5 the same design refuses (A1) on 99.4% of
  datasets — too few produced to measure; that regime is a
  cut, named in VALIDATION.md.


### Fixed
- Version consistency: the release is 0.1.2 in all three
  places (pyproject.toml, CITATION.cff,
  `spreadgate.__version__`), with a test keeping them in
  step; 0.1.1 shipped with `__version__` still reading
  "0.1.0". The CI workflow is now on the default branch.
- Single-replicate imputation in F1 now uses the pooled per-draw
  variance, sum((R-1) s^2) / sum(R-1), instead of the median.
  The median of a sample variance is biased low (median of
  chi2_4/4 is about 0.84 at R = 5), so R = 1 cells got too little
  noise and tau2 came out high by about 0.16 x sigma^2 x the
  imputed share: mean tau2-hat 1.17 against a true 1.00 at
  sigma = 1.5 with half the cells at R = 1 (1.07 at sigma = 1).
  After the fix: 0.99 on both. Because tau2 is no longer
  inflated, high-noise mixed designs can now hit the boundary
  refusal (A1) more often.

### Docs
- README install line points at the GitHub source until the
  package is on PyPI; the lognormal abstain count quotes the
  confirmatory suite (744 of 1000), not an earlier probe.

## [0.1.1] - 2026-12-06

### Fixed
- Single-replicate imputation in F1: a cell with R = 1 inside an
  otherwise replicated side was assigned the median of
  within_var / R from the other cells (a value already divided
  by their R), understating its noise and inflating tau2 (probe:
  mean tau2-hat 1.92 against a true 1.00). It now gets the
  median per-draw variance divided by its own R (probe after
  the fix: 1.07). The imputed-cell count and share are printed
  in the verdict block, not only in the JSON.
- Gate floor: the gate now decides at 100+ units per side
  (FEW_UNITS_FLOOR 50 -> 100); below that, A10 abstains. Probe
  regimes at n = 60 and n = 80 showed wrong-decisive rates of
  2.7% and 2.3% against the 2% bar; both regimes are kept in
  the suite as evidence for the floor.
- The `seed+<dimension>` replicate scope is refused (A8) in
  this version: pooling within unit x config cells counts
  unit x config interaction as between-unit spread, and the
  path is not validated. The refusal message says what to do
  instead (declare `seed_only` within a single configuration,
  or run each configuration separately). The pooling code is
  retained, unreachable from the public API.

### Changed
- F3 interval rebuilt. The previous outer-bootstrap interval
  covered the mean over subsamples of one fixed sample — a
  quantity no user computes — so it was not re-validated at a
  larger M. The candidate interval is now a PPI-style Wald
  interval at the user's actual calibration size n, with
  cross-fitted power tuning. Validation (fresh population
  draws per replication, M = 2000, band [88%, 92%] at
  n = 50, 100, 300): 85.7%, 88.6%, 88.9% — n = 50 misses the
  band, so F3 intervals remain WITHHELD and F3 stays
  point-only. Repeat precision is now finite-population
  corrected (divided by sqrt(1 - n/N)) and labelled as such,
  and curve points are labelled as the average over
  subsamples of this dataset.
- Validation: a confirmatory recovery-suite run with the
  v0.1.0 cut-offs frozen — fresh base seeds, separate data
  and bootstrap random streams, Monte Carlo SEs reported
  beside every rate, and new regimes (at-bound truths 0.80
  and 1.25, n = 60 and n = 80, lognormal unit effects, a
  boundary design at n = 600, unbalanced at n = 150). See
  VALIDATION.md, rewritten from this run.
- Development status classifier: Alpha.

## [0.1.0] - 2026-12-06

First tagged release.

### Added
- F1: seed-corrected spread from replicate data (unit-specific
  seed-noise subtraction), with the enforced replicate contract
  (an explicit `replicate_scope` declaration; `seed_only` or
  `seed+<dimension>`; a config column for non-seed scopes).
- F2: the directional spread equivalence gate — TOST on the log
  spread ratio against [0.80, 1.25] by default, with computed
  abstentions (A4 crossed seeds, A9 heavy tails, A10 few units)
  and refusals (A1 boundary/truncation, A5 degenerate inputs,
  A6 pairing failures, A7 bounded/discrete scales, A8 contract
  violations).
- F3: the recalibration curve for paired one-draw data —
  bias-corrected PPI-style rectified variance per calibration
  size, reported as point estimates with repeat precision.
  Intervals are withheld: no construction has passed coverage
  validation yet (see VALIDATION.md).
- One entry point, `report(df, mode=...)`; `build_report` and
  `build_f1_report` remain as the mode-specific names.
- VALIDATION.md: the recovery-suite evidence for every claim
  above, including the regimes that are cut and the decisive-
  error bars that apply at near-bound truths.
- `examples/`: a runnable example on bundled synthetic data and
  a Twin-2K notebook for Colab.

### Fixed (correctness, found by review before this release)
- F1 no longer drops rows with missing `unit_id`/`replicate`
  silently; it refuses (A5) with the counts.
- A caller-asserted correction in the one-draw mode can no
  longer produce "accept": the assertion is labelled, the
  A9/A10 guards apply, and accept is withheld.
- The F3 curve is built from single calibration draws (no
  inner bootstrap, no calibration/held-out leakage), the
  rectified variance is bias-corrected, and the tuning
  variance accounts for the calibration sample being a subset
  of the full sample.
- The F1 boundary refusal depends on the estimate's precision
  (bootstrap truncation fraction and relative SE of tau2), not
  only on the noise floor: precise large-n boundary estimates
  now ship instead of being refused.
- Unpaired data in the one-draw mode skips the F3 curve with a
  note instead of refusing the whole report.
- Installing the package (`pip install .`) failed: the PEP 639
  SPDX `license` field and the legacy `License ::` trove
  classifier were both set, which current setuptools refuses.
  The classifier is removed (the SPDX field stays), and a
  packaging test plus a non-editable install step in CI guard
  against the regression. The test suite had not caught this
  because it imports the source tree without installing.
