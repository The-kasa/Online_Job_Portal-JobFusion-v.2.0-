# Online Job Portal — production image.
# Built for jobportal.settings.prod (PostgreSQL + gunicorn); see docs/deployment_guide.md.

FROM python:3.12-slim

# libmagic1: system dependency for python-magic (SEC-06 upload content-type sniffing).
# libpq-dev + gcc: needed to build psycopg's C extension during pip install.
RUN apt-get update && apt-get install -y --no-install-recommends \
    libmagic1 \
    libpq-dev \
    gcc \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Copy only the requirements files first so this layer is cached across
# rebuilds that don't touch dependencies.
COPY requirements.txt requirements-prod.txt ./
RUN pip install --no-cache-dir -r requirements-prod.txt

COPY . .

# Run as a non-root user inside the container.
RUN useradd --create-home --shell /bin/bash jobportal \
    && chown -R jobportal:jobportal /app
USER jobportal

ENV DJANGO_SETTINGS_MODULE=jobportal.settings.prod \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

EXPOSE 8000

# collectstatic + migrate run at container start (deploy/entrypoint.sh), not
# at build time — they need the real DATABASE_URL/.env values, which only
# exist at runtime.
ENTRYPOINT ["deploy/entrypoint.sh"]
CMD ["gunicorn", "jobportal.wsgi:application", "--bind", "0.0.0.0:8000", "--workers", "3"]
