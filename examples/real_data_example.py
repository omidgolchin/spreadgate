"""Real-data worked example: one Keough slice, runtime fetch.

    python examples/real_data_example.py

Data: "A Validity Ladder for LLM-Simulated Populations"
(Zenodo DOI 10.5281/zenodo.23147356), licence CC BY-NC-SA 4.0.
The archive is downloaded at runtime into demos/keough/data/
(git-ignored) and is never committed or redistributed here.

One slice: deepseek/deepseek-chat-v3, clinical prompt, 120
designed profiles x 30 iterations, PHQ-8 total as shipped.
Reference: NHANES overall unweighted SD 4.133519 (n = 36,274),
summary statistics only, through reference-summary mode.

Expected reading (see docs/how-to/real-data-example.md):
corrected ratio about 0.35, verdict abstain. The simulated
profiles differ far less than real respondents, but the real
side is uncorrected summary data, so the directional gate
withholds the below-band refine verdict and abstains instead.
That withholding is the point of the example.
"""
import sys
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "demos" / "keough"))

from run_demo import fetch  # noqa: E402  (runtime fetch, CC BY-NC-SA)

import spreadgate as sg  # noqa: E402


def main():
    draws_path, _ = fetch()
    draws = pd.read_csv(draws_path)
    slice_ = draws[
        (draws["model"] == "deepseek/deepseek-chat-v3")
        & (draws["prompt_condition"] == "clinical")]
    df = pd.DataFrame({
        "unit_id": slice_["profile_id"],
        "source": "sim",
        "replicate": slice_["iteration"],
        "value": slice_["phq8_total"],
    })
    report = sg.report(
        df, mode="replicates", replicate_scope="seed_only",
        reference_sd=4.133519, reference_n=36274)
    print(sg.render_markdown(report))


if __name__ == "__main__":
    main()
