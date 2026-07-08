#!/bin/sh
# Container entrypoint: apply migrations and collect static files before
# starting the process passed as CMD (gunicorn by default). Runs every
# container start, not just the first — both operations are idempotent.
set -e

python manage.py migrate --noinput
python manage.py collectstatic --noinput

exec "$@"
