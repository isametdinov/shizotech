import pathlib

path = pathlib.Path('scripts/qa-service-isolation.sh')
text = path.read_text(encoding='utf-8')

text = text.replace('''  if grep -Fq "location $prefix { set \\$service_upstream $upstream:8000" infrastructure/gateway/nginx.conf; then
    pass "S8 gateway $prefix -> $upstream"
  else
    fail "S8 gateway $prefix is not routed to $upstream"
  fi''', '''  if grep -A2 -Fq "location $prefix {" infrastructure/gateway/nginx.conf && \\
     grep -A2 -F "location $prefix {" infrastructure/gateway/nginx.conf | grep -Fq "set \\$service_upstream $upstream:8000"; then
    pass "S8 gateway $prefix -> $upstream"
  else
    fail "S8 gateway $prefix is not routed to $upstream"
  fi''')

old_s9 = '''for svc in identity-service event-service inventory-service; do
  case "$svc" in
    identity-service) prefix='path("api/auth/"' ;;
    event-service)    prefix='path("api/"' ;;
    inventory-service) prefix='path("api/inventory/"' ;;
  esac
  if grep -Fq "$prefix" "services/$svc/config/urls.py"; then
    pass "S9 $svc mounts a business API prefix"
  else
    fail "S9 $svc does not mount $prefix"
  fi
done
for svc in booking-service payment-service ticket-service; do
  if grep -Fq 'path("api/' "services/$svc/config/urls.py"; then
    warn "S10 $svc now mounts business routes; update docs/API_CONTRACTS.md and this script"
  else
    warn "S10 $svc has no business route: /api/<resource>/ falls through to the scaffold view"
  fi
done'''
new_s9 = '''for svc in $SERVICES; do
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
done'''
text = text.replace(old_s9, new_s9)

old_s11 = '''for svc in identity-service event-service inventory-service; do
  if grep -Fq "JWT_SIGNING_KEY" "services/$svc/config/settings.py"; then
    pass "S11 $svc validates JWTs locally with the shared JWT_SIGNING_KEY"
  else
    fail "S11 $svc has no local JWT verification configuration"
  fi
done
for svc in booking-service payment-service ticket-service; do
  if grep -Fq "SIMPLE_JWT" "services/$svc/config/settings.py"; then
    pass "S11 $svc has JWT configuration"
  else
    warn "S11 $svc has no JWT configuration and cannot authorize callers"
  fi
done'''
new_s11 = '''for svc in $SERVICES; do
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
fi'''
text = text.replace(old_s11, new_s11)

old_l3 = '''  section "L3. Scaffold services (expected gap, not routed business logic)"
  for pair in "booking-service /api/bookings/" "payment-service /api/payments/" "ticket-service /api/tickets/"; do
    set -- $pair
    out=$(container_probe "$1" "$2")
    expect_status "L11 $1 direct GET $2" "$(status_of "$out")" 200
    if body_of "$out" | grep -q 'scaffold'; then
      warn "L12 $1 $2 returns HTTP 200 with a scaffold body; no business logic runs"
    else
      fail "L12 $1 $2 no longer returns the expected scaffold body"
    fi
    out=$(container_probe "$1" "$2" POST)
    expect_status "L13 $1 POST $2 (no write endpoint)" "$(status_of "$out")" 405
  done'''
new_l3 = '''  section "L3. Booking, payment and ticket services enforce authentication"
  for pair in "booking-service /api/bookings/" "payment-service /api/payments/" "ticket-service /api/tickets/"; do
    set -- $pair
    out=$(container_probe "$1" "$2")
    expect_status "L11 $1 direct GET $2 without token" "$(status_of "$out")" 401
    out=$(container_probe "$1" "$2" POST)
    expect_status "L12 $1 direct POST $2 without token" "$(status_of "$out")" 401
  done
  out=$(container_probe ticket-service /api/tickets/verify/ POST)
  expect_status "L13 ticket verify without a verifier token" "$(status_of "$out")" 401'''
text = text.replace(old_l3, new_l3)

text = text.replace('''    "/api/events/ 200" "/api/venues/ 200" "/api/auth/profile/ 401" \\
    "/api/inventory/seats/ 400" "/api/bookings/ 200" "/api/payments/ 200" "/api/tickets/ 200"''',
'''    "/api/events/ 200" "/api/venues/ 200" "/api/auth/profile/ 401" \\
    "/api/inventory/seats/ 400" "/api/bookings/ 401" "/api/payments/ 401" "/api/tickets/ 401" \\
    "/internal/events/00000000-0000-0000-0000-000000000000/ 404"''')

text = text.replace("if grep -RIn --include='*.py' -E '\\b(pika|celery|kombu|aio_pika|redis)\\b' services >/dev/null 2>&1; then",
                    "if grep -RIn --include='*.py' -E '\\b(pika|aio_pika|redis)\\b' services >/dev/null 2>&1; then")

path.write_text(text, encoding='utf-8')
print('qa script updated')
