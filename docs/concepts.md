# Concepts in plain words

## Seed noise vs real spread

Run a stochastic simulator twice for the same unit and you get
two different numbers. That wobble is **seed noise** — it belongs
to the run, not to the unit. The **real spread** is how much the
units' *expected* values differ from each other: the person who
is genuinely more risk-tolerant than another, the scenario that
is genuinely more volatile.

If you compute the standard deviation of one draw per unit, the
two are mixed together: the observed variance is the real
between-unit variance **plus** the average seed noise. A
simulated population can therefore look healthily dispersed
while its units barely differ at all — the dispersion is all
wobble.

With replicate draws per unit, the two can be separated. For
each unit, the variance across its draws estimates its seed
noise; the spread correction (F1) subtracts the average noise
contribution from the variance of the unit means:

> corrected variance = variance of unit means − average
> (within-unit variance / draws per unit)

That corrected variance is τ̂², and the corrected spread ratio is
√(τ̂²_sim / τ̂²_real). Units may have different numbers of draws;
the subtraction is per-unit, so unbalanced designs are handled.

## The equivalence band

"Is the spread right?" is not testable as stated — no estimate
is ever exactly 1.00. Instead you set, **in advance**, the range
of ratios you would accept as equivalent: the band. The default
is [0.80, 1.25] — the simulated SD may be 20% low or 25% high.
The bounds are reciprocals (1/0.80 = 1.25), so the band is
symmetric on the log scale: being 20% too narrow and 25% too
wide are the same distance from perfect.

The gate is an equivalence test (TOST): it asks whether the
whole 90% interval for the ratio fits inside the band. Setting
the band is a substantive decision — [Choosing a
band](how-to/choosing-a-band.md) walks through it. A band chosen
after looking at the interval is not a band; it is a rubber
stamp.

## Accept, refine, abstain

- **accept** — the interval sits entirely inside the band, and
  both sides carry a package-computed correction. The spreads
  are equivalent *at the stated bounds*: not identical, not
  "the same distribution", just inside the tolerance you set.
- **refine** — the interval sits entirely outside the band, on
  one side: the simulated spread is too narrow (below) or too
  wide (above), by more than the tolerance. "Refine" is the
  instruction to the modeller: adjust the population until its
  spread lands in the band.
- **abstain** — the interval straddles a bound: the data cannot
  decide. An abstention is *computed*, never bare — it carries
  the interval, the known bias directions, and the projected
  interval widths at 2× and 4× the unit count, so you can see
  what more data would buy.

Two more outcomes complete the set. **descriptive_only**: with
one draw per unit, neither side can be corrected, and the two
uncorrected biases point in opposite directions (an uncorrected
sim side inflates the ratio; an uncorrected real side deflates
it), so the net direction is unidentified and the gate does not
fire — you get the ratio and interval as description.
**refused**: the data cannot support any estimate at all, and
the package says why instead of guessing.

Whether a verdict *may* fire also depends on the correction
status of the two sides (the directional gating table): both
sides corrected → the full gate; exactly one side corrected →
only the bias-robust far-bound refine survives, and accept
always abstains; neither → descriptive only.

## Refusals: what each code means and how to fix it

| code | what it means | how to fix it |
|---|---|---|
| A1 | A corrected side's τ̂² truncates at 0, or sits at/below its own seed-noise floor with precision too low to resolve the boundary: the corrected spread is not measurably above the noise at this design. | More draws per unit (raise R) shrink the noise floor; more units sharpen the estimate. If the seed share is very high, the design may simply not support a corrected spread — report the components, not a ratio. |
| A4 | Crossed seeds: replicate labels align across units (unit 1's "seed 3" is unit 2's "seed 3") and the shared seed component is material. | This is an abstention, not a refusal: the ratio and a diagnostic interval are reported. If you need a gate verdict, draw independent seeds per unit so labels do not align. |
| A5 | Degenerate input: missing columns, missing or non-numeric values, missing `unit_id`/`replicate` rows, an empty side, or no replicates anywhere on the F1 path. Rows are never dropped silently — the refusal reports the counts. | Fix the table: the schema is `unit_id`, `source`, `value` (+ `replicate` for F1). If you have one draw per unit, use the one-draw mode instead. |
| A6 | Pairing failure for the recalibration curve: the real and sim sides do not carry exactly the same units (zero, partial, or duplicated overlap). | Pair the same units on both sides. In the one-draw report the curve is skipped with a note rather than refusing the whole report; the gate does not need pairing. |
| A7 | Bounded/discrete scale cut: ≤ 7 distinct values, or ≥ 50% of draws piled on one boundary value (a Likert scale, a ceiling-piled score). Spread on such a scale is not the quantity the validated machinery measures. | Use a less-piled, more continuous score (for example the underlying sum score, if it genuinely varies), or do not gate this outcome. |
| A8 | Replicate-contract violation: `replicate_scope` missing or off the whitelist, or any non-`seed_only` scope. The declaration is enforced — there is no default — because what a replicate *is* decides what the correction means. | Declare `replicate_scope="seed_only"` within a single configuration, or run each configuration separately. The `seed+<dimension>` path is not validated in this version and refuses with this same code. |
| A9 | Heavy-tailed unit means: a side's excess kurtosis is above 2. The interval is not coverage-validated under heavy tails, so the gate abstains. | An abstention: the ratio and interval are reported for diagnosis. More units do not restore coverage here; consider whether the unit-level mean is the right score, and treat any read as diagnostic. |
| A10 | The smaller side has fewer than 100 units — below the floor at which the gate's coverage was validated. | An abstention: collect at least 100 units per side for a gate verdict; the ratio and interval are reported for diagnosis below the floor. |

## What spreadgate does not check

Means and levels, item-level response patterns, subgroup gaps,
and factor structure are not assessed. Spread equivalence is
not evidence on any of them — a population can pass the spread
gate with the wrong mean, and fail it with the right one.
