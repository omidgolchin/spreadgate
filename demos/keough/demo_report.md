Attribution: data from "A Validity Ladder for LLM-Simulated Populations: Code, Data and Receipts" (Zenodo DOI 10.5281/zenodo.23147356; licence CC BY-NC-SA 4.0 per DATA_NOTES.md); data are runtime-fetch only and are not committed in this repository.

# Demo A — F1 on the Keough corpus (through the package)

the 120 simulated units are a designed profile grid, not a sample from a population; the reference spread is across sampled NHANES respondents. This demo certifies F1 mechanics on real draws; sampled-population inference is certified by the recovery suite.

Reference: NHANES PHQ-8 total, overall unweighted SD 4.133519 (n = 36274, summary statistics only in the archive; uncorrected). Replicate scope: seed_only within each model x prompt-condition slice.

Interval coverage: NOT coverage-validated in this mode. The reference-summary percentile interval measured 87.7% coverage at nominal 90% in the recovery suite (M = 1000), just outside the [88%, 92%] band; the corrected intervals below are reported for diagnosis, not as validated uncertainty statements (the package output carries the same label).

## Arm: full_depth_R30

| slice | corrected ratio [90% CI] | corrected verdict | uncorrected ratio | uncorrected verdict |
|---|---|---|---|---|
| deepseek/deepseek-chat-v3 / clinical | 0.353 [0.312, 0.391] | abstain | 0.359 | descriptive_only |
| deepseek/deepseek-chat-v3 / narrative | 0.307 [0.268, 0.340] | abstain | 0.312 | descriptive_only |
| google/gemini-3-flash-preview / clinical | 1.047 [0.977, 1.108] | abstain | 1.049 | descriptive_only |
| google/gemini-3-flash-preview / narrative | 1.100 [1.024, 1.154] | abstain | 1.102 | descriptive_only |
| openai/gpt-4o-mini / clinical | 0.332 [0.302, 0.356] | abstain | 0.341 | descriptive_only |
| openai/gpt-4o-mini / narrative | 0.217 [0.193, 0.237] | abstain | 0.231 | descriptive_only |
| z-ai/glm-4.7 / clinical | 0.938 [0.855, 1.010] | abstain | 0.943 | descriptive_only |
| z-ai/glm-4.7 / narrative | 1.086 [1.004, 1.154] | abstain | 1.089 | descriptive_only |

## Arm: small_R2

| slice | corrected ratio [90% CI] | corrected verdict | uncorrected ratio | uncorrected verdict |
|---|---|---|---|---|
| deepseek/deepseek-chat-v3 / clinical | 0.387 [0.321, 0.445] | abstain | 0.440 | descriptive_only |
| deepseek/deepseek-chat-v3 / narrative | 0.266 [0.210, 0.310] | abstain | 0.335 | descriptive_only |
| google/gemini-3-flash-preview / clinical | 1.039 [0.968, 1.099] | abstain | 1.067 | descriptive_only |
| google/gemini-3-flash-preview / narrative | 1.131 [1.043, 1.190] | abstain | 1.157 | descriptive_only |
| openai/gpt-4o-mini / clinical | refused (A1, cut regime r2_at_high_seed_share) | refused | 0.468 | descriptive_only |
| openai/gpt-4o-mini / narrative | refused (A1, cut regime r2_at_high_seed_share) | refused | 0.393 | descriptive_only |
| z-ai/glm-4.7 / clinical | 0.911 [0.803, 1.000] | abstain | 0.985 | descriptive_only |
| z-ai/glm-4.7 / narrative | 1.074 [0.984, 1.151] | abstain | 1.129 | descriptive_only |

## Pre-committed verdict-contrast check

Criterion: a flip is a gate verdict that differs between the corrected and uncorrected reads, or between the two arms' corrected reads.
Verdict-label differences (corrected vs uncorrected): 16 of 16 slice-arms.
Verdict-label differences (across arms): ['openai/gpt-4o-mini|clinical', 'openai/gpt-4o-mini|narrative'].
Flip occurred (literal criterion): True.
Decisive flips (a differing pair involving an accept or refine verdict): none.

Plain-language reading: every differing pair is descriptive_only (the uncorrected read, which cannot gate by the directional table) versus a computed abstain or a cut-regime refusal on the corrected read. No corrected or uncorrected read in either arm produces a decisive verdict (accept or refine) anywhere: the reference side is uncorrected, so the one-side-corrected row of the table withholds accept always and withholds the below-bound refine. The correction moves the ratio materially at small R, but no gate decision flips.
