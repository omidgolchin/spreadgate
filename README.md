# spreadgate

[![CI](https://github.com/omidgolchin/spreadgate/actions/workflows/ci.yml/badge.svg)](https://github.com/omidgolchin/spreadgate/actions/workflows/ci.yml)

spreadgate judges whether a simulated population reproduces how much
real units **differ** — the spread — separating run-to-run (seed)
noise from genuine between-unit differences, and saying so when the
data cannot decide.

Spread is where simulated populations quietly fail: LLM twins,
silicon samples and digital twins routinely come out too uniform,
and every downstream use that depends on heterogeneity — segment
sizes, targeting, tail risk, power calculations — inherits the
error. A mean can match while the spread is wrong by a third.

## Use it when / don't use it when

Use it when:

- you have a simulated population and a real reference, and a
  decision depends on how much units differ;
- your simulator or model gives you replicate draws per unit and
  you need the spread with the seed noise taken out;
- you are planning a paired human calibration sample and need to
  know how much paired data a spread correction would take.

Don't use it when:

- you care about means, levels, correlations or factor structure —
  other tools check those; spreadgate checks spread only;
- your units are cluster-correlated (students in schools declared
  as units): declare the cluster as the unit, or don't use it;
- your outcome is a Likert-type or ceiling-piled scale and you
  need a gate verdict: F1 refuses there by design.

## Install and quickstart

```
pip install spreadgate        # or, from a checkout: pip install .
```

```python
import pandas as pd
import spreadgate as sg

# long table: unit_id, source ("real"/"sim"), value, optional replicate
df = pd.read_csv("panel.csv")

# one draw per unit
print(sg.render_markdown(sg.build_report(df, run_curve=False)))

# several draws per unit (seeds)
print(sg.render_markdown(sg.build_f1_report(df, replicate_scope="seed_only")))
```

The one-draw call on a 300-unit paired panel (simulated twins that
compress the spread) prints:

```
# spreadgate report

## Verdict
verdict: descriptive_only
spread ratio (sim/real): 0.764227
90% CI: [0.727004, 0.798958]
equivalence bounds: [0.8, 1.25]
correction status: real=uncorrected, sim=uncorrected
correction basis: none: one-draw data, no correction claimed
replicate scope: none / one draw
gate level: unit-level score (the unit's mean across its rows/items)
gating mode: neither_corrected_descriptive_only
conditional on the declared unit and replicate definitions
```

One entry point covers both modes if you prefer it:
`sg.report(df, mode="one_draw")` or `sg.report(df,
mode="replicates", replicate_scope="seed_only")`. The verdict is
`descriptive_only`, not a pass: with one draw per unit there is
nothing to correct with, and the library says so.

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
statistics (one row per unit × source: unit value = mean of the
unit's rows, row count, within-unit variance, item count). All
resampling operates on that aggregated frame. Rows with missing
`unit_id` or `replicate` values are never dropped silently: F1
refuses and reports the counts.

## Which mode do I need

| Your data | Mode | What you get |
|---|---|---|
| One draw per unit, same units on both sides (paired) | `report(df, mode="one_draw")` | Descriptive spread ratio + the F3 recalibration curve |
| One draw per unit, different units (unpaired) | `report(df, mode="one_draw")` | Descriptive spread ratio; the curve is skipped with a note (it needs pairing) |
| Replicate draws per unit (seeds / reruns) | `report(df, mode="replicates", replicate_scope=...)` | F1: seed-corrected spread + the gate |
| Real side exists only as a published SD and n | `build_f1_report(df_sim, replicate_scope=..., reference_sd=..., reference_n=...)` | F1 against the reference summary; the interval is labelled not coverage-validated |

Any replicate-using path requires an explicit `replicate_scope`
declaration — there is no default, and omitting it raises a
refusal that says what to declare. Allowed declarations are
`seed_only`, or `seed+<dimension>` (e.g. `seed+prompt`) when
replicates span a configuration dimension; the second form
requires a `config` column, and estimation then pools within
(unit × config) cells. The declared scope is printed inside the
verdict block.

## What the verdicts mean

The gate is an equivalence test (TOST) on the log spread ratio
against bounds of [0.80, 1.25] by default, read off a 90%
bootstrap interval. Whether a verdict may fire depends on the
correction status of the two sides: an uncorrected sim side
biases the ratio up (its spread still contains seed noise); an
uncorrected real side biases it down.

| verdict | meaning |
|---|---|
| `accept` | the interval sits inside the bounds and both sides carry a package-computed correction: the spreads are equivalent at the stated bounds |
| `refine` | the interval sits entirely outside a bound, in a direction the known bias cannot explain away: the simulated spread is too narrow (or too wide) |
| `abstain` | the data cannot decide — always computed, with the interval, the bias directions, and projected widths at larger unit counts attached |
| `descriptive_only` | neither side is corrected, so opposing biases make the net direction unidentified: ratio and interval are reported, the gate does not fire |
| `refused` | no estimate is produced; the report carries a refusal code and the components instead |

Refusal and abstention codes (one table for all of them):

| code | what triggers it | outcome |
|---|---|---|
| A1 | a corrected side's τ̂² truncates at 0, or sits at/below its seed-noise floor with precision too low to resolve the boundary | refused; components reported, no ratio |
| A4 | crossed seeds: replicate labels align across units and the shared seed component is material | gate abstains; ratio and a diagnostic interval reported |
| A5 | degenerate input: missing columns, missing/non-numeric values, missing `unit_id`/`replicate` rows, an empty side, or no replicates anywhere on the F1 path | refused with the specific cause (and row counts, for missing keys) |
| A6 | pairing failure for the curve: zero, partial, or duplicated unit overlap | refused on the curve path; in the one-draw report the curve is skipped with a note instead |
| A7 | bounded/discrete scale cut: ≤ 7 distinct values or ≥ 50% of draws piled on one boundary value (Likert/ceiling) | refused |
| A8 | replicate-contract violation: scope missing, not on the whitelist, or a non-`seed_only` scope without a config column | refused, with what to declare instead |
| A9 | heavy-tailed unit means (a side's excess kurtosis > 2) | gate abstains; the interval is not coverage-validated under heavy tails |
| A10 | the smaller side has fewer than 50 units | gate abstains; ratio and interval reported for diagnosis |

A correction flag in the one-draw mode (`real_corrected=True`)
is the caller's assertion, not something the package can verify
from one draw per unit: it is labelled caller-asserted in the
report, the A9/A10 guards apply to it, and `accept` is withheld
on an asserted correction — accept requires the package-computed
correction from the replicates mode.

The gate operates on the **unit-level score** (each unit's mean
across its rows/items); that level is stated in the verdict
block. When the input has an `item` column, the report also
carries per-item spread ratios (count, median, IQR) alongside,
because the two levels can disagree.

## Where it works

| mode | validated for | refuses / abstains / not validated |
|---|---|---|
| F1 (replicates) | balanced or unbalanced replicate designs, moderate seed share, bounded outcomes; the gate decides at ≳ 50 units per side, the interior (bootstrap-t) interval at ≳ 100 | refuses: Likert/ceiling scales (A7), R = 2 at high seed share, unresolved τ̂² boundary (A1). Abstains: crossed seeds (A4), heavy tails (A9), < 50 units (A10). Reference-summary interval labelled not coverage-validated. Not validated under heavy-tailed unit effects; cluster-correlated units out of scope |
| One-draw gate | a descriptive ratio with bias directions, on any paired or unpaired table | never gates: with neither side corrected the verdict is `descriptive_only` by construction |
| F3 curve (paired) | point estimates of the rectified variance per calibration size, with the draw-to-draw precision at each size | intervals withheld — no construction has passed coverage validation yet (see VALIDATION.md) |

The full evidence — every regime, its coverage, and the cuts —
is in [VALIDATION.md](VALIDATION.md). Two worked demos are in
`demos/` (Twin-2K-500 twins; an LLM corpus against a published
survey reference), and `examples/` has a runnable example on
bundled synthetic data plus a Colab notebook.

## What this does not check

Means/levels, item-level response patterns, subgroup gaps, and
factor structure are not assessed; spread equivalence is not
evidence on any of them.

## Citation

If you use spreadgate, please cite it — see
[CITATION.cff](CITATION.cff).

## Licence

MIT — see [LICENSE](LICENSE). Copyright (c) 2026 Omid Golchin.

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md). The short version: every
fix ships with the test that would have caught the bug, and a
regime that fails its coverage band is cut, never shipped with a
weakened interval.
