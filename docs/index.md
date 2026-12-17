# spreadgate

**spreadgate checks whether a simulated population reproduces how
much real units differ — the spread — with run-to-run (seed) noise
taken out, and it says so when the data cannot decide.**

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
of standard deviations is biased before you start.

Given a long table of real and simulated outputs, spreadgate
answers three questions:

1. **Is the spread real?** With replicate draws per unit, it
   separates seed noise from between-unit spread and reports the
   corrected spread ratio (sim/real) with a 90% interval.
2. **Does it match, yes or no?** An equivalence gate reads the
   interval against a band set in advance — [0.80, 1.25] by
   default — and returns **accept**, **refine**, or a computed
   **abstain**. When the data cannot support any estimate, it
   **refuses**, with a code that says why.
3. **How much data would a decisive answer take?** A study
   planner projects units × draws designs from a pilot
   (experimental — see [Validation](validation.md)).

```python
import spreadgate as sg
from spreadgate.datasets import load_example

df = load_example("replicates")
report = sg.report(df, mode="replicates", replicate_scope="seed_only")
print(sg.render_markdown(report))
```

![Three tables, three verdicts. Bundled pilot: corrected spread ratio 1.02, 90% CI [0.90, 1.15]: accept. Bundled replicates: 0.77 [0.65, 0.89], straddles the lower bound: abstain. README quickstart: 0.72 [0.66, 0.79], below the band: refine.](assets/gate_interval.svg)

*Three tables, three verdicts against the band [0.80, 1.25]. The
example above is the middle row: corrected ratio 0.77, 90% CI
[0.65, 0.89] — the interval straddles the lower bound, so the
data cannot decide at that sample size, and the package says so
instead of forcing a verdict.*

## Status at a glance

| function | status |
|---|---|
| F1 seed-corrected spread + gate | **validated** in the regimes named in [Validation](validation.md) |
| One-draw report | **validated as descriptive only** — never gates |
| F3 recalibration curve | **partial** — point estimates ship; intervals withheld |
| Reference-summary mode | **validated in the tested regime** — 89.3% coverage at M = 4000 (reference n = 400, sim 200 x 5) |
| Study planner | **experimental** — failed 2 of 5 judged setups; widths are the more reliable output |

## Where to next

- [Getting started](getting-started.md) — install, first check,
  reading the output.
- [Concepts in plain words](concepts.md) — seed noise vs real
  spread, the band, the verdicts, and every refusal code.
- [How-to guides](how-to/llm-digital-twin-survey.md) — worked
  shapes of real problems.
- [Validation](validation.md) — what was tested, the bars, and
  the known failures, unsoftened.
