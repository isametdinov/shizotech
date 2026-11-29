# Service isolation report

**Date:** 2026-11-29
**Scope:** all six Django services, Nginx gateway, Compose wiring, PostgreSQL roles, RabbitMQ/Redis usage, frontend call surface.
**Evidence:** full source review of every service, `docker-compose.yml`, `infrastructure/gateway/nginx.conf`, `infrastructure/postgres/init-databases.sh`, and the frontend API client. `bash scripts/qa-service-isolation.sh --static` was executed: **53 passed, 0 failed, 9 warnings**. Live HTTP/DB checks were **not executed** because the Docker daemon was unreachable in this session (see [Limitations](#9-limitations-of-this-report)).

Companion runnable test: [`scripts/qa-service-isolation.sh`](../scripts/qa-service-isolation.sh)

---

## 1. Verdict: is this a multiservice system?

**Structurally yes. Functionally only partly.**

The project is a real multiservice deployment: six independently buildable Django containers, six separate PostgreSQL databases and roles, one Nginx gateway, and shared-nothing data ownership. No service imports another service's models, calls another service's HTTP API, or opens another service's database. That is verified statically (checks S3–S7, S12).

But it is **not yet a working multiservice business flow**:

| Level | Verdict | Why |
| --- | --- | --- |
| Deployment topology | Multiservice | 6 images, 6 containers, 1 gateway, separate DB roles |
| Data ownership | Multiservice | Each service owns one database; no cross-database foreign keys |
| Runtime communication | Monolithic-in-practice | Zero service-to-service HTTP calls; no message publisher/consumer code |
| Business flow | Single-service modules only | Identity, Event, Inventory work alone; Booking, Payment, Ticket are empty scaffolds |
| Checkout | Frontend-only demo | Bookings, seats and "payments" live in browser `localStorage`; no backend reservation or charge |

In one sentence: **six independent services that work side by side, but only three of them do business, and none of them talk to each other.**

---

## 2. Topology

```mermaid
flowchart LR
  Browser[React frontend :5173] --> Gateway[Nginx gateway :8000]
  Gateway --> Identity[identity-service :8000]
  Gateway --> Event[event-service :8000]
  Gateway --> Inventory[inventory-service :8000]
  Gateway --> Booking[booking-service :8000]
  Gateway --> Payment[payment-service :8000]
  Gateway --> Ticket[ticket-service :8000]
  Identity --> DB1[(identity_db)]
  Event --> DB2[(event_db)]
  Inventory --> DB3[(inventory_db)]
  Booking --> DB4[(booking_db)]
  Payment --> DB5[(payment_db)]
  Ticket --> DB6[(ticket_db)]
  Event -.-> OMDb[(OMDb API)]
  Rabbit[(RabbitMQ :15672)] -. declared, unused .- Identity
  Redis[(Redis :6379)] -. declared, unused .- Inventory
```

Only four ports are published to the host: gateway `8000`, frontend `5173`, PostgreSQL `5432`, RabbitMQ management `15672`. **The six service ports are not published**, so "does service X work on its own?" cannot be answered with `curl localhost:<service>`; it must be tested from inside the container (`docker compose exec`) or by starting the service with a temporary published port. The QA script does both.

| Service | Owns | Database / role | Container port | Implemented business API |
| --- | --- | --- | --- | --- |
| identity-service | users, roles, tokens | `identity_db` / `identity_user` | 8000 | yes |
| event-service | venues, events, OMDb proxy, poster media | `event_db` / `event_user` | 8000 | yes |
| inventory-service | seats | `inventory_db` / `inventory_user` | 8000 | yes |
| booking-service | (no models) | `booking_db` / `booking_user` | 8000 | no |
| payment-service | (no models) | `payment_db` / `payment_user` | 8000 | no |
| ticket-service | (no models) | `ticket_db` / `ticket_user` | 8000 | no |

Every Dockerfile is the same shape: `python:3.12-slim`, `pip install -r requirements.txt`, then `python manage.py migrate --noinput && python manage.py runserver 0.0.0.0:8000`. So each service runs its own migrations against its own database at container start, using the Django **development server**.

---

## 3. How each service works

### 3.1 Identity service — implemented

- **Data:** custom `User` (UUID primary key, unique email, `role` = `CUSTOMER` / `ADMIN` / `TICKET_VERIFIER`), plus SimpleJWT blacklist tables.
- **Endpoints:**
  - `POST /api/auth/register/` — public; password minimum 10 characters.
  - `POST /api/auth/login/` — public; returns access + refresh JWT; access token embeds the `role` claim.
  - `POST /api/auth/refresh/` — public; rotates and blacklists the old refresh token.
  - `POST /api/auth/logout/` — authenticated; blacklists the submitted refresh token, returns `205`.
  - `GET|PATCH /api/auth/profile/` — authenticated; `username` and `role` are read-only.
- **Token policy:** 15-minute access token, 1-day refresh token, rotation with blacklist after rotation.
- **External dependencies:** its own database only.
- **Notes:** no email verification, no password reset, no admin-creation endpoint (an admin is promoted with a Django shell command per `docs/PROJECT_START.md`).

### 3.2 Event service — implemented

- **Data:** `Venue` (UUID, name, address, description) and `Event` (UUID, title, description, date, time, image, optional poster file, `venue` FK, decimal base price, status `DRAFT`/`PUBLISHED`/`CANCELLED`, category).
- **Endpoints:**
  - `GET|POST /api/events/`, `GET|PATCH|PUT|DELETE /api/events/{uuid}/` — public reads, `ADMIN` writes.
  - `GET|POST /api/venues/`, `GET|PATCH|PUT|DELETE /api/venues/{uuid}/` — public reads, `ADMIN` writes.
  - `GET /api/movies/featured/` — 20 curated IMDb IDs fetched from OMDb in parallel, cached 6 hours.
  - `GET /api/movies/search/?query=` and `GET /api/movies/?query=` — OMDb title search.
  - `GET /api/movies/{imdb_id}/` — OMDb detail with full plot.
  - `GET /media/...` — uploaded posters served through the gateway.
- **Authorization:** reads anonymous; writes require a valid JWT whose `role` claim is `ADMIN`. The token is verified locally with the shared `JWT_SIGNING_KEY`; identity-service is never called.
- **External dependency:** OMDb over HTTPS (`OMDB_API_KEY`). Only the backend holds the key.
- **Notes:** public listing filters `status=PUBLISHED` but does **not** filter out past dates. Poster uploads are validated by size/extension/magic bytes and stored on the `event_media` volume.

### 3.3 Inventory service — implemented

- **Data:** `Seat` (UUID, `event_id` UUID **without** a database FK, section, row, seat number, status `AVAILABLE`/`UNAVAILABLE`), unique `(event_id, section, seat_number)`.
- **Endpoints:**
  - `GET /api/inventory/seats/?event_id=<uuid>` — required query parameter; missing → `400`.
  - `POST /api/inventory/seats/`, `PATCH|DELETE /api/inventory/seats/{uuid}/` — `ADMIN` only.
  - `POST /api/inventory/seats/generate-layout/` — body `{event_id, section, rows}`; rows 1–6, 10 seats per row, sequential seat numbers within the section.
  - `DELETE /api/inventory/seats/for-event/?event_id=<uuid>` — bulk delete for one event.
- **Authorization:** reads anonymous; writes require `ADMIN` in the JWT claim.
- **Notes:** there is no hold/reservation endpoint and no event-existence validation, by design of the cross-service contract. Seats can therefore exist for an event UUID that does not exist in `event_db`.

### 3.4 Booking, Payment, Ticket — scaffolds

All three have Django settings, a Dockerfile, migrations enabled, `/health/` and `/ready/`, and **no models, no serializers, no business routes**.

Their URL conf ends with a catch-all:

```python
re_path(r".*", service_root)
```

`service_root` only accepts GET and returns:

```json
{"service": "booking-service", "status": "scaffold", "message": "Business API is not implemented in Phase 0."}
```

Consequences:

- `GET /api/bookings/`, `/api/payments/`, `/api/tickets/` return **HTTP 200** with a scaffold body. A monitoring check that only looks at status codes will report these as healthy APIs.
- `POST` (or any non-GET) on those paths returns **405** because the view is decorated with `require_GET`.
- They have no JWT configuration, so they could not authorize a caller even if business endpoints were added.

The frontend never calls these paths. Checkout, demo payment and demo tickets are simulated in `frontend/src/demoCinema.js` and stored in `localStorage` (`demo_bookings`, `demo_reserved_seats`).

---

## 4. How the services talk (and do not)

### 4.1 Gateway is the only entry point

`infrastructure/gateway/nginx.conf` routes eight API prefixes and `/media/`, preserving the public path:

| Public path | Upstream |
| --- | --- |
| `/api/auth/` | identity-service:8000 |
| `/api/events/` | event-service:8000 |
| `/api/movies/` | event-service:8000 |
| `/api/venues/` | event-service:8000 |
| `/api/inventory/` | inventory-service:8000 |
| `/api/bookings/` | booking-service:8000 |
| `/api/payments/` | payment-service:8000 |
| `/api/tickets/` | ticket-service:8000 |
| `/media/` | event-service:8000 |

The gateway also:

- adds `X-Request-ID` and forwards `X-Correlation-ID`;
- answers browser `OPTIONS` preflight with `204`;
- applies a per-IP limit of 20 req/s (burst 40) to API routes — `/media/` is not rate-limited;
- hard-codes CORS to `http://localhost:5173`;
- does **no authentication** — each service validates the JWT itself.

### 4.2 Authentication is a shared secret, not a service call

Identity issues HMAC-signed JWTs with a `role` claim. Event and Inventory configure `JWTStatelessUserAuthentication` with the same `JWT_SIGNING_KEY`. They validate tokens locally, so they keep working when identity-service is down (for the lifetime of an already-issued token). There is no token introspection call and no identity database access.

### 4.3 No synchronous calls between services

A static scan of every `*.py` file under `services/` found no reference to another service's hostname or container name (check S7). The only outbound HTTP client in the codebase is `event-service/events/omdb.py`, which calls OMDb. So a service cannot "partially" fail because another service is down; it can only fail because its own database or (for Event) OMDb is unavailable.

### 4.4 No asynchronous messaging either

RabbitMQ and Redis are declared in Compose and `.env.example`, but:

- no service imports `pika`, `celery`, `kombu`, `aio_pika` or `redis` (check S13);
- `RABBITMQ_URL` and `REDIS_URL` are never passed to a service in `docker-compose.yml`;
- no service defines `CACHES`, so Django uses per-process `LocMemCache`. The "6-hour OMDb cache" is per container process and disappears on restart (check S14);
- no publisher, consumer, outbox table, inbox table or dead-letter configuration exists.

The event catalog in `docs/EVENT_CATALOG.md` is therefore a **design document for future work**, not a description of running behavior. Nothing in the system currently emits or consumes `booking.created`, `payment.succeeded`, etc.

### 4.5 Data isolation

`infrastructure/postgres/init-databases.sh` creates one login role and one database per service, owned by that role. Each service connects with its own credentials, and the code contains no foreign database names (check S6). There are no cross-database foreign keys; cross-service references are opaque UUID columns (`inventory.Seat.event_id`).

Caveat: the script does **not** revoke the default `CONNECT` privilege that PostgreSQL grants to `PUBLIC` on every database, and it does not restrict `pg_hba.conf`. Isolation therefore comes from table ownership/privileges, not from being unable to connect. The QA script verifies the practical outcome: each role can query its own tables, and is denied other services' tables (live checks D3/D4).

### 4.6 The frontend has two catalogs

- **OMDb demo showtimes** — `/events`, `/events/demo-*` build screenings in the browser from `/api/movies/featured/`; seats and bookings are client-side only.
- **Database events** — created by admins through `/api/events/` and stored in `event_db`; seats come from `/api/inventory/seats/?event_id=`.

These do not share IDs (`demo-tt...` vs UUIDs), and the demo flow intentionally bypasses Inventory, Booking, Payment and Ticket. Per `docs/API_FLOW_AUDIT.md`, `event_db` currently holds 0 events and `inventory_db` 0 seats.

---

## 5. Does each service work separately?

Expected behavior based on code and wiring. Runtime confirmation requires the live QA mode.

| Service | Boots without other app services | `/health/` + `/ready/` alone | Business read alone | Business write alone | Calls another service |
| --- | --- | --- | --- | --- | --- |
| identity | yes | yes, own DB | yes | yes (`ADMIN`/self) | no |
| event | yes | yes, own DB | yes (DB + OMDb for movies) | yes (`ADMIN` JWT) | no |
| inventory | yes | yes, own DB | yes | yes (`ADMIN` JWT) | no |
| booking | yes | yes, own DB | no (scaffold only) | no (405) | no |
| payment | yes | yes, own DB | no (scaffold only) | no (405) | no |
| ticket | yes | yes, own DB | no (scaffold only) | no (405) | no |

### Failure impact

| If this is down | User-visible effect |
| --- | --- |
| identity | register/login/refresh/logout/profile fail; public browsing and existing access tokens keep working until expiry (≤15 min) |
| event | movies, events, venues and poster media fail; `/events` demo catalog cannot load; auth and inventory still work |
| inventory | seat maps fail for database events; event lists and auth still work; demo seats still work (client-side) |
| booking / payment / ticket | no effect on the current UI — nothing calls them |

---

## 6. The QA test

**File:** `scripts/qa-service-isolation.sh` (Bash, works in Git Bash on Windows).

```bash
bash scripts/qa-service-isolation.sh                # static + live checks
bash scripts/qa-service-isolation.sh --static       # no Docker daemon required
bash scripts/qa-service-isolation.sh --standalone   # add per-service --no-deps startup
bash scripts/qa-service-isolation.sh --help
```

**Exit codes:** `0` every executed check passed · `1` at least one check failed · `2` static checks passed but live checks were skipped (no daemon/stack).

### What it checks

| ID | Check | Type |
| --- | --- | --- |
| S1 | Compose file parses | static |
| S2 | Each service has Dockerfile, `manage.py`, `config/settings.py` | static |
| S3 | Each service's `DB_NAME` default matches its own database | static |
| S4 | Compose passes the matching `*_DB_NAME` to each service | static |
| S5 | Six services use six distinct databases | static |
| S6 | No service source references another service's database | static |
| S7 | No service code references another service's hostname | static |
| S8 | Gateway routes each prefix and `/media/` to the correct upstream | static |
| S9 | Implemented services mount their documented API prefix | static |
| S10 | Scaffold services have no business routes (**WARN**, expected) | static |
| S11 | Identity/Event/Inventory validate JWTs locally; scaffolds cannot authorize (**WARN**) | static |
| S12 | Each app service starts with only `postgres` as a dependency | static |
| S13 | No RabbitMQ/Redis client in application code (**WARN**, known gap) | static |
| S14 | No shared cache backend configured (**WARN**, known gap) | static |
| S15 | Gateway waits for `service_started`, not health (**WARN**) | static |
| L1–L3 | Each service answers `/health/`, identifies itself, and `/ready/` reaches its own DB — **directly inside the container, bypassing the gateway** | live |
| L4 | Identity rejects unauthenticated profile access with 401 | live |
| L5–L7 | Event serves events and venues, and validates movie search input | live |
| L8–L10 | Inventory requires `event_id`, returns 200 `[]` for an unknown event | live |
| L11–L13 | Scaffold services return 200 scaffold on GET and 405 on POST | live |
| L14–L17 | Gateway health works and every prefix proxies JSON (no 404 HTML) | live |
| D1–D2 | Each role opens only its intended DB; role is not superuser and cannot create DBs | live |
| D3 | Each role reads its own table | live |
| D4 | Each role is denied other services' tables | live |
| X1–X2 | Each service starts alone (`compose run --no-deps`) with a temporary port and serves `/health/` + `/ready/` | live, `--standalone` |

The live HTTP probe runs Python's `urllib` **inside the service container** against `127.0.0.1:8000`, which is the only way to test a service directly because service ports are not published. The standalone mode starts a throwaway `qa-<service>` container with `--no-deps` and a host port, waits for health, then removes it — it never restarts or replaces your running containers.

### Result of the run in this session

```
== S. Static topology and isolation checks ==
PASS 53 checks, FAIL 0, WARN 9, SKIP 1 (live checks, no Docker daemon)
```

The nine warnings are all real architectural gaps, not script noise: scaffold routes (3), missing JWT config on scaffolds (3), unused RabbitMQ/Redis, missing shared cache, and `service_started` gateway gating.

### Manual spot checks

```bash
# Direct service health, bypassing the gateway
docker compose exec -T identity-service python -c \
  "import urllib.request; print(urllib.request.urlopen('http://127.0.0.1:8000/ready/').read().decode())"

# Each role's own database vs another service's table
docker compose exec -T postgres psql -U identity_user -d identity_db -tAc "SELECT current_database();"
docker compose exec -T postgres psql -U identity_user -d event_db  -tAc "SELECT count(*) FROM events_event;"

# Through the gateway
curl -i http://localhost:8000/api/events/
curl -i http://localhost:8000/api/bookings/
```

Expected: the second `psql` command fails with `permission denied for table events_event`; `/api/bookings/` returns `200` with `"status": "scaffold"`.

---

## 7. Findings and risks

| # | Severity | Finding |
| --- | --- | --- |
| 1 | High | Booking, Payment and Ticket contain no business logic, yet their prefixes return HTTP 200 JSON. A true booking → payment → ticket flow does not exist; the UI checkout is browser-local. |
| 2 | High | The documented asynchronous backbone is not implemented: RabbitMQ and Redis are provisioned but unused, there is no outbox/consumer code, and the event catalog describes future work. |
| 3 | Medium | All services share one HMAC `JWT_SIGNING_KEY`. Any compromised service could mint an `ADMIN` token accepted by Event and Inventory. Move to asymmetric keys with per-service verification. |
| 4 | Medium | Database isolation relies on table privileges only; PostgreSQL still grants `PUBLIC` `CONNECT` on every database. Add `REVOKE CONNECT ... FROM PUBLIC` per database and restrict `pg_hba.conf`. |
| 5 | Medium | Services run Django's `runserver` in containers and migrate at boot; the gateway waits for `service_started`, not health. `docs/API_FLOW_AUDIT.md` already observed 502/499 responses during restarts. |
| 6 | Medium | Gateway CORS is hard-coded to `http://localhost:5173`; services set `ALLOWED_HOSTS = ["*"]` with no CORS middleware of their own. Production configuration is not present. |
| 7 | Low | Unknown paths on scaffold services return 200 JSON instead of 404, which hides routing mistakes from monitoring. |
| 8 | Low | Poster media is served by `django.views.static.serve` and proxied through the gateway with no cache headers. |
| 9 | Low | `/api/events/` returns expired `PUBLISHED` events; the queryset filters status but not `event_date >= today` (also noted in the API audit). |
| 10 | Low | `.env.example` contains a non-placeholder OMDb API key. Rotate it and replace it with a placeholder. `.env` is correctly gitignored. |
| 11 | Info | Two parallel catalogs (browser-generated OMDb demo showtimes vs database events) can diverge, and Inventory accepts any UUID as `event_id` without checking Event. |

---

## 8. What "separately working" does **not** prove

- A service answering `/ready/` only proves its **own** database is reachable.
- The scaffolds answer `/ready/` too, so they look healthy while implementing nothing.
- No test here exercises a distributed transaction, Saga, retry or idempotency path, because none exists.
- Single-replica local Compose does not exercise the per-process OMDb cache, migration races, or load-balanced behavior.

---

## 9. Limitations of this report

- **No live execution in this session:** `docker info` failed (`dockerDesktopLinuxEngine` pipe not found), so L/D/X checks were skipped. All runtime statements are derived from source, Compose and gateway configuration, plus the prior live observations recorded in `docs/API_FLOW_AUDIT.md` (2026-11-28). Run the script without `--static` on a machine with Docker running to convert these expectations into evidence.
- OMDb movie endpoints depend on an external API and network access; their failure modes are not part of service isolation.
- The repository contains no automated test suite (`detected_test_files: 0`); this script is the first executable QA check in the project.
