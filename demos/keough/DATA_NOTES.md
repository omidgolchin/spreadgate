# Keough demo — data notes

- Source: Zenodo record 23147356, "A Validity Ladder for
  LLM-Simulated Populations: Code, Data and Receipts", v1.0.1.
  Single zip, 41,937,775 bytes, md5 3a1dc57c6543706853e2e7a723f054b6
  (verified in Stage 1). Licence for the corpus: CC BY-NC-SA 4.0 —
  runtime fetch only, never committed here; `data/` is git-ignored.
- Draw file: `data/model_outputs_v3.csv`, 28,800 rows = 120
  profiles x 4 models x 2 prompt conditions x 30 iterations.
  Columns used: model, profile_id, iteration, prompt_condition,
  phq8_total. Shipped PHQ-8 totals range 0-29 (as shipped; the
  PHQ-8 has 8 items).
- Reference file: `groundtruth/phq8_groundtruth_nhanes_2005_2018.csv`
  contains ONLY published summary statistics (dimension x group
  rows: n, weighted/unweighted mean and SD). There are no NHANES
  respondent rows in the archive, so no respondent-level spread
  comparison or respondent bootstrap is possible from it. The demo
  therefore uses the package's reference-summary mode with the
  overall unweighted SD (u_sd = 4.133519, n = 36,274). The weighted
  SD (3.935203) would raise every ratio by a factor of about 1.05
  and changes no verdict in this demo.
- The 120 profiles are a designed grid (48 designed cells per the
  design record; 120 profile variants ship in the draw file), not
  a sample. See the designed-units declaration in demo_report.md.
- Keough cannot carry F3: profiles and NHANES respondents are not
  unit-paired (the reference is cell-matched summary statistics),
  so no rectifier pairing exists.
