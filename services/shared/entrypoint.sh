#!/bin/sh
set -eu

echo "[entrypoint] ${SERVICE_NAME:-service} starting"

# Run migrations with bounded retries. depends_on health already covers the
# normal case, but a restarted database must not leave a service half-started.
attempt=1
until python manage.py migrate --noinput; do
  if [ "$attempt" -ge 15 ]; then
    echo "[entrypoint] migrations failed after ${attempt} attempts" >&2
    exit 1
  fi
  attempt=$((attempt + 1))
  echo "[entrypoint] migrations failed; retrying (${attempt}/15)"
  sleep 2
done

if [ "${SERVICE_NAME:-}" = "event-service" ] && [ "${DEMO_MODE:-false}" = "true" ]; then
  python manage.py seed_demo_screenings
fi

exec gunicorn config.wsgi:application \
  --bind 0.0.0.0:8000 \
  --workers "${GUNICORN_WORKERS:-2}" \
  --threads "${GUNICORN_THREADS:-2}" \
  --timeout "${GUNICORN_TIMEOUT:-60}" \
  --access-logfile - \
  --error-logfile -
