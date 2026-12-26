"""spreadgate: does a simulated population reproduce how much real
units differ — the spread — with honest treatment of run-to-run noise?

Surface: one entry point, ``report(df, mode=...)``; the F3
recalibration curve (rectified variance) for paired one-draw data;
the honest one-draw mode; the directional spread equivalence gate;
F1, the seed-corrected spread estimator for replicate data,
with its enforced replicate contract.
"""
from . import datasets
from .battery import battery_report, render_battery_markdown
from .contract import (
           ALLOWED_SCOPES,
           ONE_DRAW_SCOPE,
           Refusal,
           validate_replicate_scope,
)
from .core import aggregate, paired_frame, per_item_spread
from .f1 import crossed_seed_screen, f1_corrected_spread
from .f3 import affine_rescaling, recalibration_curve, rectified_variance
from .gate import DEFAULT_BOUNDS, decide_gate, spread_gate
from .integration import (
           attach_provenance,
           deterministic_json,
           input_hash,
           plot_data,
           provenance,
           validate_document,
           verdict_schema,
)
from .manufacturing import (
           apply_sentinels,
           complete_picture_panel,
           render_panel_markdown,
           validate_manufacturing_contract,
)
from .plot import plot_verdict
from .report import (
           build_f1_report,
           build_report,
           render_markdown,
           report,
           to_json,
)
from .shape import shape_complements
from .subgroups import subgroup_report
from .tail_panel import render_tail_panel_markdown, tail_panel
from .variance_allocation import (
           render_variance_allocation_markdown,
           variance_allocation,
)

__version__ = "0.5.0"
__all__ = ["datasets",
           "ALLOWED_SCOPES", "ONE_DRAW_SCOPE", "Refusal",
           "validate_replicate_scope",
           "aggregate", "paired_frame", "per_item_spread",
           "crossed_seed_screen", "f1_corrected_spread",
           "affine_rescaling",
           "recalibration_curve", "rectified_variance", "DEFAULT_BOUNDS",
           "decide_gate", "spread_gate",
           "build_f1_report", "build_report", "render_markdown",
           "report", "to_json",
           "shape_complements", "plot_verdict", "subgroup_report",
           "battery_report", "render_battery_markdown",
           "variance_allocation",
           "render_variance_allocation_markdown",
           "tail_panel", "render_tail_panel_markdown",
           "validate_manufacturing_contract", "apply_sentinels",
           "complete_picture_panel", "render_panel_markdown",
           "attach_provenance", "deterministic_json",
           "input_hash", "plot_data", "provenance",
           "validate_document", "verdict_schema"]
