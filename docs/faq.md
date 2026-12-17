# FAQ

## Why not just ask an AI to compute it?

You can ask a language model to compute a standard deviation —
and it will hand you a number, confidently, whether or not the
number means anything. spreadgate exists for the parts a chat
answer does not give you:

- **Validated, not plausible.** Every interval the package ships
  was run through a Monte Carlo recovery suite against
  pre-registered bars (coverage in [88%, 92%] at nominal 90%,
  wrong-decisive rates capped), and the regimes that missed
  their bar are cut, in the open, in
  [Validation](validation.md). An AI's arithmetic carries no
  such record.
- **Pre-set rules.** The band, the correction, the gating table
  and the refusal rules are fixed in code before your data
  arrives. An assistant improvising an analysis chooses its
  procedure after seeing your numbers — including, often, the
  procedure that gives the answer you seemed to want.
- **It refuses.** When the data cannot support an estimate —
  too few units, a Likert scale, crossed seeds, a corrected
  spread at its noise floor — spreadgate returns a coded
  refusal or a computed abstention instead of a number. Getting
  an assistant to say "this cannot be decided from this data"
  is possible; getting it to do so reliably, at the same
  thresholds every time, is what the code is for.
- **Citable.** A spreadgate verdict names its version, its
  band, its scope declaration and its validation record. "The
  chatbot said the spreads match" is not a methods section.

Use the AI to set up the table and explain the output — the
[For AI agents](for-ai-agents.md) page is written for exactly
that. Use the library for the verdict.

## Isn't this just an F-test / Levene test for equal variances?

Those test a point null (exactly equal variances) on the raw
draws. Three differences matter. First, they read the
*uncorrected* spread: with stochastic units, the raw variance
mixes seed noise with between-unit spread, so they test the
wrong quantity. Second, failing to reject "equal" is not
evidence of equivalence — the gate here is an equivalence test
against a band you set, which can affirmatively return
`accept`. Third, they have no notion of abstaining or refusing
when the design cannot support the question.

## Why [0.80, 1.25]?

The bioequivalence convention, and log-symmetric (the bounds
are reciprocals). It is a default, not a law — see [Choosing a
band](how-to/choosing-a-band.md), and set it before you look at
the interval.

## My simulator gives one draw per unit. What do I get?

A descriptive spread ratio with bias directions, plus the
recalibration curve if the same units exist on both sides. No
gate verdict — with nothing to correct with, there is no honest
way to produce one. If you can re-run the simulator, even 4–5
seeds per unit changes what is knowable.

## My units are students inside schools / transactions inside stores.

Declare the cluster as the unit. Cluster-correlated units are
outside the validated scope, and the input schema cannot detect
them — this is a modelling decision the package deliberately
leaves to you, and the README says so up front.

## Does spreadgate check means too?

No — deliberately. Means/levels, correlations, subgroup gaps
and factor structure are other tools' jobs. Spread equivalence
is not evidence on any of them.

## Can I trust the planner's recommended design?

It is marked experimental, and you should read it that way. In
its own whole-pipeline validation the recommendation passed
its decisive bar in 3 of 5 judged regimes and failed in 2
(opposite_side, pilot_error one-stage); its projected interval
widths were within 5% in all six one-stage regimes. Size on
the widths; treat assurance as a planning estimate with named
failure regimes. The full record is in
[Validation](validation.md).

## Why does the recalibration curve have no error bars?

Because no interval construction for it has passed coverage
validation against the [88%, 92%] band at nominal 90%. The
current candidate, a prediction-powered Wald interval with
cross-fitted tuning, measured 85.7% at a calibration size of
50, 88.6% at 100 and 88.9% at 300 — the n = 50 regime is
below the band. Earlier constructions measured 43.5% and
86.0%/86.2%, and an outer bootstrap measured 87.8%/89.8% for a
quantity no user computes (the average over subsamples of one
fixed sample).
The curve ships as point estimates with repeat precision, and
the candidate interval is labelled
`candidate_pending_validation` wherever it appears. Shipping a
bar that under-covers would be worse than shipping none.

## How do I cite spreadgate?

See `CITATION.cff` in the repository (GitHub renders a "Cite
this repository" button from it).
