# Getting started

## Install

spreadgate is not on PyPI yet, so `pip install spreadgate` will
not find it. Install from GitHub:

```
pip install "git+https://github.com/omidgolchin/spreadgate"
```

or, from a checkout, `pip install .` Requires Python 3.10+;
dependencies are numpy, pandas and scipy. The command-line tool
(`spreadgate check | gate | plan`) is installed with the package;
see the [CLI reference](cli.md).

## Your first check

Your data is one long table — one row per unit × draw:

| column | meaning |
|---|---|
| `unit_id` | the unit (person, firm, scenario, run configuration) |
| `source` | `real` or `sim` |
| `value` | numeric outcome |
| `replicate` | seed/run id within a unit (for replicate data) |
| `item` | optional item/question/task id |
| `config` | optional configuration column |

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

This runs in about a second and prints a `refine` verdict (the
full rendering is longer; the verdict block is the part to read
first):

```
verdict: refine
spread ratio (sim/real): 0.720712
90% CI: [0.655748, 0.788401]
equivalence bounds: [0.8, 1.25]
correction status: real=corrected, sim=corrected
replicate scope: seed_only
```

Two things are doing work here:

- **`replicate_scope="seed_only"` is required.** Any
  replicate-using path demands an explicit declaration of what a
  replicate *is* — repeated draws under a single configuration.
  There is no default; omitting it raises a refusal (A8) that
  says what to declare. In this version `seed_only` is the only
  scope that runs.
- **The correction moved the answer.** The uncorrected ratio is
  0.758; after removing seed noise from both sides it is 0.721.
  The naive check understates how compressed the simulated
  spread is, because the sim side's raw spread still contains
  its run-to-run noise.

## Reading the output

Every report is one document, available as a dict, as JSON
(`sg.to_json(report)`) and as markdown (`sg.render_markdown`).
The **verdict block is inseparable**: wherever the verdict word
appears, the ratio, interval, bounds, correction status and
basis, declared scope, gate level and the conditionality line
appear with it. The five outcomes:

| verdict | meaning |
|---|---|
| `accept` | the interval sits inside the bounds and both sides carry a package-computed correction: the spreads are equivalent at the stated bounds |
| `refine` | the interval sits entirely outside a bound, in a direction the known bias cannot explain away: the simulated spread is too narrow (or too wide) |
| `abstain` | the data cannot decide — always computed, with the interval, the bias directions, and projected widths at larger unit counts attached |
| `descriptive_only` | neither side is corrected, so opposing biases make the net direction unidentified: ratio and interval are reported, the gate does not fire |
| `refused` | no estimate is produced; the report carries a refusal code and the components instead |

A refusal is raised as a `spreadgate.Refusal` exception on some
paths and returned inside the document on others; either way it
carries a code (A1, A5, A6, A7, A8) and a reason that says what
to do instead. [Concepts](concepts.md) explains every code.

## One draw per unit?

Use `sg.report(df, mode="one_draw")`. You get a descriptive
ratio with bias directions and — when the same units appear on
both sides — the F3 recalibration curve, which shows how the
corrected real spread estimate moves with the size of a paired
calibration sample. One-draw data never produces a gate verdict:
with nothing to correct with, an `accept` would be unfounded.
If a side's spread was corrected *outside* the package, say so
with `real_corrected=True` / `sim_corrected=True` — the flags
are labelled caller-asserted in the output, guards apply, and
`accept` is still withheld.

## The real side is only a published SD

Pass `reference_sd=` and `reference_n=` to
`sg.build_f1_report` with the simulated table. The interval in
this mode measured 89.3% coverage at nominal 90% in the
recovery suite (M = 4000, fresh seeds; reference n = 400, sim
200 units x R = 5) — validated in that regime shape. Small
reference samples are outside the measurement.

## Next steps

- [Concepts in plain words](concepts.md)
- [How-to: checking an LLM digital-twin survey](how-to/llm-digital-twin-survey.md)
- [How-to: planning a study](how-to/planning-a-study.md)
- [API reference](api.md)
