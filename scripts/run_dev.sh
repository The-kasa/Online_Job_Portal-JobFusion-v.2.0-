#!/bin/bash
# ============================================================
# JOB PORTAL - LOCAL DEV RUN SCRIPT
# ============================================================
# Purpose: Start Django dev server, handle port conflicts,
#          seed demo data, display access URLs + credentials
#
# Corrected during M10 viva prep — 3 bugs fixed against the real
# codebase before saving:
#   1. venv path: this project's virtualenv is .venv (dot-prefixed),
#      not venv.
#   2. Job has no approved_at field (only approved_by) — only
#      EmployerProfile tracks approved_at. The original script's
#      Job.objects.get_or_create(..., defaults={'approved_at': ...})
#      would have raised a TypeError.
#   3. Company.size='50-100' isn't a real Company.Size choice (real
#      values: 1-10, 11-50, 51-200, 201-1000, 1000+) — corrected to
#      51-200 (MEDIUM), the closest real choice to the intended
#      "50-100 employees" demo company.
# ============================================================

set -e  # Exit on error (unless explicitly handled)

PROJECT_DIR="$HOME/Desktop/Online_Job_Portal"
PORT=8000
VENV_PATH="$PROJECT_DIR/.venv"

echo "═══════════════════════════════════════════════════════════"
echo "  Job Portal - Local Development Server"
echo "═══════════════════════════════════════════════════════════"
echo ""

# ─────────────────────────────────────────────────────────────
# STEP 1: Navigate to project directory
# ─────────────────────────────────────────────────────────────
echo "→ Step 1: Navigating to project directory..."
cd "$PROJECT_DIR" || {
    echo "✗ ERROR: Project directory not found at $PROJECT_DIR"
    exit 1
}
echo "✓ In: $(pwd)"
echo ""

# ─────────────────────────────────────────────────────────────
# STEP 2: Activate virtual environment
# ─────────────────────────────────────────────────────────────
echo "→ Step 2: Activating virtual environment..."
if [ -f "$VENV_PATH/bin/activate" ]; then
    source "$VENV_PATH/bin/activate"
    echo "✓ Virtual env active: $(which python)"
else
    echo "✗ ERROR: venv not found at $VENV_PATH"
    echo "  Create it first: python3 -m venv .venv"
    exit 1
fi
echo ""

# ─────────────────────────────────────────────────────────────
# STEP 3: Kill any process using port 8000
# ─────────────────────────────────────────────────────────────
echo "→ Step 3: Checking if port $PORT is in use..."

PID=$(lsof -ti :$PORT 2>/dev/null || echo "")

if [ -n "$PID" ]; then
    echo "⚠ Port $PORT is in use by PID: $PID"
    echo "→ Killing process..."
    kill -9 $PID 2>/dev/null || true
    sleep 2

    # Double-check kill succeeded
    PID_CHECK=$(lsof -ti :$PORT 2>/dev/null || echo "")
    if [ -n "$PID_CHECK" ]; then
        echo "✗ ERROR: Could not free port $PORT"
        exit 1
    fi
    echo "✓ Port $PORT freed"
else
    echo "✓ Port $PORT is free"
fi
echo ""

# ─────────────────────────────────────────────────────────────
# STEP 4: Verify Django is installed
# ─────────────────────────────────────────────────────────────
echo "→ Step 4: Verifying Django installation..."
python -c "import django; print(f'✓ Django {django.get_version()}')" || {
    echo "✗ ERROR: Django not installed"
    echo "  Run: pip install -r requirements-dev.txt"
    exit 1
}
echo ""

# ─────────────────────────────────────────────────────────────
# STEP 5: Run system check
# ─────────────────────────────────────────────────────────────
echo "→ Step 5: Running Django system check..."
python manage.py check
echo ""

# ─────────────────────────────────────────────────────────────
# STEP 6: Apply migrations (safe if no pending)
# ─────────────────────────────────────────────────────────────
echo "→ Step 6: Applying migrations..."
python manage.py migrate --no-input
echo ""

# ─────────────────────────────────────────────────────────────
# STEP 7: Seed demo data if database is empty
# ─────────────────────────────────────────────────────────────
echo "→ Step 7: Checking for demo data..."

USER_COUNT=$(python manage.py shell -c "
from accounts.models import User
print(User.objects.count())
" 2>/dev/null | tail -1)

if [ "$USER_COUNT" -lt "3" ]; then
    echo "⚠ Database has less than 3 users. Seeding demo data..."

    python manage.py shell << 'EOF'
from accounts.models import User, JobSeekerProfile, EmployerProfile
from companies.models import Company
from jobs.models import JobCategory, Job
from django.utils import timezone
from datetime import timedelta

# ─── ADMIN ───
if not User.objects.filter(username='admin_demo').exists():
    admin = User.objects.create_user(
        username='admin_demo',
        email='admin@demo.com',
        password='Demo@1234',
        role='admin',
        is_verified=True,
        is_staff=True,
        is_superuser=True,
        first_name='Admin',
        last_name='Demo',
    )
    print(f"✓ Created admin: {admin.username}")

# ─── JOB SEEKER ───
if not User.objects.filter(username='ram_seeker').exists():
    seeker = User.objects.create_user(
        username='ram_seeker',
        email='ram@demo.com',
        password='Demo@1234',
        role='job_seeker',
        first_name='Ram',
        last_name='Sharma',
        is_verified=True,
    )
    print(f"✓ Created seeker: {seeker.username}")

# ─── EMPLOYER ───
if not User.objects.filter(username='techco_hr').exists():
    emp_user = User.objects.create_user(
        username='techco_hr',
        email='hr@techco.com',
        password='Demo@1234',
        role='employer',
        first_name='HR',
        last_name='Manager',
        is_verified=True,
    )
    # Approve employer
    emp_profile = emp_user.employer_profile
    emp_profile.is_approved = True
    emp_profile.approved_at = timezone.now()
    emp_profile.save()
    print(f"✓ Created employer: {emp_user.username}")

    # ─── COMPANY ───
    company, created = Company.objects.get_or_create(
        employer_profile=emp_profile,
        defaults={
            'name': 'Tech Solutions Nepal',
            'slug': 'tech-solutions-nepal',
            'industry': 'Information Technology',
            'size': '51-200',
            'address': 'Kathmandu, Nepal',
            'description': 'Leading IT company in Nepal building innovative software solutions.',
            'website': 'https://techsolutions.com.np',
        }
    )
    if created:
        print(f"✓ Created company: {company.name}")

    # ─── CATEGORY ───
    category, _ = JobCategory.objects.get_or_create(
        slug='software-development',
        defaults={
            'name': 'Software Development',
            'description': 'Software engineering roles',
        }
    )

    # ─── JOBS ───
    admin = User.objects.get(username='admin_demo')
    jobs_data = [
        {
            'title': 'Senior Django Developer',
            'slug': 'senior-django-developer',
            'description': 'Build scalable web applications using Django, PostgreSQL, and REST APIs. Lead a team of junior developers.',
            'job_type': 'full_time',
            'salary_min': 80000,
            'salary_max': 120000,
            'experience_level': 'senior',
            'location': 'Kathmandu',
            'is_remote': False,
            'benefits': 'Health insurance, flexible hours, learning budget',
        },
        {
            'title': 'React Frontend Developer',
            'slug': 'react-frontend-developer',
            'description': 'Build modern user interfaces with React, TypeScript, and TailwindCSS.',
            'job_type': 'full_time',
            'salary_min': 60000,
            'salary_max': 100000,
            'experience_level': 'mid',
            'location': 'Kathmandu',
            'is_remote': True,
            'benefits': 'Remote work, health insurance',
        },
        {
            'title': 'DevOps Engineer',
            'slug': 'devops-engineer',
            'description': 'Manage AWS infrastructure, CI/CD pipelines, and containerized deployments.',
            'job_type': 'full_time',
            'salary_min': 90000,
            'salary_max': 140000,
            'experience_level': 'senior',
            'location': 'Kathmandu',
            'is_remote': True,
            'benefits': 'Remote, health insurance, gadget allowance',
        },
    ]

    for job_data in jobs_data:
        job, created = Job.objects.get_or_create(
            slug=job_data['slug'],
            defaults={
                **job_data,
                'company': company,
                'category': category,
                'deadline': timezone.now().date() + timedelta(days=30),
                'status': 'published',
                'approved_by': admin,
            }
        )
        if created:
            print(f"✓ Created job: {job.title}")

print("")
print("═══════════════════════════════════════════════")
print("  Demo data ready")
print("═══════════════════════════════════════════════")
EOF

    echo ""
else
    echo "✓ Database has $USER_COUNT users (skipping seed)"
fi
echo ""

# ─────────────────────────────────────────────────────────────
# STEP 8: Display access information
# ─────────────────────────────────────────────────────────────
clear
cat << 'BANNER'
═══════════════════════════════════════════════════════════════

   🚀  JOB PORTAL - DEV SERVER STARTING

═══════════════════════════════════════════════════════════════

📍 ACCESS URLS:

   Homepage:       http://localhost:8000/
   Jobs:           http://localhost:8000/jobs/
   Login:          http://localhost:8000/accounts/login/
   Register:       http://localhost:8000/accounts/register/
   Dashboard:      http://localhost:8000/dashboard/
   Notifications:  http://localhost:8000/notifications/
   Django Admin:   http://localhost:8000/admin/

───────────────────────────────────────────────────────────────

🔑 LOGIN CREDENTIALS:

   ┌────────────────────────────────────────────────┐
   │  ADMIN                                         │
   │    Username:  admin_demo                       │
   │    Password:  Demo@1234                        │
   ├────────────────────────────────────────────────┤
   │  JOB SEEKER                                    │
   │    Username:  ram_seeker                       │
   │    Password:  Demo@1234                        │
   ├────────────────────────────────────────────────┤
   │  EMPLOYER (Pre-approved)                       │
   │    Username:  techco_hr                        │
   │    Password:  Demo@1234                        │
   └────────────────────────────────────────────────┘

───────────────────────────────────────────────────────────────

🎯 ADMIN-ONLY URLS (login as admin_demo first):

   Admin Dashboard:  http://localhost:8000/dashboard/admin/
   Audit Log:        http://localhost:8000/dashboard/admin/audit-log/
   User Management:  http://localhost:8000/dashboard/admin/users/
   Reports:          http://localhost:8000/dashboard/admin/reports/user-growth/
   CSV Download:     http://localhost:8000/dashboard/admin/reports/user-growth/?format=csv

───────────────────────────────────────────────────────────────

📧 EMAIL NOTIFICATIONS:

   Emails print to THIS terminal (console backend).
   Watch for verification links, notification emails, etc.

───────────────────────────────────────────────────────────────

⚠️  RATE LIMITING (django-axes) IS ACTIVE:

   5 failed logins = 1 hour lockout (per username + IP)
   To reset: python manage.py axes_reset

───────────────────────────────────────────────────────────────

⏹  STOP SERVER:  Press Ctrl+C

═══════════════════════════════════════════════════════════════
BANNER

echo ""
sleep 3

# ─────────────────────────────────────────────────────────────
# STEP 9: Start Django development server
# ─────────────────────────────────────────────────────────────
echo "→ Starting Django development server..."
echo ""
python manage.py runserver 0.0.0.0:$PORT
