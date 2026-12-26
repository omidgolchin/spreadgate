# Worked example on real data



One real verdict, end to end. The data are LLM-simulated
PHQ-8 totals for 120 designed profiles (30 iterations each)
from "A Validity Ladder for LLM-Simulated Populations"
(Zenodo DOI 10.5281/zenodo.23147356, licence CC BY-NC-SA 4.0),
against the published NHANES reference SD. The archive is
fetched at runtime and never redistributed with spreadgate.

```bash
python examples/real_data_example.py
```

## What comes out

For the deepseek/deepseek-chat-v3 clinical slice:

- corrected spread ratio **0.353**, 90% CI [0.312, 0.391]
- verdict: **abstain**
- correction status: real = uncorrected, sim = corrected

## How to read it

The simulated profiles differ from each other far less than
real NHANES respondents do: about a third of the real spread.
That looks like a clear "too uniform" refine. The gate still
abstains, on purpose: the real side enters as a published
summary SD with no replicate correction, and an uncorrected
real side biases the ratio down, so the directional gate
withholds the below-band refine verdict. The honest statement
is "spread is far below the band on these numbers, and this
data shape cannot certify the refine verdict" — collect
respondent-level real data, or a corrected real spread, to
decide.

## Limits of this example

- The 120 profiles are a designed grid, not a population
  sample; the NHANES spread is across sampled respondents.
  This certifies mechanics on real draws, not population
  inference for this corpus.
- Reference-summary interval coverage was validated in one
  regime shape (reference n = 400, sim 200 x 5); this slice
  (n = 36,274 reference, 120 x 30 sim) is outside that shape.
- Shape complements are not available here: there are no
  real unit rows, only a summary SD.
- Means, subgroup gaps and item patterns are not assessed.
