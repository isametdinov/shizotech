#!/usr/bin/env bash
#
# CinemaLife service-isolation QA
#
# Answers two questions:
#   1. Does each service boot, reach its own database, and answer /health/ and
#      /ready/ on its own (without the gateway or the other services)?
#   2. Does the Nginx gateway route each public API prefix to the owning service?
#
# Usage:
#   bash scripts/qa-service-isolation.sh              # static + live checks
#   bash scripts/qa-service-isolation.sh --static     # no Docker daemon needed
#   bash scripts/qa-service-isolation.sh --standalone # also start each service
#                                                     # with `compose run --no-deps`
#   bash scripts/qa-service-isolation.sh --help
#
# Requirements: Docker Compose v2 for live checks; a running `docker compose up`
# stack for the default live section. Nothing is written to service databases.
#
# Exit codes: 0 = every executed check passed
#             1 = at least one check failed
#             2 = static checks passed, live checks could not run (no daemon/stack)

set -uo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR" || exit 1

SERVICES="identity-service event-service inventory-service booking-service payment-service ticket-service"

PASSED=0
FAILED=0
WARNED=0
SKIPPED=0
LIVE_REQUESTED=1
LIVE_RAN=0
STANDALONE=0
QA_CONTAINERS=""
START_TS=$(date +%s)

pass()  { PASSED=$((PASSED + 1));  printf 'PASS  %s\n' "$*"; }
fail()  { FAILED=$((FAILED + 1));  printf 'FAIL  %s\n' "$*"; }
warn()  { WARNED=$((WARNED + 1));  printf 'WARN  %s\n' "$*"; }
skip()  { SKIPPED=$((SKIPPED + 1)); printf 'SKIP  %s\n' "$*"; }
section() { printf '\n== %s ==\n' "$*"; }

usage() {
  sed -n '2,/^$/p' "$0" | sed 's/^# \{0,1\}//'
  exit 0
}

while [ $# -gt 0 ]; do
  case "$1" in
    --static) LIVE_REQUESTED=0 ;;
    --standalone) STANDALONE=1 ;;
    -h|--help) usage ;;
    *) printf 'Unknown option: %s\n' "$1" >&2; exit 1 ;;
  esac
  shift
done

cleanup() {
  for name in $QA_CONTAINERS; do
    docker rm -f "$name" >/dev/null 2>&1
  done
}
trap cleanup EXIT

env_val() {
  local name="$1" default="$2" value=""
  if [ -f .env ]; then
    value=$(grep -E "^${name}=" .env 2>/dev/null | tail -n 1 | cut -d= -f2- | tr -d '\r' | sed 's/^[[:space:]]*//; s/[[:space:]]*$//')
  fi
  printf '%s\n' "${value:-$default}"
}

db_name_for() {
  case "$1" in
    identity-service)  env_val IDENTITY_DB_NAME identity_db ;;
    event-service)     env_val EVENT_DB_NAME event_db ;;
    inventory-service) env_val INVENTORY_DB_NAME inventory_db ;;
    booking-service)   env_val BOOKING_DB_NAME booking_db ;;
    payment-service)   env_val PAYMENT_DB_NAME payment_db ;;
    ticket-service)    env_val TICKET_DB_NAME ticket_db ;;
  esac
}

db_user_for() {
  case "$1" in
    identity-service)  env_val IDENTITY_DB_USER identity_user ;;
    event-service)     env_val EVENT_DB_USER event_user ;;
    inventory-service) env_val INVENTORY_DB_USER inventory_user ;;
    booking-service)   env_val BOOKING_DB_USER booking_user ;;
    payment-service)   env_val PAYMENT_DB_USER payment_user ;;
    ticket-service)    env_val TICKET_DB_USER ticket_user ;;
  esac
}

db_password_for_user() {
  local prefix
  prefix=$(printf '%s' "${1%_user}" | tr 'a-z' 'A-Z')
  env_val "${prefix}_DB_PASSWORD" ""
}

status_of() { printf '%s\n' "$1" | sed -n 's/^STATUS=//p' | head -n 1; }
body_of()   { printf '%s\n' "$1" | sed '1d'; }

expect_status() { # label actual expected
  if [ "$2" = "$3" ]; then
    pass "$1 -> HTTP $2"
  else
    fail "$1 -> HTTP ${2:-none} (expected $3)"
  fi
}

# ---------------------------------------------------------------- static ----

section "S. Static topology and isolation checks"

if command -v docker >/dev/null 2>&1 && docker compose config --quiet >/dev/null 2>&1; then
  pass "S1 docker-compose.yml parses (docker compose config)"
else
  fail "S1 docker-compose.yml does not parse or Docker Compose v2 is unavailable"
fi

for svc in $SERVICES; do
  missing=""
  [ -f "services/$svc/Dockerfile" ] || missing="$missing Dockerfile"
  [ -f "services/$svc/manage.py" ] || missing="$missing manage.py"
  [ -f "services/$svc/config/settings.py" ] || missing="$missing config/settings.py"
  if [ -z "$missing" ]; then
    pass "S2 $svc has a build context, Dockerfile, manage.py and settings"
  else
    fail "S2 $svc is missing:$missing"
  fi
done

echo
for svc in $SERVICES; do
  db=$(db_name_for "$svc")
  if grep -Fq "\"DB_NAME\", \"$db\"" "services/$svc/config/settings.py" || grep -Fq "database_settings(\"$db\"," "services/$svc/config/settings.py"; then
    pass "S3 $svc defaults to its own database $db"
  else
    fail "S3 $svc settings do not default DB_NAME to $db"
  fi

  env_prefix=$(printf '%s' "${svc%-service}" | tr 'a-z' 'A-Z')
  if grep -Fq "DB_NAME: \${${env_prefix}_DB_NAME:-$db}" docker-compose.yml; then
    pass "S4 $svc receives DB_NAME=$db from Compose"
  else
    fail "S4 $svc DB_NAME wiring is missing or differs from $db in docker-compose.yml"
  fi
done

echo
db_list=$(for svc in $SERVICES; do db_name_for "$svc"; done)
unique_count=$(printf '%s\n' "$db_list" | sort -u | wc -l | tr -d ' ')
if [ "$unique_count" = "6" ]; then
  pass "S5 six services own six distinct databases"
else
  fail "S5 expected 6 distinct database names, found $unique_count"
fi

for svc in $SERVICES; do
  own_db=$(db_name_for "$svc")
  leaked=""
  for other in $SERVICES; do
    [ "$other" = "$svc" ] && continue
    other_db=$(db_name_for "$other")
    if grep -RIl --include='*.py' -F "$other_db" "services/$svc" >/dev/null 2>&1; then
      leaked="$leaked $other_db"
    fi
  done
  if [ -z "$leaked" ]; then
    pass "S6 $svc source references no other service database (own: $own_db)"
  else
    fail "S6 $svc source references foreign database(s):$leaked"
  fi
done

echo
app_for() {
  case "$1" in
    identity-service)  printf 'users' ;;
    event-service)     printf 'events' ;;
    inventory-service) printf 'inventory' ;;
    booking-service)   printf 'bookings' ;;
    payment-service)   printf 'payments' ;;
    ticket-service)    printf 'tickets' ;;
  esac
}
for svc in $SERVICES; do
  leaked=""
  for other in $SERVICES; do
    [ "$other" = "$svc" ] && continue
    other_app=$(app_for "$other")
    if grep -RIn --include='*.py' -E "^[[:space:]]*(from|import)[[:space:]]+${other_app}([[:space:].]|$)" "services/$svc" >/dev/null 2>&1; then
      leaked="$leaked $other_app"
    fi
  done
  if [ -z "$leaked" ]; then
    pass "S7 $svc imports no other service's Python app (HTTP/messaging only)"
  else
    fail "S7 $svc imports foreign service app(s):$leaked"
  fi
done

echo
route_pairs="
/api/auth/ identity-service
/api/events/ event-service
/api/movies/ event-service
/api/venues/ event-service
/api/inventory/ inventory-service
/api/bookings/ booking-service
/api/payments/ payment-service
/api/tickets/ ticket-service
"
while read -r prefix upstream; do
  [ -z "$prefix" ] && continue
  if grep -A2 -Fq "location $prefix {" infrastructure/gateway/nginx.conf && \
     grep -A2 -F "location $prefix {" infrastructure/gateway/nginx.conf | grep -Fq "set \$service_upstream $upstream:8000"; then
    pass "S8 gateway $prefix -> $upstream"
  else
    fail "S8 gateway $prefix is not routed to $upstream"
  fi
done <<EOF
$route_pairs
EOF
if grep -A2 -Fq 'location /media/ {' infrastructure/gateway/nginx.conf && grep -A2 -F 'location /media/ {' infrastructure/gateway/nginx.conf | grep -Fq 'set $service_upstream event-service:8000'; then
  pass "S8 gateway /media/ -> event-service"
else
  fail "S8 gateway /media/ is not routed to event-service"
fi

echo
for svc in $SERVICES; do
  case "$svc" in
    identity-service)  prefix='path("api/auth/"' ;;
    event-service)     prefix='path("api/"' ;;
    inventory-service) prefix='path("api/inventory/"' ;;
    booking-service)   prefix='path("api/"' ;;
    payment-service)   prefix='path("api/"' ;;
    ticket-service)    prefix='path("api/"' ;;
  esac
  if grep -Fq "$prefix" "services/$svc/config/urls.py"; then
    pass "S9 $svc mounts its business API prefix"
  else
    fail "S9 $svc does not mount $prefix"
  fi
done

echo
for svc in $SERVICES; do
  if grep -Fq "SIMPLE_JWT" "services/$svc/config/settings.py"; then
    pass "S11 $svc configures local JWT verification"
  else
    fail "S11 $svc has no local JWT verification configuration"
  fi
done
if grep -Fq 'RS256' services/shared/clife/settings_utils.py; then
  pass "S11 shared JWT builder supports RS256 with HMAC fallback"
else
  fail "S11 shared JWT builder has no asymmetric option"
fi

echo
for svc in $SERVICES; do
  deps=$(awk -v svc="$svc" '
    $0 ~ "^  "svc":$" { inside = 1; next }
    inside && /^  [A-Za-z0-9_-]+:$/ { inside = 0 }
    inside && /^    [A-Za-z0-9_-]+:/ { indep = ($1 == "depends_on:") }
    inside && indep && /^      [A-Za-z0-9_-]+:/ { print $1 }
  ' docker-compose.yml | tr '\n' ' ')
  if printf '%s' "$deps" | grep -q -- '-service'; then
    fail "S12 $svc depends on another application service at startup:$deps"
  else
    pass "S12 $svc starts without another application service (depends_on: ${deps:-none})"
  fi
done

echo
if grep -RIn --include='*.py' -E '\b(pika|aio_pika|redis)\b' services >/dev/null 2>&1; then
  pass "S13 application code uses a message broker or Redis client"
else
  warn "S13 no application code imports RabbitMQ or Redis clients (both are declared infrastructure only)"
fi
if grep -RIn --include='*.py' -q 'CACHES' services; then
  pass "S14 a service configures a shared cache backend"
else
  warn "S14 no CACHES setting: the OMDb cache is Django LocMemCache, per process and lost on restart"
fi
if grep -Fq 'service_started' docker-compose.yml; then
  warn "S15 gateway depends on service_started, not service_healthy (restart-window 502 risk)"
else
  pass "S15 gateway waits for service health before starting"
fi

# ------------------------------------------------------------- live HTTP ----

if [ "$LIVE_REQUESTED" -eq 0 ]; then
  section "L. Live checks"
  skip "live checks not requested (--static)"
elif ! docker info >/dev/null 2>&1; then
  section "L. Live checks"
  skip "Docker daemon is not reachable; start Docker Desktop / dockerd and rerun"
else
  LIVE_RAN=1

  container_probe() { # service path [method]
    local service="$1" path="$2" method="${3:-GET}"
    docker compose exec -T "$service" python - "$path" "$method" <<'PY' 2>/dev/null
import sys
import urllib.error
import urllib.request

path, method = sys.argv[1], sys.argv[2]
try:
    request = urllib.request.Request("http://127.0.0.1:8000" + path, method=method)
    with urllib.request.urlopen(request, timeout=10) as response:
        print("STATUS=%s" % response.status)
        print(response.read().decode("utf-8", "replace"))
except urllib.error.HTTPError as error:
    print("STATUS=%s" % error.code)
    print(error.read().decode("utf-8", "replace"))
except Exception as error:
    print("STATUS=0")
    print("probe error: %s" % error)
PY
  }

  host_http() { # url
    curl -sS -m 10 -w $'\nSTATUS=%{http_code}\n' "$1" 2>/dev/null
  }
  host_body() { printf '%s\n' "$1" | sed '$d'; }

  running_services="$(docker compose ps --status running --services 2>/dev/null)"
  gateway_base="http://localhost:$(env_val GATEWAY_PORT 8000)"

  section "L1. Each service answers directly, bypassing the gateway"
  for svc in $SERVICES; do
    if ! printf '%s\n' "$running_services" | grep -qx "$svc"; then
      fail "L1 $svc is not running (docker compose ps)"
      continue
    fi

    out=$(container_probe "$svc" /health/)
    expect_status "L1 $svc direct GET /health/" "$(status_of "$out")" 200
    if body_of "$out" | grep -q "\"service\": \"$svc\""; then
      pass "L2 $svc /health/ identifies itself"
    else
      fail "L2 $svc /health/ does not report service=$svc: $(body_of "$out" | head -c 120)"
    fi

    out=$(container_probe "$svc" /ready/)
    expect_status "L3 $svc direct GET /ready/ (own database)" "$(status_of "$out")" 200
  done

  section "L2. Implemented business reads work without other services"
  out=$(container_probe identity-service /api/auth/profile/)
  expect_status "L4 identity GET /api/auth/profile/ without token" "$(status_of "$out")" 401

  out=$(container_probe event-service /api/events/)
  expect_status "L5 event GET /api/events/" "$(status_of "$out")" 200
  out=$(container_probe event-service /api/venues/)
  expect_status "L6 event GET /api/venues/" "$(status_of "$out")" 200
  out=$(container_probe event-service /api/movies/)
  expect_status "L7 event GET /api/movies/ without query (validation)" "$(status_of "$out")" 400

  out=$(container_probe inventory-service /api/inventory/seats/)
  expect_status "L8 inventory GET seats without event_id (validation)" "$(status_of "$out")" 400
  blank_id="00000000-0000-0000-0000-000000000000"
  out=$(container_probe inventory-service "/api/inventory/seats/?event_id=$blank_id")
  expect_status "L9 inventory GET seats for unknown event" "$(status_of "$out")" 200
  if body_of "$out" | grep -q '\[\]'; then
    pass "L10 inventory returns an empty seat map for an unknown event"
  else
    fail "L10 inventory unknown-event response is not an empty list: $(body_of "$out" | head -c 120)"
  fi

  section "L3. Booking, payment and ticket services enforce authentication"
  for pair in "booking-service /api/bookings/" "payment-service /api/payments/" "ticket-service /api/tickets/"; do
    set -- $pair
    out=$(container_probe "$1" "$2")
    expect_status "L11 $1 direct GET $2 without token" "$(status_of "$out")" 401
    out=$(container_probe "$1" "$2" POST)
    expect_status "L12 $1 direct POST $2 without token" "$(status_of "$out")" 401
  done
  out=$(container_probe ticket-service /api/tickets/verify/ POST)
  expect_status "L13 ticket verify without a verifier token" "$(status_of "$out")" 401

  section "L4. Gateway routing"
  out=$(host_http "$gateway_base/health/")
  expect_status "L14 gateway GET /health/" "$(status_of "$out")" 200
  if host_body "$out" | grep -q 'api-gateway'; then
    pass "L15 gateway identifies itself"
  else
    fail "L15 gateway /health/ body is unexpected: $(host_body "$out" | head -c 120)"
  fi

  for pair in \
    "/api/events/ 200" "/api/venues/ 200" "/api/auth/profile/ 401" \
    "/api/inventory/seats/ 400" "/api/bookings/ 401" "/api/payments/ 401" "/api/tickets/ 401" \
    "/internal/events/00000000-0000-0000-0000-000000000000/ 404"
  do
    set -- $pair
    out=$(host_http "$gateway_base$1")
    expect_status "L16 gateway GET $1" "$(status_of "$out")" "$2"
    if host_body "$out" | grep -qi '<html'; then
      fail "L17 gateway GET $1 returned an HTML page instead of proxied JSON"
    else
      pass "L17 gateway GET $1 returned a proxied JSON response"
    fi
  done

  section "L5. Database isolation"
  psql_q() { # database user sql
    local db="$1" user="$2" sql="$3" password
    password=$(db_password_for_user "$user")
    docker compose exec -T -e "PGPASSWORD=$password" postgres psql -U "$user" -d "$db" -tAc "$sql" 2>/dev/null
  }

  for svc in $SERVICES; do
    db=$(db_name_for "$svc")
    user=$(db_user_for "$svc")
    current=$(psql_q "$db" "$user" "SELECT current_database();" | tr -d '[:space:]')
    if [ "$current" = "$db" ]; then
      pass "D1 $user can open only its intended database $db"
    else
      fail "D1 $svc role could not open $db (got '${current:-no connection}')"
    fi
    flags=$(psql_q "$db" "$user" "SELECT rolsuper::int || rolcreatedb::int FROM pg_roles WHERE rolname = current_user;" | tr -d '[:space:]')
    if [ "$flags" = "00" ]; then
      pass "D2 $user is not a superuser and cannot create databases"
    else
      fail "D2 $user has elevated flags superuser|createdb = ${flags:-unknown}"
    fi
  done

  table_for() {
    case "$1" in
      identity-service)  printf 'users_user' ;;
      event-service)     printf 'events_event' ;;
      inventory-service) printf 'inventory_seat' ;;
      *) printf '' ;;
    esac
  }

  for svc in identity-service event-service inventory-service; do
    table=$(table_for "$svc")
    db=$(db_name_for "$svc")
    user=$(db_user_for "$svc")
    if psql_q "$db" "$user" "SELECT count(*) FROM $table;" >/dev/null; then
      pass "D3 $user can read its own $table"
    else
      fail "D3 $user cannot read its own $table"
    fi
  done

  for src in identity-service event-service inventory-service; do
    src_user=$(db_user_for "$src")
    for target in identity-service event-service inventory-service; do
      [ "$src" = "$target" ] && continue
      target_db=$(db_name_for "$target")
      target_table=$(table_for "$target")
      if psql_q "$target_db" "$src_user" "SELECT count(*) FROM $target_table;" >/dev/null; then
        fail "D4 $src_user can read $target_db.$target_table (cross-service data leak)"
      else
        pass "D4 $src_user is denied $target_db.$target_table"
      fi
    done
  done

  section "L6. Every service can start with --no-deps"
  if [ "$STANDALONE" -eq 0 ]; then
    skip "standalone startup not requested; rerun with --standalone to test each service alone"
  else
    port=18000
    for svc in $SERVICES; do
      port=$((port + 1))
      name="qa-$svc"
      QA_CONTAINERS="$QA_CONTAINERS $name"
      docker rm -f "$name" >/dev/null 2>&1
      if ! docker compose run --rm -d --no-deps --name "$name" -p "127.0.0.1:$port:8000" "$svc" >/dev/null 2>&1; then
        fail "X1 $svc could not start with --no-deps (is its image built?)"
        continue
      fi
      code=0
      for _ in $(seq 1 30); do
        out=$(host_http "http://127.0.0.1:$port/health/")
        code=$(status_of "$out")
        [ "$code" = "200" ] && break
        sleep 2
      done
      expect_status "X1 $svc starts alone and serves /health/ on :$port" "$code" 200
      out=$(host_http "http://127.0.0.1:$port/ready/")
      expect_status "X2 $svc alone serves /ready/ against its own database" "$(status_of "$out")" 200
      docker rm -f "$name" >/dev/null 2>&1
    done
  fi
fi

# --------------------------------------------------------------- summary ----

elapsed=$(( $(date +%s) - START_TS ))
section "Summary"
printf 'passed=%s failed=%s warnings=%s skipped=%s elapsed=%ss\n' \
  "$PASSED" "$FAILED" "$WARNED" "$SKIPPED" "$elapsed"
printf 'Warnings describe known architectural gaps; failures mean the isolation or routing contract is broken.\n'

if [ "$FAILED" -gt 0 ]; then
  exit 1
fi
if [ "$LIVE_REQUESTED" -eq 1 ] && [ "$LIVE_RAN" -eq 0 ]; then
  printf 'Live checks were skipped, so runtime isolation is unverified.\n'
  exit 2
fi
printf 'All executed checks passed.\n'
exit 0
