# Changelog

All notable changes to spreadgate are recorded here. The format
follows Keep a Changelog; versions follow semantic versioning.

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
