# Testing conventions

This project uses Django's built-in test framework (`TestCase` and friends) for all formal tests.
This document covers the one smoke-test convention that isn't obvious from the standard Django docs.

## Formal tests

Use `TestCase` (or `TransactionTestCase` for cases needing non-transactional isolation). Run with:

```bash
python manage.py test
```

Coverage:

```bash
coverage run manage.py test
coverage report
```

## Smoke tests (ad-hoc, exploratory)

For ad-hoc smoke tests during development or debugging, use the isolated test-DB context manager
instead of running against the dev database:

```python
from scripts.smoke_test_db import isolated_test_db

with isolated_test_db():
    # Any ORM operation here targets a throwaway DB
    ...
# DB destroyed on exit
```

Works both as an imported module and as a `manage.py shell -c "..."` one-liner — see
`scripts/smoke_test_db.py`'s own docstring for both usage patterns.

To run the module's own self-test directly: `python -m scripts.smoke_test_db` (must use `-m` from
the project root — running it as a direct script path fails with `ModuleNotFoundError`, since that
invocation form doesn't put the project root on `sys.path`).

### Why this exists

Before this helper, smoke tests ran against the dev database, and Rule 17 (M8a-codified) required
capturing every created PK explicitly for cleanup. The `isolated_test_db()` context manager makes
the DB itself throwaway, eliminating the need for cleanup discipline entirely — the DB is destroyed
on exit whether the script succeeds or crashes.

### When NOT to use

- **Formal tests:** use `TestCase` — it provides better isolation (per-method rollback) and
  integrates with the test runner.
- **Production diagnostics against real data:** use a read-only `manage.py shell` — never create
  test data in production.

See `docs/rules_catalog.md` for Rule 17's full text and history.
