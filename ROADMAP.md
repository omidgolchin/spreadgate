# Roadmap

What is deliberately NOT in v0.1.0. These are logged so the
scope stays visible; nothing here is built, and what goes into
v0.2 is a decision for after v0.1.0 has real users.

## Candidates for v0.2 (unbuilt)

- **Study planner**: units × draws needed for a decisive
  verdict, from a pilot — the abstention already projects
  interval widths at 2× and 4× units; a planner turns that
  into "collect n units × R draws" and trades units against
  seeds. Built on analytic influence-function variances, not
  bootstrap widths or F3 repeat SDs.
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
  components, the F3 curve, per-item ratios.
- **A CLI**: `spreadgate check data.csv --scope seed_only`
  printing the markdown report.

## Later sketches (unapproved)

- **Per-item gating with multiplicity control**: today the
  per-item section reports median/IQR only; gating per item
  needs a multiplicity rule.
- **Subgroup spread**: within-group spread ratios (age,
  income, region) — a population can match overall spread
  while collapsing inside groups.
- **A docs site**: guide, API reference, "which mode do I
  need".
- **A Hugging Face Space**: upload a CSV, see the report —
  a showcase, after the library itself is right.
- **Adapters**: read Twin-2K and Keough-style outputs
  directly; return results in shapes other tools consume.

| Version | Goal | Contents |
| --- | --- | --- |
| v0.2 | Usable by a stranger in 5 minutes | From the list above, as chosen |
| v0.3 | Covers real study designs | Per-item gating, subgroup spread, cluster-aware resampling, reliability-bounded refine |
| v1.0 | Citable | A short paper, a stable API, adapters |

## Out of scope, permanently

Means and levels, correlations, and factor structure belong to
other tools (a validity ladder for levels and structure;
ppi_py for prediction-powered means and regressions).
spreadgate stays the spread layer.
