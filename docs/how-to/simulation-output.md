# Agent-based / stochastic simulation output

You have a stochastic simulator — an agent-based model, a queue,
a Monte Carlo business process — and reference data from the
real system. The simulator's mean output matches. The question:
does it reproduce how much real *units* (days, stores, patients,
orders) differ?

## Shape of the data

| column | in this problem |
|---|---|
| `unit_id` | the unit you compare across — a day, a store, a site |
| `source` | `real` for the reference data, `sim` for the simulator |
| `replicate` | the simulator's seed / run id within a unit |
| `value` | the unit's outcome (throughput, waiting time, cost) |

The natural design: for each unit, run the simulator R times
with different seeds. The real side usually has one observation
per unit — that is fine. A side without replicates is reported
uncorrected, and the directional gating table decides what
verdict that supports: with only the sim side corrected, a
bias-robust *refine* can still fire (an uncorrected real side
biases the ratio down, so a ratio decisively *above* the band
is real), but `accept` abstains. For a full gate, the real side
needs replication too — repeated days per store, say.

```python
import spreadgate as sg

report = sg.report(df, mode="replicates",
                   replicate_scope="seed_only")
```

## Watch for crossed seeds

If you used the *same* seed list for every unit (seed 1..R for
each store), the replicate labels align across units and the
crossed-seed screen runs. If the shared seed component is
material — some seeds are just "good days" everywhere — the
gate abstains (A4) and reports the ratio with a diagnostic
interval. That abstention is protecting you: seed effects shared
across units are not between-unit spread. To get a verdict,
draw independent seeds per unit.

## Choosing the unit

The unit is the level at which you claim the spread matches.
Declaring individual transactions as units when transactions
cluster inside stores understates the noise and overstates the
spread evidence: if units are correlated inside a cluster,
declare the cluster as the unit (spreadgate cannot detect
clustering from the table, and its interval is not validated
for cluster-correlated units).

## How many seeds?

The seed share in the report (per side: the share of the
unit-mean variance that is seed noise) tells you whether more
seeds would help. A high seed share with few draws is exactly
the regime where the naive SD ratio misleads most — and where
R = 2 at a seed share above 0.5 is a cut regime (A1-family
refusal): the correction is not decidable at that design.
Raise R until the seed share is modest, then read the gate.
