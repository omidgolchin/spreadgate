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

**How it relates to other tools.** spreadgate packages standard methods for one question: whether simulated units differ as much as real ones. F1 is a method-of-moments variance-components correction (the variance of unit means minus their replicate noise); the gate is a two one-sided tests (TOST) equivalence check on the log SD ratio; the recalibration curve is a prediction-powered (PPI++-style) estimate of the real variance. For prediction-powered means, quantiles and regressions, use ppi_py.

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
pip install "git+https://github.com/omidgolchin/spreadgate"   # or, from a checkout: pip install .
```

spreadgate is not on PyPI yet, so `pip install spreadgate` will not
find it.

```python
import pandas as pd
import spreadgate as sg

# long table: unit_id, source ("real"/"sim"), value, optional replicate
df = pd.read_csv("panel.csv")

# one draw per unit
print(sg.render_markdown(sg.build_report(df, run_curve=False)))

# several draws per unit (seeds)
df_rep = pd.read_csv("replicates.csv")
print(sg.render_markdown(sg.build_f1_report(df_rep, replicate_scope="seed_only")))

# planning a bigger study from a pilot: how many units x draws
# a decisive verdict needs. pilot.csv is a pilot drawn so the
# planner can price one (250 units x 5 draws per side; see
# examples/synthetic_example.py). At the default settings this
# call takes several minutes — it simulates whole studies.
df_pilot = pd.read_csv("pilot.csv")
print(sg.render_markdown(sg.plan_study(df_pilot, replicate_scope="seed_only")))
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

The planner call on `pilot.csv` prints (the 90-row candidate
table and the closing projection note are elided here; the
planner section below covers the note):

```
# spreadgate study planner

## Pilot
pilot spread ratio (sim/real): 1.024284
pilot log-ratio SE: 0.07108
assurance: 25 drawn ratios x 8 studies per design, draw centre pilot estimate (log ratio 0.023994)
replicate scope: seed_only
equivalence bounds: [0.8, 1.25]
real: n_units 250, R median 5.0, tau2 0.872225, per-draw noise variance 0.593143, seed share 0.119724
sim: n_units 250, R median 5.0, tau2 0.915103, per-draw noise variance 0.577742, seed share 0.112112

## Recommended design
target decisive probability (assurance): 0.8
collect n_units 300 per side x R 10 draws per unit
assurance (decisive probability averaged over the pilot's uncertainty): 0.83 (Monte Carlo SE 0.035998)
wrong-verdict probability: 0.005
projected decisive probability (point-based, for comparison): 0.938578
projected 90% CI width (log ratio): 0.20101
total cost: 1200.0
two-stage option: stage 1 = n_units 150 per side x R 10 draws per unit, then re-plan with plan_stage2 on the stage-1 data; the final verdict uses all data with the shipped gate.
cost model: 1.0 per unit, 0.1 per draw (both sides at the same design)
simulation: 25 draws x 8 studies = 200 studies per design, seed 20261205, gate bootstrap 500, runtime 1499.603329 seconds, mode full

## Candidate designs
[90 designs elided]
```

(The runtime above is what that run printed on a shared
machine; every call prints its own — see the planner
section for the range to expect.)

The same call on the `replicates.csv` pilot (spread ratio
0.77 — just outside the band, below the 0.80 lower bound,
so a decisive verdict needs a very tight interval) reaches
no design in the grid and says so, with the best design and
an extrapolation instead of a recommendation:

```
## Pilot
pilot spread ratio (sim/real): 0.766555
pilot log-ratio SE: 0.090916
assurance: 25 drawn ratios x 8 studies per design, draw centre pilot estimate (log ratio -0.265848)
[...]

## Recommended design
target decisive probability (assurance): 0.8
no design in the grid reaches the target decisive probability on the assurance projection, so there is no recommendation; the best design in the grid and a rough extrapolated size follow, and neither is a recommendation.
best design in the grid (not a recommendation): n_units 2400 per side x R 30 draws per unit
its assurance (decisive probability averaged over the pilot's uncertainty): 0.655 (Monte Carlo SE 0.071909)
its wrong-verdict probability: 0.005
its projected 90% CI width (log ratio): 0.068494
its total cost: 19200.0
note: the best design sits on the grid edge (the largest n_units or R in the grid) — the grid, not the cost model, bounded this choice; pass wider n_grid / r_grid to look beyond it.
extrapolated design (extrapolation, not a recommendation): n_units 11464 per side x R 8 draws per unit
extrapolated total cost: 41270.4
extrapolation basis: extrapolation: the analytic decisive curve averaged over the assurance draws, calibrated so it reproduces the best in-grid design's simulated assurance, inverted at the target decisive probability and priced on an extended ladder under the cost model. Rough by construction — an extrapolation, not a recommendation.
```

## Input

One long table (a pandas DataFrame):

| column | meaning |
|---|---|
| `unit_id` | the unit (person, firm, scenario, run configuration) |
| `source` | `real` or `sim` |
| `value` | numeric outcome |
| `replicate` | optional seed/run id within a unit |
| `item` | optional item/question/task id (used for the `n_items` disclosure) |
| `config` | optional configuration column (in v0.1.1 non-seed scopes refuse — see the replicate contract below) |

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
| Real side exists only as a published SD and n | `build_f1_report(df_sim, replicate_scope=..., reference_sd=..., reference_n=...)` | F1 against the reference summary; the interval is labelled not coverage-validated |

Any replicate-using path requires an explicit `replicate_scope`
declaration — there is no default, and omitting it raises a
refusal that says what to declare. In v0.1.1 the only scope that
runs is `seed_only` (replicates are repeated draws under a single
configuration). Every `seed+<dimension>` declaration (e.g.
`seed+prompt`) refuses (A8): the seed+<dimension> path is not
validated in this version — declare `seed_only` within a single
configuration, or run each configuration separately. The declared
scope is printed inside the verdict block.

## Planning the size of a study

**Experimental.** The planner shipped in full, but its
recommendation failed 2 of the 5 judged setups in its own
validation (see "Planner status, plainly" below); treat the
recommendation as experimental and the projected interval
widths as the more reliable output.

A pilot with replicates can also answer the design question:
how many units, and how many draws per unit, does a decisive
verdict need? `plan_study` takes the pilot's variance components
(the between-unit spread and the per-draw noise, estimated the
same way F1 estimates them) and projects, for a grid of designs,
the 90% interval width and the probability that the gate's
interval lands entirely inside the bounds (accept) or entirely
outside on one side (refine). The interval widths are analytic
(influence-function variances). The decisive probability that
chooses the recommendation is ASSURANCE: it is not priced at
the pilot's estimated ratio, nor at any single cautious value
of it. The true log ratio is drawn from the pilot's sampling
distribution (normal, centred at the pilot's estimate, with the
pilot's influence-function SE — the ratios the pilot cannot
rule out); at each drawn ratio, studies are simulated from the
pilot's fitted components and read with the shipped gate
itself, and assurance is the decisive share averaged over the
draws. Each design also reports a wrong-verdict probability
under the same averaging — the chance that the gate's verdict
is wrong for the drawn truth (refine when the truth is inside
the bounds, accept when it is outside) — printed next to the
assurance in the JSON and the rendering. A point-based normal
approximation centred at the pilot's point ratio is reported
as a comparison column only; it never chooses the
recommendation. The cheapest design whose assurance reaches
your target (default 0.80, under a simple per-unit / per-draw
cost model you can set) is marked as the recommendation; each
assurance carries its Monte Carlo SE, and the draws are shared
across designs so designs are compared on the same drawn
ratios. When no design in the grid reaches the target, the
planner does not go silent: it returns the best design in the
grid (with its Monte Carlo SE) and a rough extrapolated
(n × R) that would reach the target, marked as an
extrapolation in the JSON and the rendering — the status
stays "no recommendation", and neither the best design nor
the extrapolation is one. A recommended or best design that
sits on the grid edge (the largest n or R in the grid) is
flagged as such.

Two-stage planning: `plan_study` also returns a stage-1
design — the recommended (or best) design's R, with half its
units per side. Collect stage 1, then call `plan_stage2` on
the stage-1 data: it refits on that data and sizes stage 2
(additional units at the re-plan's design), and the final
verdict uses all the data with the shipped gate. The shipped
default refit is the full refit — components and ratio both
from the stage-1 data (`refit="full"`); `refit="nuisance"`
refits the components only and keeps the original pilot's
ratio as the centre, and `refit="none"` skips refitting
entirely (stage 2 is simply the remainder of the original
design).

The simulation is the slow part: at the default grid (90
designs) and simulation shape (25 drawn ratios × 8 studies =
200 studies per design) a full-mode call takes on the order
of 500 seconds on an unloaded machine and longer under load —
the pasted run above printed about 1500 seconds on a shared
machine — and the output prints the runtime of every call.
`quick=True` drops the default simulation shape to 10 draws
× 5 studies = 50 studies per design for interactive use (the
Monte Carlo SEs widen accordingly and are printed), or set
`n_draws` / `n_sim` / shrink the grids yourself. Designs
trade units against draws: when seed noise is a large share
of the pilot's spread, extra draws buy more than extra units.

The honest labels, from the planner's validations (in
VALIDATION.md). Three earlier pricing rules failed their
validations in the same way: a decisive probability priced at
ONE pilot-derived ratio overstates the realised decisive rate
exactly when the pilot is a few SEs off. The v0.2.0 point
projection was optimistic in both regimes checked (realised
0.68 and 0.57 against projections of 0.80 and 0.81). The
v0.2.1 conservative centre passed its bar in the one regime
where it recommended — a pass that showed the recommendation
was safe, not that the projection was calibrated (the centre
sat below the band, the design was sized for a refine, the
truth delivered accepts, and the realised rate overshot the
0.80 target by 0.18). The v0.2.2 round (three regimes × two
conservative levels) failed the decisive bar in every regime
where a design was recommended, at both levels — realised
0.06 where the pilot had read −2.8 SEs past the far side of
the band, 0.64 and 0.43 where it read −1.2 SEs the other way.
Assurance is the replacement, and the v0.3.0 validation read
the whole pipeline over fresh pilot draws (M = 200 per
regime × pipeline, six regimes, bars frozen and pushed
before the run): the decisive bar — realised decisive rate at
least the mean reported assurance minus 5 points, per judged
cell — PASSED in balanced (0.843 realised against 0.842
reported), high_seed_share (0.871 against 0.843) and mixed_r
(0.961 against 0.838), and FAILED in opposite_side (0.568
against 0.834; a mixed-R pilot of 120 units) and pilot_error
(0.702 against 0.838; a pilot of 100 units). Read the
assurance figure as calibrated for balanced pilots (0.843
realised against 0.842 reported) and close for
high-seed-share pilots (0.871 against 0.843). In mixed-R
pilots it passed the bar but ran about 12 points too
cautious (0.961 realised against 0.838 reported): the bar
only requires the realised rate to land no more than 5
points below the reported figure, so a 12-point overshoot
passes it without being calibrated — there the planner
understates the decisive rate and oversizes the design.
Read the figure as optimistic for small, noisy pilots
and pilots whose read sits across the band from the truth —
in those regimes a recommendation can be too small (v0.2.1's
overshot the other way, so too big is also possible; neither
"floor" nor "promise" alone is the right label). The
wrong-verdict bar (at most 0.08) passed in every cell —
realised rates at most 0.005 in the judged cells — and the
two-stage full-refit pipeline decided at least as often as
the one-stage pipeline in every judged regime — more often
in four of them, tied in mixed-R (0.961 under both
pipelines) — without inflating wrong verdicts, which is
why the full refit is the shipped default. near_edge
recommended in only 48 of 200 pilots and is reported
unjudged: at a truth near the band edge the planner usually
declines, and that reluctance is the correct behaviour.

Planner status, plainly: the full planner shipped, but it
FAILED 2 of the 5 judged setups in the v0.3.0 validation
(opposite_side under both pipelines, pilot_error
one-stage), and near_edge was not judged at all — it
recommended in only 48 of 200 pilots, below the 50-pilot
floor, and where it did recommend, the studies reached a
verdict only 8% of the time against a reported assurance of
83%. The planner's recommendation is therefore
**experimental**; the projected interval widths are the
more reliable output. Projected widths: one-stage widths
were within 5% of the realised mean width in all six
v0.3.0 regimes; across all rounds, widths from uniform-R
pilots are usually within about 5–9%, but they can miss in
both directions — a uniform-R width in v0.2.2 was 13.3% too
narrow, mixed-R pilots have overstated widths by about
18–19%, and two two-stage cells in v0.3.0 missed the 12%
width bar (15.7% and 23.3%, realised narrower than
projected at the combined design).
The planner emits no verdict of its own, and it refuses
where F1 would (an undeclared or non-`seed_only` scope, a
pilot with no sim replicates, a pilot below 100 units per
side, a pilot whose corrected spread truncates at 0).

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
| A8 | replicate-contract violation: scope missing or not on the whitelist; or any non-`seed_only` scope (the seed+<dimension> path is not validated in this version, with or without a config column) | refused, with what to declare instead |
| A9 | heavy-tailed unit means (a side's excess kurtosis > 2) | gate abstains; the interval is not coverage-validated under heavy tails |
| A10 | the smaller side has fewer than 100 units | gate abstains; ratio and interval reported for diagnosis |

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
| F1 (replicates) | balanced or unbalanced replicate designs, moderate seed share, near-Gaussian unit effects plus one clipped (bounded) design; the gate decides at ≳ 100 units per side, the interior (bootstrap-t) interval at ≳ 100 | refuses: Likert/ceiling scales (A7), R = 2 at high seed share, unresolved τ̂² boundary (A1). Abstains: crossed seeds (A4), heavy tails (A9), < 100 units (A10). Mixed-R designs (some units with a single draw) are coverage-validated at noise SD 1.0 (90.5% among produced, with 17.8% A1 refusals); at noise SD 1.5 they refuse (A1) on 99.4% of datasets — too few produced to measure. Reference-summary interval labelled not coverage-validated. Not validated under heavy-tailed unit effects; cluster-correlated units out of scope |
| One-draw gate | a descriptive ratio with bias directions, on any paired or unpaired table | never gates: with neither side corrected the verdict is `descriptive_only` by construction |
| F3 curve (paired) | point estimates of the rectified variance per calibration size, with the draw-to-draw precision at each size; each curve point is the average over subsamples of this dataset — the curve averages subsamples of one fixed sample and converges to the full-sample estimate, it is not what one calibration sample of size n delivers on a fresh population | intervals withheld — no construction has passed coverage validation yet; the Wald candidate interval is candidate_pending_validation only (see VALIDATION.md) |

Skewed outcomes usually abstain: in the lognormal regime of the confirmatory suite the heavy-tail screen (A9) fired on 744 of 1000 runs. Reference-summary mode cannot return `refine` for a too-narrow sim: the uncorrected real side withholds that verdict by the directional gating table — for example the Keough DeepSeek slice at a corrected ratio of 0.31 abstains, it does not refine.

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
