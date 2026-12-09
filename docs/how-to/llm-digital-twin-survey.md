# Checking an LLM digital-twin survey

You have a survey run on real respondents, and the same survey
run on LLM "twins" of those respondents. The twins' *average*
answers look right. The question spreadgate answers: do the
twins **differ from each other** as much as the real respondents
do? LLM twins are usually too uniform — the persona conditioning
pulls everyone toward the same reasonable answer — and a
mean-only check will never see it.

## Shape of the data

One row per respondent × question × run:

| column | in this problem |
|---|---|
| `unit_id` | the respondent (the same id on the real and twin sides) |
| `source` | `real` for the human answer, `sim` for the twin's |
| `item` | the question id |
| `replicate` | the run/seed id, if you ran the twin more than once |
| `value` | the numeric answer (or a numeric score per question) |

The gate operates on the **unit-level score** — each
respondent's mean across their questions — and the report also
carries the per-item spread ratios alongside, because the two
levels can disagree: twins can match the spread on every
individual question and still compress the spread of the total
score (or the reverse).

## If you ran each twin once

```python
import spreadgate as sg

report = sg.report(df, mode="one_draw")
```

You get a descriptive ratio with bias directions, and — the
units are paired, the same respondents on both sides — the F3
recalibration curve: how the corrected real-spread estimate
moves with the size of a paired calibration sample. That is the
right output for one run: with a single draw there is no way to
know how much of the twin spread is sampling wobble, so there is
no verdict. If the descriptive ratio is far from 1, that is a
finding about the point estimate, not a gate decision.

!!! warning "Likert scales"
    If `value` is a single 1–5 or 1–7 Likert item, expect refusal
    A7: bounded, piled scales are a named cut regime. Score each
    respondent by their mean across many items (the unit-level
    score above) — that is the quantity the gate reads anyway.

## If you ran each twin several times (seeds)

Now the seed noise is measurable, and the gate can fire:

```python
report = sg.report(df, mode="replicates",
                   replicate_scope="seed_only")
```

Declare `seed_only` only if the runs differ *only* by seed —
same prompt, same model settings. If you varied the prompt per
run, that is a `seed+prompt` design, which this version refuses
(A8): run the gate separately within each prompt condition
instead.

Read the verdict block, then the per-item section: a `refine`
on the unit-level score with per-item medians near 1 usually
means the twins' *combination* of answers is too uniform (each
question looks fine; the respondents don't differ enough in
total). A `refine` with per-item medians also below the band is
the simpler story: the twins compress every question.

## Planning the human sample

If the human side is the expensive part, the F3 curve in the
one-draw report is the planning output: it shows how much
paired real data a recalibration would need, as point estimates
with repeat precision. Its intervals are withheld (no
construction has passed coverage validation), so read the curve
as "the estimate stabilises around here", not as a confidence
statement.
