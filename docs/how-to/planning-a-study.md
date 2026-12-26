# Planning a study

!!! warning "Experimental"
    The planner shipped in full, but its recommendation failed
    2 of the 5 judged setups in its own validation, and one
    regime was unjudged (see [Validation](../validation.md)).
    Treat the **recommendation as experimental** and the
    projected interval widths as the more reliable output.

You have a pilot — a small table with replicates on both sides —
and the design question: how many units, and how many draws per
unit, does a decisive gate verdict need?

```python
import spreadgate as sg

plan = sg.plan_study(pilot, replicate_scope="seed_only")
print(sg.render_planner_markdown(plan))
```

For each candidate design (units per side × draws per unit) the
planner reports:

- the **projected 90% interval width** for the log ratio —
  analytic, from influence-function variances. This is the
  reliable column: one-stage widths were within 5% of the
  realised mean width in all six v0.3.0 validation regimes.
- **assurance** — the probability of a decisive verdict,
  averaged over the ratios the pilot cannot rule out (draws
  from the pilot's sampling distribution of the log ratio;
  studies simulated at each draw and read with the shipped
  gate). Averaging over the pilot's own uncertainty is what
  replaced the earlier single-centre projections, which
  overstated the decisive rate exactly when the pilot was a few
  SEs off.
- a **wrong-verdict probability** under the same averaging —
  the chance the gate's verdict is wrong for the drawn truth.
- a cost under a simple per-unit / per-draw model you can set
  (`cost_per_unit`, `cost_per_draw`).

The cheapest design whose assurance reaches your target
(default averaged 0.70) is marked as the recommendation, with
`recommendation_label: "experimental"` in the document and an
experimental status line in the rendering. When no grid design
reaches the target, there is no recommendation: you get the
best design in the grid and a rough extrapolated size, both
marked as not a recommendation.

## Runtime

A full-mode call at the default grid simulates 200 studies per
design over 90 designs and takes on the order of 500 seconds on
an unloaded machine. `quick=True` drops the simulation shape to
50 studies per design (the Monte Carlo SEs widen and are
printed); shrinking `n_grid` / `r_grid` cuts it further. Every
call prints its own runtime.

## Two-stage planning

`plan_study` also returns a stage-1 design: the recommended
design's R, with half its units per side. Collect stage 1, then:

```python
stage2 = sg.plan_stage2(stage1_df,
                        replicate_scope="seed_only",
                        original_plan=plan)   # refit="full" default
```

The re-plan refits on the stage-1 data and sizes stage 2 (the
additional units to collect); the final verdict uses **all**
data with the shipped gate (`build_f1_report` on the combined
table). The full refit is the shipped default because in
validation it decided at least as often as the one-stage
pipeline — more often in four regimes, tied in mixed-R —
without inflating wrong verdicts. `refit="nuisance"` refits
the components only; `refit="none"` is a fixed split.

## How to use the output honestly

- Size on the **widths** when the decision is "how precise will
  the read be"; treat assurance as a planning estimate with
  named failure regimes (small noisy pilots; pilots whose read
  sits across the band from the truth), not a promise.
- If the planner declines to recommend, that is a result: from
  pilots of 100–200 units, a decisive verdict at the 0.80 target
  is often not priceable, and a bigger pilot is the lever.
- The CLI does the same job: `spreadgate plan --pilot
  pilot.csv --quick` (see the [CLI reference](../cli.md)).
