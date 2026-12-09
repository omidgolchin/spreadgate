"""CLI tests: every command on its success, refusal and
bad-schema paths, with the documented exit codes (0 success,
2 usage/input error, 3 refusal).

The CLI is a thin shell over the report/planner builders, so
these tests pin the shell's own behaviour: column-name mapping
(unit/draw as well as unit_id/replicate), --real-file, --json,
--band, and the exit-code contract.
"""
import json
from pathlib import Path

import pandas as pd
import pytest

from spreadgate.cli import main

DATA = Path(__file__).resolve().parents[1] / "examples" / "data"

PLAN_ARGS = ["--quick", "--n-grid", "100,200,400", "--r-grid",
             "5,10", "--draws", "5", "--studies", "5"]


def test_check_replicates_success(capsys):
    code = main(["check", str(DATA / "replicates.csv"),
                 "--scope", "seed_only"])
    out = capsys.readouterr().out
    assert code == 0
    assert "verdict: abstain" in out  # the bundled example abstains
    assert "0.766555" in out


def test_check_json(capsys):
    code = main(["check", str(DATA / "replicates.csv"),
                 "--scope", "seed_only", "--json"])
    doc = json.loads(capsys.readouterr().out)
    assert code == 0
    assert doc["verdict_block"]["verdict"] == "abstain"


def test_check_one_draw_success(capsys):
    code = main(["check", str(DATA / "panel.csv")])
    out = capsys.readouterr().out
    assert code == 0
    assert "verdict: descriptive_only" in out


def test_check_missing_scope_is_refusal_a8(capsys):
    code = main(["check", str(DATA / "replicates.csv")])
    err = capsys.readouterr().err
    assert code == 3
    assert "A8" in err


def test_check_refusal_json(capsys):
    code = main(["check", str(DATA / "replicates.csv"), "--json"])
    doc = json.loads(capsys.readouterr().out)
    assert code == 3
    assert doc["status"] == "refused"
    assert doc["code"] == "A8"


def test_check_missing_file_is_usage_error(capsys):
    code = main(["check", str(DATA / "no_such_file.csv")])
    err = capsys.readouterr().err
    assert code == 2
    assert "file not found" in err


def test_check_bad_schema_names_the_column(tmp_path, capsys):
    bad = tmp_path / "bad.csv"
    bad.write_text("unit,draw\n1,2\n")
    code = main(["check", str(bad), "--scope", "seed_only"])
    err = capsys.readouterr().err
    assert code == 2
    assert "'value'" in err


def test_check_non_numeric_value_names_the_column(tmp_path, capsys):
    bad = tmp_path / "bad.csv"
    bad.write_text("unit,source,draw,value\n1,real,1,abc\n")
    code = main(["check", str(bad), "--scope", "seed_only"])
    err = capsys.readouterr().err
    assert code == 2
    assert "'value'" in err and "non-numeric" in err


def test_check_brief_column_names(tmp_path, capsys):
    df = pd.read_csv(DATA / "replicates.csv").rename(
        columns={"unit_id": "unit", "replicate": "draw"})
    path = tmp_path / "brief.csv"
    df.to_csv(path, index=False)
    code = main(["check", str(path), "--scope", "seed_only"])
    out = capsys.readouterr().out
    assert code == 0
    assert "verdict: abstain" in out


def test_check_real_file(tmp_path, capsys):
    df = pd.read_csv(DATA / "replicates.csv")
    sim = df[df["source"] == "sim"].drop(columns=["source"])
    real = df[df["source"] == "real"].drop(columns=["source"])
    sim_path, real_path = tmp_path / "sim.csv", tmp_path / "real.csv"
    sim.to_csv(sim_path, index=False)
    real.to_csv(real_path, index=False)
    code = main(["check", str(sim_path), "--real-file",
                 str(real_path), "--scope", "seed_only"])
    out = capsys.readouterr().out
    assert code == 0
    assert "verdict: abstain" in out


def test_gate_success_with_reason(capsys):
    code = main(["gate", str(DATA / "replicates.csv"),
                 "--band", "0.8", "1.25", "--scope", "seed_only"])
    out = capsys.readouterr().out
    assert code == 0
    assert "verdict: abstain" in out
    assert "reason:" in out
    assert "equivalence bounds: [0.8, 1.25]" in out


def test_gate_requires_band():
    with pytest.raises(SystemExit) as excinfo:
        main(["gate", str(DATA / "replicates.csv"),
              "--scope", "seed_only"])
    assert excinfo.value.code == 2


def test_gate_json(capsys):
    code = main(["gate", str(DATA / "replicates.csv"),
                 "--band", "0.8", "1.25", "--scope", "seed_only",
                 "--json"])
    doc = json.loads(capsys.readouterr().out)
    assert code == 0
    assert doc["verdict_block"]["bounds"] == [0.8, 1.25]


def test_plan_success_marks_experimental(capsys):
    code = main(["plan", "--pilot", str(DATA / "pilot.csv"),
                 "--scope", "seed_only"] + PLAN_ARGS)
    out = capsys.readouterr().out
    assert code == 0
    assert "experimental" in out


def test_plan_json(capsys):
    code = main(["plan", "--pilot", str(DATA / "pilot.csv"),
                 "--scope", "seed_only", "--json"] + PLAN_ARGS)
    doc = json.loads(capsys.readouterr().out)
    assert code == 0
    assert doc["recommendation_label"] == "experimental"


def test_plan_missing_scope_is_refusal(capsys):
    code = main(["plan", "--pilot", str(DATA / "pilot.csv")]
                + PLAN_ARGS)
    err = capsys.readouterr().err
    assert code == 3
    assert "A8" in err
