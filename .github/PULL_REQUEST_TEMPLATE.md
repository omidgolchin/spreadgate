## What this changes

<!-- One or two sentences. Link the issue if there is one. -->

## Honesty checklist

- [ ] If an estimator, interval, or gate rule changed, the
      affected recovery regimes were rerun and VALIDATION.md
      was updated in this same change — or the change states
      plainly why no regime is affected.
- [ ] No verdict is printed anywhere without its ratio,
      interval, bounds, correction status/basis, scope, and
      conditionality line (the verdict block is inseparable).
- [ ] No claim in docs/README goes beyond the validation
      record; no "first/only/novel" priority language.
- [ ] New behavior has a test that would have caught the bug /
      covers the feature, and `pytest` passes.
- [ ] Ruff is clean (`ruff check src tests`).
