# spreadgate

[![CI](https://github.com/omidgolchin/spreadgate/actions/workflows/ci.yml/badge.svg)](https://github.com/omidgolchin/spreadgate/actions/workflows/ci.yml)
[![Python](https://img.shields.io/badge/python-3.10--3.13-blue)](https://www.python.org)
[![Licence: MIT](https://img.shields.io/badge/licence-MIT-blue)](https://github.com/omidgolchin/spreadgate/blob/main/LICENSE)
[![PyPI](https://img.shields.io/pypi/v/spreadgate)](https://pypi.org/project/spreadgate/)
[![Docs](https://img.shields.io/badge/docs-omidgolchin.github.io-blue)](https://omidgolchin.github.io/spreadgate/)

**spreadgate checks whether a simulated population reproduces how
much real units differ — the spread — with run-to-run (seed) noise
taken out, and it says so when the data cannot decide.**

**Who it's for.** Researchers using LLM twins or silicon samples
in marketing, survey and social science; people building
agent-based models or digital twins; anyone validating a
simulated population against real data. The typical question:
"my twins match the mean — do they also differ from each other as
much as real people do?" Full documentation:
[omidgolchin.github.io/spreadgate](https://omidgolchin.github.io/spreadgate/).

## The problem

Simulated populations — LLM twins, silicon samples, agent-based
models, digital twins — routinely match the mean and lose the
spread. The simulated units come out too uniform (or, less often,
too dispersed), and every downstream use that depends on
heterogeneity — segment sizes, targeting, tail risk, power
calculations — inherits the error. A mean can match while the
spread is wrong by a third.

The naive check is also rigged: if each simulated unit is one draw
from a stochastic model, the observed spread mixes genuine
between-unit differences with run-to-run noise, so the raw ratio
of standard deviations is biased before you start. And a single
"close enough?" number, with no pre-set band and no licence to
abstain, forces a verdict the data may not support. What was
missing is a check that removes the seed noise first, judges the
corrected ratio against a band chosen in advance, and is allowed
to abstain when the data cannot decide. That is the whole of
spreadgate.

## What spreadgate answers

Given a long table of real and simulated outputs (one row per
unit × draw), spreadgate answers three questions:

1. **Is the spread real?** With replicate draws per unit, it
   separates seed noise from between-unit spread (a
   variance-components correction) and reports the corrected
   spread ratio, sim/real, with a 90% interval.
2. **Does it match, yes or no?** An equivalence gate (TOST) reads
   the interval against a band you set in advance — [0.80, 1.25]
   by default — and returns **accept**, **refine** (the simulated
   spread is too narrow or too wide), or a computed **abstain**
   when the data cannot decide. When the data cannot support any
   estimate, it **refuses**, with a code that says why.
3. **How much data would a decisive answer take?** From a pilot,
   a study planner projects units × draws designs (experimental —
   see the status table).

## Install

```
pip install spreadgate
```

The `cli` extra adds Parquet input for the command line
(`pip install "spreadgate[cli]"` — it pulls in pyarrow; CSV
works without it). From GitHub:
`pip install git+https://github.com/omidgolchin/spreadgate`.
From a checkout: `pip install .`. Requires Python 3.10+;
dependencies are numpy, pandas and scipy.

Verify the install:

```
python -c "import spreadgate; print(spreadgate.__version__)"
spreadgate --help
```

## Quickstart

```python
import numpy as np
import pandas as pd
import spreadgate as sg

rng = np.random.default_rng(7)
rows = []
for unit in range(400):
    real_effect = rng.normal(0, 1.0)
    sim_effect = rng.normal(0, 0.7)    # sim units differ too little
    for rep in range(5):               # 5 replicate draws per unit
        rows.append((unit, "real", rep, real_effect + rng.normal(0, 0.8)))
        rows.append((unit, "sim", rep, sim_effect + rng.normal(0, 0.8)))
df = pd.DataFrame(rows, columns=["unit_id", "source", "replicate", "value"])

report = sg.report(df, mode="replicates", replicate_scope="seed_only")
print(sg.render_markdown(report))
```

This runs in a couple of seconds. The head of the verdict
block of the output:

```
verdict: refine
spread ratio (sim/real): 0.720712
90% CI: [0.655748, 0.788401]
equivalence bounds: [0.8, 1.25]
correction status: real=corrected, sim=corrected
replicate scope: seed_only
…
```

Read it as: after removing seed noise from both sides, the
simulated spread is 0.72× the real spread, and the whole interval
sits below the 0.80 lower bound — **refine**: the simulated
population is too uniform. Note what the correction did: the
*uncorrected* ratio is 0.758; removing the seed noise moved the
read further from the band, not closer. The verdict word never
travels alone — the rendering always carries the ratio, interval,
bounds, correction status and declared scope with it, and the
same document is available as JSON (`sg.to_json(report)`).

With one draw per unit instead, use
`sg.report(df, mode="one_draw")`: you get a descriptive ratio
with bias directions, plus — when the same units appear on both
sides — a recalibration curve showing how much paired real data
a correction would need. One-draw data never produces a gate
verdict; there is nothing to correct with.

Optional second step — planning (experimental). Three small
example tables ship inside the package, so this runs as-is after
install:

```python
import spreadgate as sg
from spreadgate.datasets import load_example

pilot = load_example("pilot")   # bundled pilot: 250 units x 5 draws
plan = sg.plan_study(pilot, replicate_scope="seed_only", quick=True,
                     n_grid=(100, 200, 400), r_grid=(5, 10))
print(sg.render_planner_markdown(plan))
```

On this reduced grid the call takes seconds and recommends
400 units × 5 draws at an assurance of 0.82 (Monte Carlo SE
0.07). Drop the grid arguments for the full search — that takes
minutes even in quick mode, and every call prints its own
runtime. The recommendation is marked experimental in the
output; see the planner section below for why.

![The gate on the bundled replicates example: corrected ratio 0.77, 90% CI [0.65, 0.89], against the equivalence band [0.80, 1.25]. The interval straddles the lower bound, so the gate abstains.](https://raw.githubusercontent.com/omidgolchin/spreadgate/main/docs/assets/gate_interval.svg)

*The gate on the bundled `replicates` example
(`load_example("replicates")`, 200 units × 5 draws per side):
corrected ratio 0.77, 90% CI [0.65, 0.89]. The interval
straddles the lower bound, so the gate **abstains** — the honest
answer at that sample size. Generated by
`examples/make_gate_figure.py` in the
[repository](https://github.com/omidgolchin/spreadgate/tree/main/examples).*

## How it works

Run each simulated unit several times. Measure how much a unit's
own runs vary — that is seed noise, not real difference. Subtract
it from the observed spread on each side, compare the remaining
between-unit spread (simulated ÷ real), and check whether the
90% interval for that ratio sits inside a band you chose before
looking. Formally: a method-of-moments variance-components
correction, a bootstrap-t interval, and a TOST equivalence gate
on the log ratio — the
[concepts page](https://omidgolchin.github.io/spreadgate/concepts/)
walks through each piece in plain words.

**What to do with each verdict.** *Accept*: the spreads match at
your band; proceed. *Refine, too narrow*: your simulated units
are too uniform — widen whatever drives heterogeneity (persona
diversity, temperature, population sampling). *Refine, too wide*:
the opposite — rein it in. *Abstain*: the data cannot decide yet,
usually more units or more draws per unit; the report projects
the interval width at larger designs. *Refused*: no estimate is
supportable; the refusal code says why and what to change.

## Command line

The `spreadgate` command reads a long table (CSV, or Parquet
with the `cli` extra) with unit, draw, value and source columns.
The bundled examples double as files:

```
REP=$(python -c "from spreadgate.datasets import example_path; print(example_path('replicates'))")
spreadgate check "$REP" --scope seed_only
```

```
# spreadgate report (F1: seed-corrected spread)

## Verdict
verdict: abstain
spread ratio (sim/real): 0.766555
90% CI: [0.650623, 0.891261]
interval method: bootstrap-t (interior regime)
equivalence bounds: [0.8, 1.25]
correction status: real=corrected, sim=corrected
…
```

`gate` prints just the verdict block, against bounds you set;
add `--json` to any command for the full JSON document instead
of the markdown rendering:

```
spreadgate gate "$REP" --scope seed_only --band 0.8 1.25
```

```
verdict: abstain
spread ratio (sim/real): 0.766555
90% CI: [0.650623, 0.891261]
equivalence bounds: [0.8, 1.25]
correction status: real=corrected, sim=corrected
correction basis: computed by spreadgate from the replicate data
replicate scope: seed_only
gating mode: full_gate
reason: 90% CI straddles an equivalence bound.
conditional on the declared unit and replicate definitions
```

`plan` sizes a study from a pilot (experimental — see the
planner section):

```
PILOT=$(python -c "from spreadgate.datasets import example_path; print(example_path('pilot'))")
spreadgate plan --pilot "$PILOT" --scope seed_only --quick \
    --n-grid 100,200,400 --r-grid 5,10
```

```
# spreadgate study planner
…
## Recommended design
recommendation status: experimental — the planner failed 2 of the 5 judged setups in its v0.3.0 validation; the projected widths are the more reliable output (see the projection note below)
target decisive probability (assurance): 0.8
collect n_units 400 per side x R 5 draws per unit
assurance (decisive probability averaged over the pilot's uncertainty): 0.82 (Monte Carlo SE 0.069602)
…
```

Exit codes: 0 for an answer (abstain and descriptive-only are
answers), 2 for usage/input errors naming the column at fault,
3 for refusals, with their code. See the
[CLI reference](https://omidgolchin.github.io/spreadgate/cli/)
for every flag.

## When not to use it

- **You care about means, levels, correlations or factor
  structure.** spreadgate checks spread only; other tools check
  those.
- **Your units are cluster-correlated** (students within schools
  declared as units). The interval is not validated there and the
  input schema cannot detect it: declare the cluster as the unit,
  or don't use it.
- **Your outcome is a Likert-type or ceiling-piled scale** and
  you need a gate verdict: the package refuses there by design.
- **You have fewer than 100 units per side** and need a verdict:
  the gate abstains below the floor its coverage was validated at.

Refusals and abstentions are computed results, each with a code —
see [Verdicts and refusal codes](https://github.com/omidgolchin/spreadgate#verdicts-and-refusal-codes)
below.

## Status

Every claim below is tied to the Monte Carlo record in
[VALIDATION.md](https://github.com/omidgolchin/spreadgate/blob/main/VALIDATION.md);
a regime that misses its bar is cut — the package refuses or
abstains there — never shipped with a weakened interval.

| function | status | what the record says |
|---|---|---|
| F1 seed-corrected spread + gate (`mode="replicates"`) | **validated** | 90% interval coverage inside [88%, 92%] across the validated regimes (balanced/unbalanced replicates, moderate seed share, near-Gaussian unit effects plus one clipped design, mixed-R at moderate noise); named regimes refuse or abstain instead |
| One-draw report (`mode="one_draw"`) | **validated as descriptive only** | ratio + bias directions; never gates, by construction |
| F3 recalibration curve (paired one-draw) | **partial** | point estimates ship; intervals are withheld — no construction has passed coverage validation yet |
| Reference-summary mode (real side as published SD + n) | **validated in the tested regime** | the interval measured 89.3% coverage at nominal 90% (M = 4000, fresh seeds; reference n = 400, sim 200 units x R = 5), inside the [88%, 92%] band; small reference samples are outside the measurement |
| Study planner (`plan_study` / `plan_stage2`) | **experimental** | shipped in full, but its recommendation failed 2 of 5 judged setups in its own validation; projected widths are the more reliable output |

## Verdicts and refusal codes

| code | what triggers it | outcome |
|---|---|---|
| A1 | a corrected side's τ̂² truncates at 0, or sits at/below its seed-noise floor with precision too low to resolve the boundary | refused; components reported, no ratio |
| A4 | crossed seeds: replicate labels align across units and the shared seed component is material | gate abstains; ratio and a diagnostic interval reported |
| A5 | degenerate input: missing columns, missing/non-numeric values, missing `unit_id`/`replicate` rows, an empty side, or no replicates anywhere on the F1 path | refused with the specific cause (and row counts, for missing keys) |
| A6 | pairing failure for the curve: zero, partial, or duplicated unit overlap | refused on the curve path; in the one-draw report the curve is skipped with a note instead |
| A7 | bounded/discrete scale cut: ≤ 7 distinct values or ≥ 50% of draws piled on one boundary value (Likert/ceiling) | refused |
| A8 | replicate-contract violation: scope missing or not on the whitelist; or any non-`seed_only` scope (the seed+<dimension> path is not validated in this version, with or without a config column) | refused, with what to declare instead |
| A9 | heavy-tailed unit means (a side's excess kurtosis > 2) | gate abstains; the interval is not coverage-validated under heavy tails |
| A10 | the smaller side has fewer than 100 units | gate abstains; ratio and interval reported for diagnosis |

A2 and A3 are reserved codes, not used in this version — the
table's jump from A1 to A4 is deliberate, not a missing row.

## Subgroups, shape, and the picture

Pooled spread can pass while every subgroup is too uniform, if
the simulated group means are too far apart. `subgroup_report`
runs the gate inside each subgroup and shows the pooled verdict
beside them:

```python
rep = sg.subgroup_report(df, by="segment",
                         replicate_scope="seed_only")
print(sg.render_markdown(rep))
```

Every subgroup is shown, small ones abstain with the reason
named (the gate does not decide below about 100 units per
side), intervals are per-subgroup not simultaneous, and there
is no family verdict. A subgroup verdict is about within-group
heterogeneity only; group means and gaps are not assessed.

Verdict blocks in replicates mode also carry descriptive
shape complements (null in reference-summary mode)
(mean-centred Wasserstein and energy distances via scipy):
shape beside spread, explicitly not a second gate.
`sg.plot_verdict(rep)` draws ratio and interval against the
band with the verdict on the figure (optional matplotlib:
`pip install "spreadgate[plot]"`). A worked example on real
data is in `examples/real_data_example.py`.

## Planning a study (experimental)

`plan_study(pilot, replicate_scope="seed_only")` takes a pilot
with replicates and projects, over a grid of units × draws
designs, the 90% interval width and the probability of a
decisive verdict. That probability is *assurance*: the decisive
share averaged over the ratios the pilot cannot rule out, with
studies simulated from the pilot's fitted components and read
by the shipped gate itself — never priced at a single
pilot-derived ratio, which is how the three earlier pricing
rules (v0.2.0–v0.2.2) each failed their validations. The
cheapest design whose averaged assurance reaches your
target (default 0.70, with a centre filter at 0.80) is
the recommendation, with a wrong-verdict probability
alongside; `plan_stage2` re-plans after a half-size first stage.
**The recommendation is experimental**: in the v0.3.0
validation it failed the decisive bar in 2 of 5 judged setups
(opposite_side and pilot_error — small or cross-band pilots),
and near_edge recommended too rarely to judge. The projected
interval widths are the more reliable output. Full history and
numbers:
[VALIDATION.md](https://github.com/omidgolchin/spreadgate/blob/main/VALIDATION.md).

## Input

One long table (a pandas DataFrame):

| column | meaning |
|---|---|
| `unit_id` | the unit (person, firm, scenario, run configuration) |
| `source` | `real` or `sim` |
| `value` | numeric outcome |
| `replicate` | optional seed/run id within a unit |
| `item` | optional item/question/task id (used for the `n_items` disclosure) |
| `config` | optional configuration column (in this version non-seed scopes refuse — see the replicate contract below) |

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
| A pilot with replicates, and the question is how much data a decisive verdict needs | `plan_study(pilot, replicate_scope="seed_only")` | A table of units × draws designs with projected interval widths and decisive probabilities, and the cheapest design at your target (the recommendation is experimental — see the planner section) |
| Real side exists only as a published SD and n | `build_f1_report(df_sim, replicate_scope=..., reference_sd=..., reference_n=...)` | F1 against the reference summary; the interval is coverage-validated in the tested regime shape (see [VALIDATION.md](https://github.com/omidgolchin/spreadgate/blob/main/VALIDATION.md)) |

Any replicate-using path requires an explicit `replicate_scope`
declaration — there is no default, and omitting it raises a
refusal that says what to declare. In this version the only
scope that runs is `seed_only` (replicates are repeated draws
under a single configuration). Every `seed+<dimension>`
declaration (e.g. `seed+prompt`) refuses (A8): the
seed+<dimension> path is not validated in this version —
declare `seed_only` within a single configuration, or run each
configuration separately. The declared scope is printed inside
the verdict block.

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
| F1 (replicates) | balanced or unbalanced replicate designs, moderate seed share, near-Gaussian unit effects plus one clipped (bounded) design; the gate decides at ≳ 100 units per side, the interior (bootstrap-t) interval at ≳ 100 | refuses: Likert/ceiling scales (A7), R = 2 at high seed share, unresolved τ̂² boundary (A1). Abstains: crossed seeds (A4), heavy tails (A9), < 100 units (A10). Mixed-R designs (some units with a single draw) are coverage-validated at noise SD 1.0 (90.5% among produced, with 17.8% A1 refusals); at noise SD 1.5 they refuse (A1) on 99.4% of datasets — too few produced to measure. Reference-summary interval coverage-validated in the tested regime shape (89.3% at M = 4000; reference n = 400, sim 200 x 5). Not validated under heavy-tailed unit effects; cluster-correlated units out of scope |
| One-draw gate | a descriptive ratio with bias directions, on any paired or unpaired table | never gates: with neither side corrected the verdict is `descriptive_only` by construction |
| F3 curve (paired) | point estimates of the rectified variance per calibration size, with the draw-to-draw precision at each size; each curve point is the average over subsamples of this dataset — the curve averages subsamples of one fixed sample and converges to the full-sample estimate, it is not what one calibration sample of size n delivers on a fresh population | intervals withheld — no construction has passed coverage validation yet; the Wald candidate interval is candidate_pending_validation only (see [VALIDATION.md](https://github.com/omidgolchin/spreadgate/blob/main/VALIDATION.md)) |

Skewed outcomes usually abstain: in the lognormal regime of
the confirmatory suite the heavy-tail screen (A9) fired on 744
of 1000 runs. Reference-summary mode cannot return `refine`
for a too-narrow sim: the uncorrected real side withholds that
verdict by the directional gating table — for example the
Keough DeepSeek slice at a corrected ratio of 0.31 abstains, it
does not refine.

The full evidence — every regime, its coverage, and the cuts —
is in
[VALIDATION.md](https://github.com/omidgolchin/spreadgate/blob/main/VALIDATION.md).
Two worked demos are in
[`demos/`](https://github.com/omidgolchin/spreadgate/tree/main/demos)
(Twin-2K-500 twins; an LLM corpus against a published survey
reference), and
[`examples/`](https://github.com/omidgolchin/spreadgate/tree/main/examples)
has runnable examples on the bundled synthetic data, including a
[Colab notebook](https://colab.research.google.com/github/omidgolchin/spreadgate/blob/main/examples/twin2k_colab.ipynb)
for the Twin-2K demo. Full documentation:
[omidgolchin.github.io/spreadgate](https://omidgolchin.github.io/spreadgate/).

## How it relates to other tools

spreadgate packages standard methods for one question: whether
simulated units differ as much as real ones. F1 is a
method-of-moments variance-components correction (the variance
of unit means minus their replicate noise); the gate is a two
one-sided tests (TOST) equivalence check on the log SD ratio;
the recalibration curve is a prediction-powered (PPI++-style)
estimate of the real variance. For prediction-powered means,
quantiles and regressions, use ppi_py.

## What this does not check

Means/levels, item-level response patterns, subgroup gaps, and
factor structure are not assessed; spread equivalence is not
evidence on any of them.

## Citation

If you use spreadgate, please cite it — see
[CITATION.cff](https://github.com/omidgolchin/spreadgate/blob/main/CITATION.cff).
Changes are recorded in
[CHANGELOG.md](https://github.com/omidgolchin/spreadgate/blob/main/CHANGELOG.md).

## Licence

MIT — see
[LICENSE](https://github.com/omidgolchin/spreadgate/blob/main/LICENSE).
Copyright (c) 2026 Omid Golchin.

## Contributing

See
[CONTRIBUTING.md](https://github.com/omidgolchin/spreadgate/blob/main/CONTRIBUTING.md).
The short version: every fix ships with the test that would have
caught the bug, and a regime that fails its coverage band is
cut, never shipped with a weakened interval.
