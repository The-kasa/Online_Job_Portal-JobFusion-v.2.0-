"""
Shared test fixture helpers for the applications test suite.

Plain functions + Model.objects.create() — matching jobs/tests' existing
make_company()/make_job() convention (no factory_boy anywhere in this
codebase). Centralized here rather than duplicated per-file because
applications tests need seeker+employer+job combinations across all four
test modules, unlike jobs/tests where a helper was only reused in 1-2 files.
"""

from datetime import timedelta

from django.utils import timezone

from accounts.models import Resume, User
from companies.models import Company
from jobs.models import Job, JobCategory

DEFAULT_PASSWORD = "Pass1234!"


def make_seeker(username="seeker1", with_active_resume=True):
    """Create a User + JobSeekerProfile, optionally with an active Resume."""
    user = User.objects.create_user(
        username=username,
        email=f"{username}@example.com",
        password=DEFAULT_PASSWORD,
        role=User.Role.JOB_SEEKER,
        is_active=True,
    )
    profile = user.job_seeker_profile
    if with_active_resume:
        Resume.objects.create(profile=profile, file="resumes/test.pdf", is_active=True)
    return user


def make_employer(username="employer1", with_approved_company=True):
    """Create a User + EmployerProfile, optionally approved with a Company."""
    user = User.objects.create_user(
        username=username,
        email=f"{username}@example.com",
        password=DEFAULT_PASSWORD,
        role=User.Role.EMPLOYER,
        is_active=True,
    )
    if with_approved_company:
        user.employer_profile.is_approved = True
        user.employer_profile.save()
        Company.objects.create(employer_profile=user.employer_profile, name=f"{username} Co")
    return user


def make_job(employer=None, status=Job.Status.PUBLISHED, days_until_deadline=30, **overrides):
    """Create a Job under the given (or a fresh) employer's company."""
    if employer is None:
        employer = make_employer()
    category, _ = JobCategory.objects.get_or_create(name="Engineering")
    defaults = {
        "company": employer.employer_profile.company,
        "category": category,
        "title": "Backend Developer",
        "description": "Build things.",
        "job_type": Job.JobType.FULL_TIME,
        "experience_level": Job.ExperienceLevel.MID,
        "location": "Kathmandu",
        "deadline": timezone.localdate() + timedelta(days=days_until_deadline),
        "status": status,
    }
    defaults.update(overrides)
    return Job.objects.create(**defaults)


def make_admin(username="admin1", is_verified=True):
    """Create an admin User for dashboard tests.

    Matches make_seeker()/make_employer()'s convention: a fixed default
    name, with uniqueness the caller's responsibility across multiple
    calls in one test (Rule 5) — not an auto-generated suffix.
    """
    return User.objects.create_user(
        username=username,
        email=f"{username}@example.com",
        password=DEFAULT_PASSWORD,
        role=User.Role.ADMIN,
        is_active=True,
        is_verified=is_verified,
    )


def make_application(job=None, seeker=None, status="submitted", **overrides):
    """Create an Application, creating a job/seeker if not supplied."""
    from applications.models import Application

    if job is None:
        job = make_job()
    if seeker is None:
        seeker = make_seeker()
    defaults = {
        "job": job,
        "job_seeker": seeker.job_seeker_profile,
        "resume": seeker.job_seeker_profile.resumes.filter(is_active=True).first(),
        "status": status,
    }
    defaults.update(overrides)
    return Application.objects.create(**defaults)


def make_suspended_user(username="suspended_user", actor=None, reason="test suspension"):
    """
    Create a User in the fully-suspended state.

    Uses the M7 suspend_user service (not direct .save()) to ensure the
    fixture matches production suspension semantics: is_suspended=True,
    is_active=False, suspension_reason set, suspended_at populated,
    suspended_by populated. Rule 10 discipline applied to fixtures.

    Args:
        username: explicit username (default: fixed, caller's responsibility
            for uniqueness across multiple calls in one test — Rule 5,
            matching make_seeker()/make_employer()'s convention)
        actor: the admin performing the suspension (default: creates one)
        reason: suspension reason (default: "test suspension")

    Returns:
        The suspended User
    """
    from accounts.services import suspend_user

    if actor is None:
        actor = make_admin()
    seeker = make_seeker(username)
    suspend_user(user=seeker, actor=actor, reason=reason)
    seeker.refresh_from_db()
    return seeker


def make_pending_employer(username="pending_employer"):
    """Create an employer User whose EmployerProfile is pending approval
    (is_approved=False, no Company). Returns the User (matches
    make_employer()'s return shape)."""
    return make_employer(username, with_approved_company=False)


def make_pending_job(employer=None, **overrides):
    """
    Create a Job in PENDING_APPROVAL status. Requires an approved employer
    (an unapproved employer cannot post jobs) — creates one if not supplied.
    """
    if employer is None:
        employer = make_employer()
    overrides.setdefault("status", Job.Status.PENDING_APPROVAL)
    return make_job(employer=employer, **overrides)


def make_suspended_job(employer=None, actor=None, reason="test suspension", **overrides):
    """
    Create a Job in SUSPENDED status via the M7 suspend_job service.

    Rule 10 discipline: seed via service, not direct .save() — this
    ensures suspension_reason and status are both set exactly as
    production suspension works.
    """
    from jobs.services import suspend_job

    if actor is None:
        actor = make_admin()
    if employer is None:
        employer = make_employer()
    overrides.setdefault("status", Job.Status.PUBLISHED)
    job = make_job(employer=employer, **overrides)
    suspend_job(job=job, actor=actor, reason=reason)
    job.refresh_from_db()
    return job


def make_job_category(name=None, slug=None):
    """
    Create a JobCategory with optional explicit name/slug.

    Rule 5: if name is None, generates a unique suffix so parallel calls
    across tests never collide on the unique `name` field. If provided,
    the caller is responsible for uniqueness within a single test method
    (matches make_seeker()/make_employer()'s convention).
    """
    import uuid

    if name is None:
        name = f"TestCat-{uuid.uuid4().hex[:6]}"
    return JobCategory.objects.create(
        name=name,
        slug=slug or "",  # blank triggers Job.Category.save()'s auto-slug from name
        description=f"Test category for {name}",
    )
