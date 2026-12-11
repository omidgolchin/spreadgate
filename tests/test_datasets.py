"""Bundled example tables ship inside the package and load."""
import pytest

from spreadgate.datasets import (
    EXAMPLE_NAMES,
    example_path,
    load_example,
)


def test_example_names():
    assert EXAMPLE_NAMES == ("panel", "replicates", "pilot")


@pytest.mark.parametrize("name,shape", [
    ("panel", (600, 3)),
    ("replicates", (2000, 4)),
    ("pilot", (2500, 4)),
])
def test_load_example(name, shape):
    df = load_example(name)
    assert df.shape == shape
    assert {"unit_id", "source", "value"} <= set(df.columns)
    assert set(df["source"]) == {"real", "sim"}
    assert example_path(name).is_file()


def test_unknown_example_refused():
    with pytest.raises(ValueError, match="unknown example"):
        load_example("nope")


def test_package_data_matches_repo_examples():
    # The CSVs ship twice: in the package (for pip users) and in
    # examples/data/ (for the repo examples). They must not drift.
    from pathlib import Path

    repo = Path(__file__).resolve().parent.parent
    examples = repo / "examples" / "data"
    if not examples.is_dir():
        pytest.skip("repo examples not present (installed package)")
    for name in EXAMPLE_NAMES:
        assert (examples / f"{name}.csv").read_bytes() == \
            example_path(name).read_bytes()
