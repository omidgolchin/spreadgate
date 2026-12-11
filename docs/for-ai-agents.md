# For AI agents

How to call spreadgate correctly from an assistant, an agent
loop, or a notebook you are generating. The short version:
**the verdict is the package's, not yours** — run the code,
report what it returns, and never upgrade its answer.

## Calling the library

```python
import spreadgate as sg

# replicate data (seeds / reruns per unit)
report = sg.report(df, mode="replicates",
                   replicate_scope="seed_only")
# one draw per unit
report = sg.report(df, mode="one_draw")
verdict = report["verdict_block"]["verdict"]
```

Rules that are easy to get wrong:

1. **Always pass `replicate_scope` explicitly** on
   replicate-using paths. There is no default; omitting it
   raises `Refusal("A8", ...)`. In this version the only scope
   that runs is `"seed_only"` — repeated draws under a single
   configuration. Do not invent other scopes, and do not retry
   a `seed+<dimension>` refusal with a different spelling: run
   each configuration separately instead.
2. **A refusal is a result.** Catch `sg.Refusal` and report its
   `code` and `reason`. Do not catch it and fall back to
   computing a raw SD ratio "approximately" — the refusal means
   the validated answer is that no estimate ships.
3. **Never upgrade a verdict.** `descriptive_only` is not
   `accept`. `abstain` is not "probably fine". A corrected ratio
   whose interval straddles the band is undecided, full stop.
   Quote the verdict block whole — verdict, ratio, interval,
   bounds, correction status, scope — it is designed to be
   inseparable.
4. **Do not set `real_corrected=True` / `sim_corrected=True`**
   unless the user states the side was seed-corrected outside
   the package. The flags are caller assertions; the package
   labels them as such and withholds `accept` on them.
5. **The planner is experimental.** `plan_study` output carries
   `recommendation_label: "experimental"`; its recommendation
   failed 2 of 5 judged setups in validation. Present the
   projected widths as the reliable output and the
   recommendation as a planning estimate. A full-mode call
   takes minutes — use `quick=True` or smaller grids for
   interactive work, and say which you used.
6. **JSON is the same document as the rendering.**
   `sg.to_json(report)` and `sg.render_markdown(report)` carry
   identical (rounded) numbers; use JSON for downstream logic,
   markdown for humans.

## Calling the CLI

```
spreadgate check data.csv --scope seed_only --json
spreadgate gate data.csv --band 0.8 1.25 --scope seed_only --json
spreadgate plan --pilot pilot.csv --scope seed_only --quick --json
```

Exit codes: 0 = a report/plan was produced (abstain and
descriptive_only included); 2 = usage/input error (the message
names the column at fault); 3 = refusal (the JSON body carries
`status: "refused"`, `code`, `reason`). Branch on the exit code
before parsing output. Input columns: `unit`/`unit_id`,
`draw`/`replicate`, `value`, `source` — see the [CLI
reference](cli.md).

## What not to claim

- Do not describe any spreadgate result as evidence about
  means, correlations, subgroup gaps, or factor structure — it
  checks spread only.
- Do not call the F3 curve's candidate interval a confidence
  interval; it is labelled `candidate_pending_validation`.
- The reference-summary interval is coverage-validated in the
  tested regime shape only (89.3% at M = 4000; reference
  n = 400, sim 200 x 5). Do not extend that claim to small
  reference samples.
- Do not present spreadgate as the first or only tool of its
  kind. It packages standard methods (variance components,
  TOST, prediction-powered inference) for one question, with a
  validation record — that record, not novelty, is the claim.
