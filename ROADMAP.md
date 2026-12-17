# Roadmap

What is built, and what is deliberately not built yet. Nothing
under "Candidates" exists in the package; which of them comes
next is a decision for after the current release has real users.

## Built (see CHANGELOG.md)

- F1 seed-corrected spread with the equivalence gate
  (accept / refine / abstain), refusal codes, and the replicate
  contract.
- The one-draw descriptive report and the F3 recalibration
  curve (point estimates; intervals withheld).
- Reference-summary mode (real side as a published SD and n).
- The study planner, `plan_study` / `plan_stage2`
  (experimental; a revised version is in validation on `main`).
- A command-line tool (`spreadgate check | gate | plan`), a
  documentation site, and the PyPI package.

## Candidates (unbuilt)

- **Quantile / tail spread**: IQR ratio and P90/P10 ratio —
  robust where F1's variance-based spread is not validated
  (heavy tails), and tails are where uniform simulated
  populations fail most. Descriptive, uncorrected ratio only;
  seed correction for quantiles is open.
- **Reliability-bounded refine**: the caller gives a lower
  bound rho on the real measure's reliability; the true ratio
  is then at most observed / sqrt(rho), and `refine` fires
  when the interval's upper end / sqrt(rho) is below the lower
  equivalence bound.
- **A `cluster` column**: cluster-aware resampling, removing
  the documented scope exclusion for cluster-correlated units.
- **Plots**: ratio-with-interval against the bounds, variance
  components, the F3 curve, per-item ratios, as part of the
  package API (today the only figure is the maintainer script
  `examples/make_gate_figure.py`).

## Later sketches (unapproved)

- **Per-item gating with multiplicity control**: today the
  per-item section reports median/IQR only; gating per item
  needs a multiplicity rule.
- **Subgroup spread**: within-group spread ratios (age,
  income, region) — a population can match overall spread
  while collapsing inside groups.
- **A Hugging Face Space**: upload a CSV, see the report —
  a showcase, after the library itself is right.
- **Adapters**: read Twin-2K and Keough-style outputs
  directly; return results in shapes other tools consume.

| Milestone | Goal | Contents |
| --- | --- | --- |
| Real study designs | Cover the designs people actually run | Per-item gating, subgroup spread, cluster-aware resampling, reliability-bounded refine |
| v1.0 | Citable | A short paper, a stable API, adapters |

## Out of scope, permanently

Means and levels, correlations, and factor structure belong to
other tools (a validity ladder for levels and structure;
ppi_py for prediction-powered means and regressions).
spreadgate stays the spread layer.
