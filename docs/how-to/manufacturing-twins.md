# Manufacturing / process twins

A plant twin can predict the average dimension, cycle time or
yield correctly and still be dangerous on variation: too little
simulated spread inflates predicted capability and understates
out-of-spec fraction; too much causes needless inspection and
rejection of good settings. spreadgate judges the spread
question for a declared population — parts, batches, wafers,
shifts, days or scenarios — and shows the complete picture
beside it. It does not validate a twin by itself, and it is not
a twin platform, SPC suite or UQ toolbox: Dakota/OpenTURNS
explore and calibrate, exported samples enter spreadgate.

## Declare the contract first

```python
import spreadgate as sg

contract = sg.validate_manufacturing_contract(
    df, unit_kind="part",
    replicate_meaning="measurement_repeat",
    group_columns=["machine", "shift"],
    sentinels=[-999], quality_column="quality",
    bad_quality_values=["bad"],
    unit="mm", canonical_unit="m",
    alignment="batch population, no timestamp alignment",
    compression="raw historian export")
```

Monte Carlo seed, measurement repeat and process cycle are
different noises: the first two are nuisance for true
between-unit spread, process-cycle variation is usually the
signal. Diagnostics count missing, sentinel and bad-quality
values and compare real-vs-sim case mix per group column;
nothing is dropped, converted or imputed silently. Use
`apply_sentinels` explicitly — its counts are recorded.

## Complete picture beside the verdict

```python
panel = sg.complete_picture_panel(
    real_values, sim_values,
    spec_limits=(7.0, 13.0),          # LSL, USL
    mean_band=(-0.2, 0.2),            # declared in advance
    within_sd_real=0.9, within_sd_sim=0.7)
print(sg.render_panel_markdown(panel))
```

Mean difference with interval, optional statsmodels TOST mean
equivalence (`pip install 'spreadgate[stats]'`, graceful
absence otherwise), quantiles, out-of-spec fraction per side,
and capability: Pp/Ppk from overall sigma, Cp/Cpk only when a
within-subgroup sigma is declared — never faked from overall
sigma. Capability assumes a stable process, roughly normal
values and adequate n. The panel is complements, never a
combined super-verdict; the spread verdict stays first.

## Deterministic pipeline output

```python
doc = sg.attach_provenance(report, df, seed=42,
                           config={"unit_kind": "part"})
assert sg.validate_document(doc) == []
text = sg.deterministic_json(doc)   # strict sorted JSON
schema = sg.verdict_schema()        # versioned JSON Schema
```

Provenance carries schema/package/dependency versions, seed,
input SHA-256 and the declared config. Plot data (QQ, ECDF,
capability histogram, subgroup forest rows) travels as arrays
in JSON via `plot_data`; `spreadgate.manufacturing_plots`
renders them with optional matplotlib
(`pip install 'spreadgate[plot]'`).

CLI pipeline gating is opt-in; the default exit contract
(0 answer including abstain, 2 usage, 3 refusal) is unchanged:

```bash
spreadgate check twin_export.csv --scope seed_only --json \
    --fail-on refine --fail-on abstain   # exit 4 on those verdicts
```

GitHub Actions snippet:

```yaml
- uses: actions/setup-python@v5
  with: {python-version: "3.12"}
- run: pip install spreadgate
- run: >
    spreadgate check twin_export.csv --scope seed_only --json
    --fail-on refine --fail-on abstain > verdict.json
- uses: actions/upload-artifact@v4
  if: always()
  with: {name: spreadgate-verdict, path: verdict.json}
```

Scope honestly: stochastic population validation. Deterministic
single-asset physics twins, closed-loop control, clustered /
temporal / multivariate verdicts are outside what the gate
claims; it abstains loudly rather than guessing.

## Where the variation lives, and the tails

```python
alloc = sg.variance_allocation(
    df, factors=["machine", "batch", "shift"])
print(sg.render_variance_allocation_markdown(alloc))

tails = sg.tail_panel(real_values, sim_values,
                      thresholds=[8.0, 12.0],
                      spec_limits=(7.0, 13.0))
print(sg.render_tail_panel_markdown(tails))
```

Variance allocation is descriptive, per side: one-way
method-of-moments components and shares per factor (marginal
shares do not add up across crossed factors), optional
statsmodels MixedLM crossed components with non-convergence
and boundary components surfaced, and factors with fewer
than five levels (three shifts, say) abstain instead of
reporting a weak component. The tail panel is empirical
only: quantiles, threshold fractions and observed
out-of-spec yield with Wilson intervals, thin tails flagged,
no fitted-tail capability or PPM extrapolation, never a
second gate. For item batteries across subgroups,
`battery_report(df, by="segment",
replicate_scope="seed_only")` shows every item x subgroup
cell with verdict counts and no family verdict.
