"""
Isolated test-DB context manager for smoke tests.

Wraps Django's own connection.creation.create_test_db() / destroy_test_db()
so any ad-hoc smoke test can run against a throwaway database instead of the
dev database.

This replaces the Rule 17 "scoped-PK-capture cleanup" discipline that M8a
codified for shell smoke tests. Rule 17 was necessary when smoke tests ran
against the dev DB and needed to clean up only what the script created. With
this context manager, smoke tests run against a throwaway DB that is
destroyed on exit — no cleanup discipline needed because the DB itself is
discarded.

## Usage patterns

### Pattern 1: standalone Python script

    from scripts.smoke_test_db import isolated_test_db

    with isolated_test_db():
        from accounts.models import User
        User.objects.create_user(username="x", email="x@example.com", password="pw")
        # ... smoke test logic against the throwaway DB ...
    # DB automatically destroyed on exit

### Pattern 2: manage.py shell one-liner

    python manage.py shell -c "
    from scripts.smoke_test_db import isolated_test_db
    with isolated_test_db():
        from accounts.models import User
        # ... smoke test logic ...
    "

Both patterns produce the same isolation guarantee. Neither requires Rule 17
cleanup discipline because the DB is entirely discarded.

## When to use vs. when not to

Use this for:
- Ad-hoc smoke tests during development
- Exploratory queries during debugging
- Verification scripts that need to create test data

Do NOT use this for:
- Formal unit/integration tests — use TestCase instead (transactional
  rollback per test method, integrates with the test runner)
- Production diagnostics that must run against real data — use a read-only
  Django shell instead; never create test data in production
"""

from contextlib import contextmanager

from django.db import connection


@contextmanager
def isolated_test_db(*, verbosity=0, keepdb=False):
    """
    Context manager providing an isolated, throwaway test database.

    Creates a test DB on entry, destroys it on exit, and restores the
    connection to the original (dev) database name afterward. All ORM
    operations within the `with` block execute against the isolated DB, not
    the dev DB.

    Args:
        verbosity: 0-3, Django's standard verbosity level for test-DB
            creation/destruction output. Default 0 (silent).
        keepdb: if True, does not destroy the DB on exit. Useful for
            debugging when a smoke test fails and you want to inspect state
            afterward. Default False (destroy on exit).

    Yields:
        None. The isolated DB is the active DB for the entire `with` block;
        all Django ORM operations transparently target it.

    Example:
        with isolated_test_db():
            from accounts.models import User
            u = User.objects.create_user(
                username="smoke_test",
                email="smoke@example.com",
                password="pass",
            )
            assert u.pk is not None
        # DB destroyed here; the 'u' variable's row no longer exists anywhere
    """
    old_name = connection.settings_dict["NAME"]
    connection.creation.create_test_db(
        verbosity=verbosity,
        autoclobber=True,
        keepdb=keepdb,
    )
    try:
        yield
    finally:
        connection.creation.destroy_test_db(
            old_name,
            verbosity=verbosity,
            keepdb=keepdb,
        )


if __name__ == "__main__":
    # Self-test: verify the context manager works standalone (Rule 4 —
    # verify by consequence, by actually running it, not by inspection).
    #
    # Must be run as a module (`python -m scripts.smoke_test_db`) from the
    # project root, not as a direct script (`python scripts/smoke_test_db.py`)
    # — the latter puts scripts/ itself on sys.path instead of the project
    # root, and `import jobportal.settings.dev` below fails with
    # ModuleNotFoundError. Verified directly; this is not a hypothetical.
    import os

    import django

    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "jobportal.settings.dev")
    django.setup()

    with isolated_test_db(verbosity=1):
        from django.contrib.auth import get_user_model

        User = get_user_model()
        u = User.objects.create_user(
            username="self_test_user",
            email="self_test@example.com",
            password="testpass",
        )
        assert User.objects.filter(pk=u.pk).exists()
        print(f"Self-test: created User pk={u.pk} in isolated DB")

    # After exit, the user does not exist in the dev DB.
    print("Self-test: isolated DB destroyed, dev DB untouched")
