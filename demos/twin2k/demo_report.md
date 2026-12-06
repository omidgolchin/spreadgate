# spreadgate report

Attribution: data from the Hugging Face dataset LLM-Digital-Twin/Twin-2K-500 (Twin-2K-500), licence CC BY 4.0 (per DATA_NOTES.md).


## Verdict
verdict: descriptive_only
spread ratio (sim/real): 0.979369
90% CI: [0.950289, 1.011149]
equivalence bounds: [0.8, 1.25]
correction status: real=uncorrected, sim=uncorrected
correction basis: none: one-draw data, no correction claimed
replicate scope: none / one draw
gate level: unit-level score (the unit's mean across its rows/items)
gating mode: neither_corrected_descriptive_only
conditional on the declared unit and replicate definitions

## Spreads (uncorrected, one-draw mode)
sd_real: 0.234009
sd_sim: 0.229181

What this does not check: means/levels, item-level response patterns, subgroup gaps, and factor structure are not assessed; spread equivalence is not evidence on any of them.

## Per-item spread (reported alongside the unit-level gate)
The gate above operates on the unit-level score; per-item spread is reported alongside because the two levels can disagree.
items: 70
per-item spread ratio (sim/real): median 0.915886, IQR [0.853588, 0.94766]

## Recalibration curve (rectified variance)
paired units: 2058
point estimates and repeat precision only — intervals are withheld (no construction has passed coverage validation)
F3 intervals are withheld: no interval construction for the curve has passed coverage validation at nominal 90% in both validation regimes (band [88%, 92%], M = 500). The current candidate — an outer unit bootstrap of the bias-corrected curve point — measured 87.8% at calibration n = 100 and 89.8% at n = 50: one regime in band, one just below. Earlier constructions measured 43.5% (M = 200) and 86.0%/86.2% (M = 500). F3 therefore reports point estimates and repeat precision only; the point estimates are unaffected by the interval findings.
n=10: rectified variance 0.052333 (repeat SD 0.02465, IQR [0.033845, 0.067859]), corrected spread ratio 1.001823
n=25: rectified variance 0.056009 (repeat SD 0.015514, IQR [0.046086, 0.065127]), corrected spread ratio 0.968393
n=50: rectified variance 0.056371 (repeat SD 0.012282, IQR [0.047177, 0.063226]), corrected spread ratio 0.965274
n=100: rectified variance 0.055352 (repeat SD 0.007621, IQR [0.049216, 0.060295]), corrected spread ratio 0.974122
n=200: rectified variance 0.0549 (repeat SD 0.004582, IQR [0.051742, 0.058155]), corrected spread ratio 0.978125
n=400: rectified variance 0.055308 (repeat SD 0.003912, IQR [0.052357, 0.057783]), corrected spread ratio 0.974509

## Affine rescaling (separate estimand)
crossfitted rescaled spread ratio: 0.370902
measures: strength of the per-unit sim-real coupling (transportability of an affine map): the ratio equals |slope| x the raw spread ratio, so with a raw ratio near 1 it is essentially the sim-real correlation
slope (full fit): 0.378785, sim-real correlation: 0.370971, raw spread ratio: 0.979369
Different estimand from the rectified variance; not part of the recalibration curve. It is not a verdict on spread fidelity: a regression-fitted map shrinks spread by its slope by construction (regression to the mean).


## Demo notes (Twin-2K-500, as shipped)

Mode: labelled fallback. The shipped simulated file is one draw per person (GPT-4.1-mini, wave 4), so on the main battery neither side is corrected and the gate is descriptive only.
Participants: 2058; numeric items used for the unit-level composite score: 70.
The gate uses the unit-level composite; per-item is reported alongside because the two levels can disagree. Per-item spread ratio (sim/real): median 0.916, IQR [0.854, 0.948] (see the per-item section in the report above).

F3 validation status: intervals are WITHHELD — no interval construction has passed coverage validation at nominal 90% in both validation regimes (band [88%, 92%], M = 500). The current candidate (outer unit bootstrap of the bias-corrected curve point) measured 87.8% at calibration n = 100 and 89.8% at n = 50. See the caveat in the report above; the point estimates are unaffected.
F3 at n=10 (point estimates only, intervals withheld): corrected spread ratio 1.001823, rectified variance median 0.049815, held-out median absolute log spread gap 0.152229. The held-out gap at this calibration size is large, so the n=10 point should be read as noisy.

Affine rescaling: the cross-fitted ratio (0.3709) measures the strength of the per-unit sim-real coupling, not spread fidelity: the per-unit correlation is 0.3710, the fitted slope is 0.3788, the raw spread ratio is 0.9794, and |slope| x raw ratio = 0.3710. A regression-fitted affine map shrinks spread by its slope by construction (regression to the mean).

## Retest subset (demo-script exploratory calculation)
Label: demo-script exploratory calculation, not a package result; the two measurements are survey waves months apart (waves 1-3 vs wave 4), not seed replicates.
Participants with both waves: 2058.
Uncorrected real SD (wave 4): 0.2340; corrected real SD: 0.2096.
Spread ratio vs corrected real: 1.0936, 90% CI [1.0598, 1.1322].
Verdict under one-side-corrected gating: abstain (accept never survives one-sided).

Keough cannot carry F3: its reference is cell-matched, not unit-paired, so no pairing exists for a rectifier. It demonstrates replicate mechanics only.

Curve reading: the recalibration curve points are the average over subsamples of this dataset. The curve averages subsamples of one fixed sample and converges to the full-sample estimate as n grows; the corrected ratios across n (about 0.97–1.00 here) do NOT show that small-n bias or inflation is gone/fixed — they show that convergence to this sample's full-sample estimate.
