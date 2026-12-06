"""spreadgate: does a simulated population reproduce how much real
units differ — the spread — with honest treatment of run-to-run noise?

Surface: the F3 recalibration curve (rectified variance), the honest
one-draw mode, the directional spread equivalence gate, and (Stage 2)
F1, the seed-corrected spread estimator with its enforced replicate
contract.
"""
from .contract import ONE_DRAW_SCOPE, Refusal, validate_replicate_scope
from .core import aggregate, paired_frame, per_item_spread
from .f1 import crossed_seed_screen, f1_corrected_spread
from .f3 import affine_rescaling, recalibration_curve, rectified_variance
from .gate import DEFAULT_BOUNDS, decide_gate, spread_gate
from .report import build_f1_report, build_report, render_markdown, to_json

__version__ = "0.1.0.dev0"
__all__ = ["ONE_DRAW_SCOPE", "Refusal", "validate_replicate_scope",
           "aggregate", "paired_frame", "per_item_spread",
           "crossed_seed_screen", "f1_corrected_spread",
           "affine_rescaling",
           "recalibration_curve", "rectified_variance", "DEFAULT_BOUNDS",
           "decide_gate", "spread_gate",
           "build_f1_report", "build_report", "render_markdown",
           "to_json"]
