# Mixed numbers of draws per unit

Real collections are unbalanced: some units have five replicate
draws, some have two, some have one. spreadgate's correction is
per-unit — each unit's noise term is its own within-unit
variance divided by its own draw count — so mixed-R designs are
a supported input, with measured limits.

## What happens to single-draw units

A unit with R = 1 has no within-unit variance of its own. Its
noise term is imputed from the pooled per-draw variance of the
replicated units, and the report prints the imputed-cell count
and share in the verdict block and the components — imputation
is disclosed, never silent.

## What the validation says

From the v0.1.2 mixed-R regimes (200 units per side, half the
units at R = 1, half at R = 5, true ratio 0.85, M = 1000):

- **Noise SD 1.0:** coverage-validated — 90.5% coverage among
  produced intervals, wrong-decisive 0.6%. But 17.8% of datasets
  refused (A1): at this noise level the corrected spread often
  sits too close to its noise floor to resolve.
- **Noise SD 1.5:** cut. 99.4% of datasets refused (A1) — too
  few produced to measure. A mixed-R design at that noise level
  gets a refusal, not an answer.

The honest summary: mixed-R works when the per-draw noise is
moderate relative to the between-unit spread, and refuses —
loudly, with the components — when it is not. A refusal on a
mixed-R table is information about your design: raise R on the
single-draw units, or lower the noise, before collecting more
units.

## Practical notes

- The R = 1 share matters more than the average R. Half your
  units at R = 1 is the validated edge, not a comfort zone.
- Units with R = 1 on the *real* side are common (one human
  response) — remember a side with no replicates at all is
  uncorrected, which changes which verdicts can fire (see the
  directional gating table in [Concepts](../concepts.md)).
- If most units have R = 1 and a few have many draws, consider
  whether the replicated minority is representative: the pooled
  imputation assumes the per-draw noise is comparable across
  units.
