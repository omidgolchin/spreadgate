# Joint-rate subgroup/battery simulation — frozen design

Frozen 2026-12-30 before any run. Purpose: measure joint
(familywise) behaviour of `subgroup_report` and `battery_report`
before any joint/family claim. Current docs make no family claim;
this study either supports a bounded measured claim or confirms
that no family verdict should be offered. It does not add a
family verdict either way.

## Data-generating process

Shipped defaults throughout: bounds [0.80, 1.25], 90% CI,
n_boot=1000, replicates mode, replicate_scope="seed_only".
Real side: unit effect N(0, 1), R=5 replicates, seed noise
SD 0.5. Sim side: unit effect N(mean_g, ratio_g), same seed
noise. True spread ratio per cell is ratio_g. Subgroups are
independent units. Battery items are independent across items
except the correlated regime (shared unit effect, rho=0.5
between items on each side). Bootstrap seed and data seed vary
per replication and are recorded in the log.

## Regimes

Subgroup regimes, 600 replications each:

| id | k | n per subgroup/side | true ratios | note |
|---|---|---|---|---|
| sg_k2_n150_r100 | 2 | 150 | 1.00 | inside |
| sg_k4_n150_r100 | 4 | 150 | 1.00 | inside |
| sg_k8_n150_r100 | 8 | 150 | 1.00 | inside |
| sg_k4_n300_r100 | 4 | 300 | 1.00 | inside |
| sg_k4_n60_r100 | 4 | 60 | 1.00 | abstention size |
| sg_k4_unbal_r100 | 4 | 300,300,60,60 | 1.00 | unbalanced |
| sg_k4_n150_r080 | 4 | 150 | 0.80 | lower band edge |
| sg_k4_n300_r080 | 4 | 300 | 0.80 | lower band edge |
| sg_k8_n300_r080 | 8 | 300 | 0.80 | edge, larger family |
| sg_k4_n150_r065 | 4 | 150 | 0.65 | outside (too narrow) |
| sg_k4_n150_onebad | 4 | 150 | 1,1,1,0.65 | one bad subgroup |
| sg_k2_n300_masking | 2 | 300 | 0.60, sim means -0.8/+0.8 | pooled masking |

Upper edge/outside (1.25, 1/0.65) are not run separately: the
gate is symmetric on the log scale and the DGP is scale-equivariant,
so rates mirror. This symmetry claim is about the design, and
docs must say lower edge was the one simulated.

Battery regimes, 400 replications each, 4 items x 4 subgroups,
n=150 per cell/side:

| id | true ratios | note |
|---|---|---|
| bat_4x4_r100 | all 1.00 | inside, independent items |
| bat_4x4_r080 | all 0.80 | band edge, 16 cells |
| bat_4x4_onebad | one cell 0.65, rest 1.00 | detection/masking |
| bat_4x4_r100_corr | all 1.00 | items correlated rho=0.5 |

Monte Carlo standard error: at 600 reps, at most 2.0 percentage
points (rate 0.5), 0.9pp at rate 0.05; at 400 reps, at most
2.5pp, 1.1pp at rate 0.05. Rates are reported with Wilson 95%
intervals. Wall-clock priced before launch from a timed unit
(~0.95 s per k=4 subgroup report, ~0.78 s/rep effective on
3 workers): roughly 2 hours total, $0, sharded by regime with
incremental JSONL logs, resumable by skipping completed
(regime, rep) pairs.

## Estimands (per regime)

Per cell: accept / refine / abstain (or refused) rates; wrong-
verdict rate, where wrong = refine when the true ratio is inside
the band, accept when it is outside. At the band edge neither
decisive verdict is labelled wrong; accept and refine rates are
reported separately (accept at the edge is the TOST size event).

Joint, per replication: any-cell-wrong rate; any-refine rate;
all-accept rate; any-accept rate (edge regimes); number of
wrong cells (mean, max). Subgroup regimes also: pooled verdict
distribution; pooled-accept-and-any-subgroup-refine rate
(masking); in onebad, all-accept rate and bad-cell refine rate.
Battery onebad likewise for the bad cell.

## Bars for claims

1. Bounded family claim supported only if, in every inside and
   outside subgroup regime with k<=8 and every inside battery
   regime, the upper Wilson 95% bound on any-cell-wrong is
   <= 0.10. The supported wording is then exactly that measured
   bound, scoped to these regimes — never "familywise error is
   controlled" in general.
2. Edge behaviour is reported as measured any-accept rates by
   family size. If any-accept at the edge exceeds 0.10 for
   k=8 subgroups or the 16-cell battery, docs must state that
   an all-accept battery is compatible with every cell sitting
   on the band edge at that measured rate, and no family
   verdict is offered. (This is expected: per-cell TOST size
   near 5% compounds across cells.)
3. If bar 1 fails, docs state the measured any-wrong rates and
   keep the current no-family-verdict wording unchanged.
4. No claim is made for subgroup sizes, ratios, distributions
   (normal unit effects only), or item counts outside the
   simulated regimes. Heavy-tailed unit effects are out of
   scope and must be named as such wherever numbers are quoted.

## Outputs

Runner: tests/recovery/run_joint_subgroup.py. Logs:
tests/recovery/joint_subgroup_logs/<regime>.jsonl (one row per
replication: verdicts per cell, pooled verdict, seeds).
Summary recomputed from logs by an independent checker before
any docs change; summary JSON and a RESULTS.md/VALIDATION.md
section record the outcome against the bars above.
