# Contributing

Thanks for looking. spreadgate is a small library with strict
honesty rules; contributions that keep them are welcome.

## Ground rules

- **No weakened intervals.** A regime whose interval misses its
  coverage band in the recovery suite is cut (the package
  refuses or abstains there), never shipped with a wider claim.
  If you change an estimator or an interval, rerun the affected
  regimes and update VALIDATION.md in the same change.
- **Every fix ships with the test that would have caught the
  bug.** Bug reports are most useful with a small input table
  that reproduces the problem.
- **Verdicts travel with their caveats.** The verdict block is
  inseparable by design; do not add a code path that prints a
  verdict word without its ratio, interval, bounds, correction
  status/basis, scope, and conditionality line.
- **Refusals are results.** If the honest answer for an input is
  a refusal or an abstention, return it with its code and reason
  rather than falling back to a number.

## Development

```
python -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pre-commit install
pytest            # fast test suite
```

The recovery suite is the slow, Monte Carlo part:

```
cd tests/recovery
python run_recovery.py --M 1000 --boot 1000 --write   # full run
python run_recovery.py --regimes balanced_normal --M 200
```

It is reproducible (fixed seeds per regime) and is run manually
or via the workflow's manual trigger, not in per-push CI.

## Documentation

```
pip install -e ".[docs]"
mkdocs build --strict   # must pass with no warnings
```

The docs live in `docs/`; the validation and changelog pages
include `VALIDATION.md` / `CHANGELOG.md` verbatim — edit those
files, not the pages. Docstring examples on public functions
run as doctests: `pytest --doctest-modules src/spreadgate/`.

## CLI

The `spreadgate` command (`src/spreadgate/cli.py`) is a thin
argparse wrapper over the same builders the Python API uses —
no separate logic. Exit codes are part of its contract
(0 success, 2 usage/input error, 3 refusal) and are covered by
`tests/test_cli.py`; keep them stable.

## Style

Ruff (configuration in `pyproject.toml`) via pre-commit. Public
functions carry docstrings and full type hints.
