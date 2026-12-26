# CLI reference

Installing the package installs the `spreadgate` command. The
CLI runs the same builders as the Python API — no separate
logic — and reads CSV or Parquet in long format.

## Input format

| column | meaning |
|---|---|
| `unit` (or `unit_id`) | the unit |
| `draw` (or `replicate`) | the replicate/run id within a unit |
| `value` | numeric outcome |
| `source` | `real` or `sim` — or omit it and pass the real data separately with `--real-file` (the main file is then the simulated side) |
| `item`, `config` | optional, as in the Python API |

Schema problems are reported as usage errors (exit 2) with the
column at fault named — e.g. a missing `value` column, or
non-numeric entries in it. Parquet input needs a parquet engine:
`pip install pyarrow`, or the CLI extra
(`pip install 'spreadgate[cli]'`).

## `spreadgate check`

Seed-corrected spread with its interval, or a refusal. With
replicate data this is the F1 report; `--scope` is required
(the replicate contract — the only scope that runs is
`seed_only`). With one draw per unit it is the one-draw report
(descriptive ratio; the curve is included when the units are
paired).

```
spreadgate check replicates.csv --scope seed_only
spreadgate check panel.csv
spreadgate check sim.csv --real-file real.csv --scope seed_only
spreadgate check replicates.csv --scope seed_only --json
```

## `spreadgate gate`

The verdict against a band set in advance. Prints the verdict
block with the gate's reason; `--json` prints the full report
document.

```
spreadgate gate replicates.csv --band 0.8 1.25 --scope seed_only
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

## `spreadgate plan`

Plan a study from a pilot table. The recommendation is marked
**experimental** in the output (it failed 2 of 5 judged setups
in validation; the projected widths are the more reliable
output — see [Planning a study](how-to/planning-a-study.md)).

```
spreadgate plan --pilot pilot.csv --scope seed_only --quick
```

Options: `--target` (averaged assurance target, default 0.70), `--quick`
(fewer simulations), `--n-grid` / `--r-grid` (candidate designs,
comma-separated), `--draws` / `--studies` (simulation shape),
`--json`.

At the default grid a full-mode call takes on the order of 500
seconds on an unloaded machine; `--quick` and smaller grids cut
that to seconds-to-minutes. Every call prints its own runtime.

## Exit codes

| code | meaning |
|---|---|
| 0 | a report or plan was produced — including `abstain` and `descriptive_only` verdicts, which are answers, not errors |
| 2 | usage or input error: bad arguments, an unreadable file, or a schema problem (the message names the column at fault) |
| 3 | the package refused: the output carries the refusal code (A1/A5/A6/A7/A8) and its reason; with `--json`, a `{"status": "refused", "code": ..., "reason": ...}` document |

For agents and scripts: prefer `--json` and branch on the exit
code first, then on `verdict_block.verdict` (check/gate) or
`recommendation_status` (plan).
