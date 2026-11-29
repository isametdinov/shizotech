#!/usr/bin/env sh
set -eu

ROOT=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
PYTHON=${PYTHON:-python3}
export DATABASE_ENGINE=sqlite
export PYTHONPATH="$ROOT/services/shared${PYTHONPATH:+:$PYTHONPATH}"
export JWT_SIGNING_KEY=cinemalife-test-only-signing-key
export INTERNAL_SERVICE_TOKEN=cinemalife-test-only-internal-token
export CLIFE_BACKGROUND_THREADS=false
export SERVICE_NAME=cinemalife-tests

for service in identity-service event-service inventory-service booking-service payment-service ticket-service; do
  printf '\n=== %s ===\n' "$service"
  (cd "$ROOT/services/$service" && "$PYTHON" manage.py test --verbosity 2)
done

printf '\nAll six service test suites passed.\n'
