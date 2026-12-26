"""Command-line interface: ``spreadgate check | gate | plan``.

Reads a long table from CSV or Parquet and runs the same reports
as the Python API — no separate logic, so the CLI cannot drift
from the library. The table's columns are ``unit`` (or
``unit_id``), ``value``, and — for replicate data — ``draw`` (or
``replicate``); a ``source`` column (``real`` / ``sim``) splits
the sides, or pass the real data as its own file with
``--real-file`` (the main file is then the simulated side).

Exit codes (stable, for scripts and agents):

- 0 — a report or plan was produced (including ``abstain`` and
  ``descriptive_only`` verdicts: those are answers, not errors);
- 2 — usage or input error: bad arguments, an unreadable file,
  or a schema problem (the message names the column at fault);
- 3 — the package refused (a ``Refusal`` with its code and
  reason, or a report whose verdict is ``refused``).
"""
from __future__ import annotations

import argparse
import json
import sys

import pandas as pd

from .contract import Refusal
from .integration import attach_provenance
from .planner import plan_study, render_planner_markdown
from .report import (
    build_f1_report,
    build_report,
    render_markdown,
    to_json,
)

EXIT_OK = 0
EXIT_USAGE = 2
EXIT_REFUSAL = 3
EXIT_FAIL_ON = 4


class UsageError(Exception):
    """An input problem the user can fix (exit code 2)."""


def _read_table(path: str) -> pd.DataFrame:
    try:
        if path.endswith((".parquet", ".pq")):
            return pd.read_parquet(path)
        return pd.read_csv(path)
    except FileNotFoundError:
        raise UsageError(f"file not found: {path}") from None
    except ImportError:
        raise UsageError(
            "reading a parquet file needs a parquet engine: "
            "pip install pyarrow (or the CLI extra, "
            "pip install 'spreadgate[cli]')") from None
    except Exception as exc:  # unreadable / unparseable file
        raise UsageError(f"cannot read {path}: {exc}") from None


def _normalize(df: pd.DataFrame, path: str) -> pd.DataFrame:
    """Map CLI column names onto the package schema, or explain."""
    df = df.copy()
    renames = {}
    if "unit_id" not in df.columns and "unit" in df.columns:
        renames["unit"] = "unit_id"
    if "replicate" not in df.columns and "draw" in df.columns:
        renames["draw"] = "replicate"
    df = df.rename(columns=renames)
    if "unit_id" not in df.columns:
        raise UsageError(
            f"{path}: missing column for the unit id: expected "
            f"'unit' or 'unit_id' (found: {list(df.columns)})")
    if "value" not in df.columns:
        raise UsageError(
            f"{path}: missing column 'value' (the numeric "
            f"outcome); found: {list(df.columns)}")
    numeric = pd.to_numeric(df["value"], errors="coerce")
    bad = int(numeric.isna().sum() - df["value"].isna().sum())
    if bad > 0:
        raise UsageError(
            f"{path}: column 'value' has {bad} non-numeric "
            "entries; the outcome must be numeric")
    df["value"] = numeric
    return df


def _load_sides(args) -> pd.DataFrame:
    df = _normalize(_read_table(args.file), args.file)
    if args.real_file:
        if "source" in df.columns:
            raise UsageError(
                "--real-file was given but the main file already "
                "has a 'source' column; pass one or the other")
        real = _normalize(_read_table(args.real_file),
                          args.real_file)
        df["source"] = "sim"
        real["source"] = "real"
        return pd.concat([real, df], ignore_index=True)
    if "source" not in df.columns:
        raise UsageError(
            f"{args.file}: missing column 'source' (values "
            "'real'/'sim'); or pass --real-file FILE with the "
            "real data as its own file")
    bad = set(df["source"].unique()) - {"real", "sim"}
    if bad:
        raise UsageError(
            f"{args.file}: column 'source' must contain only "
            f"'real'/'sim'; found {sorted(bad)}")
    return df


def _has_replicates(df: pd.DataFrame) -> bool:
    return "replicate" in df.columns


def _build_check_report(df: pd.DataFrame, args) -> dict:
    bounds = tuple(args.band) if getattr(args, "band", None) \
        else (0.80, 1.25)
    if _has_replicates(df):
        return build_f1_report(df, replicate_scope=args.scope,
                               bounds=bounds)
    return build_report(df, bounds=bounds, run_curve=True)


def _print_refusal(refusal: Refusal, as_json: bool) -> int:
    if as_json:
        print(json.dumps({"status": "refused",
                          "code": refusal.code,
                          "reason": refusal.reason}, indent=2))
    else:
        print(f"refused: {refusal.code} — {refusal.reason}",
              file=sys.stderr)
    return EXIT_REFUSAL


def _cmd_check(args) -> int:
    df = _load_sides(args)
    try:
        report = _build_check_report(df, args)
    except Refusal as refusal:
        return _print_refusal(refusal, args.json)
    if args.json:
        print(to_json(attach_provenance(
            report, df, seed=20261205,
            config={"command": "check",
                    "scope": getattr(args, "scope", None),
                    "fail_on": getattr(args, "fail_on", None)
                    or []})))
    else:
        print(render_markdown(report), end="")
    verdict = report["verdict_block"]["verdict"]
    if verdict == "refused":
        return EXIT_REFUSAL
    if verdict in (getattr(args, "fail_on", None) or []):
        return EXIT_FAIL_ON
    return EXIT_OK


def _cmd_gate(args) -> int:
    df = _load_sides(args)
    try:
        report = _build_check_report(df, args)
    except Refusal as refusal:
        return _print_refusal(refusal, args.json)
    vb = report["verdict_block"]
    if args.json:
        print(to_json(attach_provenance(
            report, df, seed=20261205,
            config={"command": "gate",
                    "band": list(args.band),
                    "scope": getattr(args, "scope", None),
                    "fail_on": getattr(args, "fail_on", None)
                    or []})))
    else:
        cs = vb["correction_status"]
        lines = [
            f"verdict: {vb['verdict']}",
            f"spread ratio (sim/real): {vb['ratio']}",
            f"90% CI: {vb['ci90_ratio']}",
            f"equivalence bounds: {vb['bounds']}",
            f"correction status: real={cs['real']}, "
            f"sim={cs['sim']}",
            f"correction basis: {vb['correction_basis']}",
            f"replicate scope: {vb['replicate_scope']}",
            f"gating mode: {vb['gating_mode']}",
        ]
        reason = report.get("gate", {}).get("reason")
        if reason:
            lines.append(f"reason: {reason}")
        if vb["verdict"] == "refused" and "refusal" in vb:
            lines.append(f"refusal: {vb['refusal']['code']} — "
                         f"{vb['refusal']['reason']}")
        lines.append(vb["conditional_on"])
        print("\n".join(lines))
    if vb["verdict"] == "refused":
        return EXIT_REFUSAL
    if vb["verdict"] in (getattr(args, "fail_on", None) or []):
        return EXIT_FAIL_ON
    return EXIT_OK


def _int_list(text: str) -> list:
    try:
        return [int(x) for x in text.split(",") if x.strip()]
    except ValueError:
        raise argparse.ArgumentTypeError(
            f"expected a comma-separated list of integers, "
            f"got {text!r}") from None


def _cmd_plan(args) -> int:
    df = _normalize(_read_table(args.pilot), args.pilot)
    if "source" not in df.columns:
        raise UsageError(
            f"{args.pilot}: missing column 'source' (values "
            "'real'/'sim')")
    kwargs = {"replicate_scope": args.scope, "quick": args.quick,
              "target_decisive": args.target}
    if args.n_grid:
        kwargs["n_grid"] = args.n_grid
    if args.r_grid:
        kwargs["r_grid"] = args.r_grid
    if args.draws:
        kwargs["n_draws"] = args.draws
    if args.studies:
        kwargs["n_sim"] = args.studies
    try:
        plan = plan_study(df, **kwargs)
    except Refusal as refusal:
        return _print_refusal(refusal, args.json)
    if args.json:
        print(json.dumps(plan, indent=2, sort_keys=True))
    else:
        print(render_planner_markdown(plan), end="")
    return EXIT_OK


def _add_input_args(parser):
    parser.add_argument("file", help="long table (CSV or "
                        "Parquet): unit, draw, value, source")
    parser.add_argument("--real-file", metavar="FILE",
                        help="real data as its own file; the "
                             "main file is then the simulated side")
    parser.add_argument("--scope", metavar="SCOPE",
                        help="replicate-scope declaration "
                             "(required for replicate data; the "
                             "only scope that runs is 'seed_only')")
    parser.add_argument("--json", action="store_true",
                        help="print the JSON document instead of "
                             "the markdown rendering")
    parser.add_argument("--fail-on", action="append",
                        choices=["refine", "abstain"],
                        metavar="VERDICT",
                        help="opt-in pipeline gate: exit 4 when "
                             "the verdict is VERDICT (repeat "
                             "for both); default exit contract "
                             "unchanged")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="spreadgate",
        description="Does a simulated population reproduce how "
                    "much real units differ? Seed-corrected "
                    "spread, an equivalence gate on spread, and "
                    "a study planner.",
        epilog="exit codes: 0 = a report/plan was produced "
               "(abstain and descriptive_only are answers, not "
               "errors); 2 = usage or input error (the message "
               "names the problem); 3 = the package refused "
               "(code + reason); 4 = opt-in --fail-on verdict "
               "matched.")
    sub = parser.add_subparsers(dest="command", required=True)

    p_check = sub.add_parser(
        "check", help="seed-corrected spread with CI, or a "
                      "refusal (one-draw data: descriptive ratio)")
    _add_input_args(p_check)
    p_check.set_defaults(func=_cmd_check)

    p_gate = sub.add_parser(
        "gate", help="accept / refine / abstain against a band "
                     "set in advance")
    _add_input_args(p_gate)
    p_gate.add_argument("--band", nargs=2, type=float,
                        required=True, metavar=("LO", "HI"),
                        help="equivalence bounds, e.g. "
                             "--band 0.8 1.25")
    p_gate.set_defaults(func=_cmd_gate)

    p_plan = sub.add_parser(
        "plan", help="plan a study from a pilot (experimental: "
                     "the recommendation failed 2 of 5 judged "
                     "setups in validation; widths are the more "
                     "reliable output)")
    p_plan.add_argument("--pilot", required=True, metavar="FILE",
                        help="pilot table (CSV or Parquet) with "
                             "replicates on both sides")
    p_plan.add_argument("--quick", action="store_true",
                        help="fewer simulations (wider Monte "
                             "Carlo SEs, printed)")
    p_plan.add_argument("--scope", metavar="SCOPE",
                        help="replicate-scope declaration "
                             "('seed_only')")
    p_plan.add_argument("--target", type=float, default=0.70,
                        help="target averaged assurance "
                             "(headline), default 0.70; "
                             "centre filter fixed at 0.80")
    p_plan.add_argument("--n-grid", type=_int_list, metavar="LIST",
                        help="candidate units per side, comma-"
                             "separated (default: the full grid)")
    p_plan.add_argument("--r-grid", type=_int_list, metavar="LIST",
                        help="candidate draws per unit, comma-"
                             "separated (default: the full grid)")
    p_plan.add_argument("--draws", type=int, metavar="N",
                        help="assurance draws per design")
    p_plan.add_argument("--studies", type=int, metavar="N",
                        help="simulated studies per draw")
    p_plan.add_argument("--json", action="store_true",
                        help="print the JSON document instead of "
                             "the markdown rendering")
    p_plan.set_defaults(func=_cmd_plan)
    return parser


def main(argv=None) -> int:
    """Console entry point: parse ``argv`` and run the command.

    Returns the process exit code (see the module docstring):
    0 success, 2 usage/input error, 3 refusal.
    """
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except UsageError as err:
        print(f"error: {err}", file=sys.stderr)
        return EXIT_USAGE


if __name__ == "__main__":
    sys.exit(main())
