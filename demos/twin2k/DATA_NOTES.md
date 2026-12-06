# Twin-2K-500 — what actually ships (inspected 2026-12-05)

Source: Hugging Face dataset `LLM-Digital-Twin/Twin-2K-500`,
licence CC BY 4.0, ungated. The repository ships 183 files. The demo
uses only the default simulation folder
`LLM_simulation_results/GPT4.1-mini-simulation-llm-vs-human/`:

| file | rows | columns | content |
|---|---|---|---|
| `responses_llm_imputed_formatted.csv` | 2,059 (incl. 1 shipped sub-header row) | 168 | GPT-4.1-mini simulated wave-4 answers, one draw per person |
| `responses_wave4_formatted.csv` | 2,059 (same) | 168 | human wave-4 answers |
| `responses_wave1_3_formatted.csv` | 2,059 (same) | 168 | human waves 1–3 answers in the same formatted columns |

Facts found on inspection:

- Dropping the sub-header row leaves **2,058 participants**, keyed by
  `TWIN_ID`; all three files share the same participant set and the
  same 168 columns, but **row order differs between files** — the demo
  aligns on `TWIN_ID`, never on row position.
- The first 8 columns are Qualtrics metadata (dates, status, progress,
  duration). Of the remaining columns, **70 are numeric for >80% of
  participants in all three files**; those form the demo's battery.
  The unit-level score is the per-participant mean of those items
  z-scored by the human wave-4 mean/SD.
- The simulated file is exactly **one draw per person** (wave 4,
  GPT-4.1-mini default setup). There is no replicate dimension in the
  shipped simulation folder used here. (Other folders ship other
  specifications; the demo deliberately uses the default one only.)
- Retest structure: wave 4 repeated the heuristics-and-biases tasks of
  waves 1–3, so `responses_wave1_3_formatted.csv` +
  `responses_wave4_formatted.csv` give two real measurements per
  participant on the same battery. Any correction built on them in
  the demo is a demo-script exploratory calculation, not a package
  result; the two measurements are survey waves months apart, not
  seed replicates.
- A mapping file (`wave4_formatted_to_catalog_mapping.json`, 126
  entries) maps the formatted columns back to catalogue question IDs;
  the demo does not need it because all three files share columns.

Downloaded data files are kept out of version control (see
`.gitignore`); `run_demo.py` re-fetches them.
