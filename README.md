# CinemaLife

CinemaLife is a cinema/event booking platform built as six independent Django microservices behind an Nginx gateway, with a React frontend, PostgreSQL, RabbitMQ and Redis.

A customer can browse real screenings, select seats from a live Inventory seat map, hold them for ten minutes, create a booking, pay with a deterministic local mock provider, receive one QR ticket per seat, and have an authorized verifier consume each ticket exactly once. Administrators manage venues, events, seat layouts, bookings, payments and tickets.

> Payments are simulated locally. The `mock` provider never contacts a real card network and no card number or CVV is collected or stored.

## Architecture

```text
React (5173) -> Nginx gateway (8000) -> six Django services -> six PostgreSQL databases
                                          |
                                          +-> RabbitMQ (business events, outbox + inbox)
                                          +-> Redis (event cache, seat-contention hints)
```

| Service | Owns | Public prefix |
| --- | --- | --- |
| Identity | users, roles, JWT issuance | `/api/auth/` |
| Event | venues, events, OMDb proxy, posters | `/api/events/`, `/api/venues/`, `/api/movies/` |
| Inventory | seats, layouts, holds, expiry | `/api/inventory/` |
| Booking | booking lifecycle, price snapshots | `/api/bookings/` |
| Payment | mock payments, idempotency, refunds | `/api/payments/` |
| Ticket | tickets, SVG QR, one-time verification | `/api/tickets/` |

Services never read another service's database. Cross-service references are UUIDs; synchronous work uses private HTTP endpoints, and business events travel through RabbitMQ with a transactional outbox and consumer deduplication.

Full details: [architecture](docs/ARCHITECTURE.md), [API contracts](docs/API_CONTRACTS.md), [event catalog](docs/EVENT_CATALOG.md), [booking workflow](docs/BOOKING_WORKFLOW.md), [testing](docs/TESTING.md).

Implementation and verification status: [progress checklist](docs/IMPLEMENTATION_PROGRESS.md).

## Start locally

Prerequisites: Docker Desktop / Docker Engine with Compose v2.

```bash
cp .env.example .env
# edit .env: change every password, set OMDB_API_KEY, keep INTERNAL_SERVICE_TOKEN secret

# optional but recommended: RS256 signing (Identity keeps the private key)
sh scripts/generate-jwt-keys.sh

docker compose up --build -d
docker compose ps
```

Open:

- Frontend: http://localhost:5173
- Gateway: http://localhost:8000/health/
- RabbitMQ management: http://localhost:15672

The first start creates all six databases and roles. Services run migrations and start Gunicorn through a shared entrypoint.

### Create the first administrator

1. Register an account in the UI (or `POST /api/auth/register/`).
2. Promote it once inside the Identity container:

```bash
docker compose exec identity-service python manage.py shell -c \
  "from users.models import User; User.objects.filter(username='YOUR_USERNAME').update(role='ADMIN')"
```

3. Sign out and sign in again so the new role is in the JWT.

Create a door verifier the same way with `role='TICKET_VERIFIER'`.

## Demo booking flow

With the default local Compose setting (`DEMO_MODE=true`), the Event service seeds four sample film screenings on startup. Opening another OMDb movie with no screening creates a local demo screening for it. The Inventory service creates 50 persistent seats on the first read: rows A–E with seats 1–10 in each row. These are real Event and Inventory records with backend UUIDs, while the films and payment provider are demo content. Set `DEMO_MODE=false` in `.env` to disable this convenience outside a demo environment.

1. Create an account or sign in, open **Events** (or choose a film under **Discover**), and select a screening.
2. Pick up to eight available seats and press **Hold seats & continue**.
3. Review the order and pay with the mock provider. Tick **Simulate a declined payment** to exercise the failure path.
4. Booking confirms, Inventory marks seats `BOOKED`, and Ticket issues one QR per seat.
5. **Account** shows bookings and QR tickets. A verifier signs in and uses **Verify**; the second scan returns `ALREADY_USED`.

## Common commands

```bash
docker compose build                 # rebuild changed services
docker compose up -d                 # start
docker compose down                  # stop (volumes preserved)
docker compose restart booking-service
docker compose logs -f gateway
docker compose ps
docker compose exec booking-service python manage.py migrate --noinput
docker compose exec identity-service python manage.py shell
```

To destroy local data deliberately (this deletes all volumes and cannot be undone):

```bash
docker compose down -v
```

## Tests

All six service suites run on SQLite without Docker:

```bash
bash scripts/run-tests.sh
```

With the full stack running, the gateway end-to-end workflow test is:

```bash
python scripts/qa-booking-flow.py
```

Other QA:

```bash
bash scripts/qa-service-isolation.sh --static
bash scripts/qa-service-isolation.sh            # live checks when Docker is running
```

See [docs/TESTING.md](docs/TESTING.md) for coverage, results and limitations.

## Environment

[`.env.example`](.env.example) is the full contract: database credentials, JWT settings, internal service token, RabbitMQ, Redis, hold timings, gateway/frontend ports and the OMDb key. Never commit a filled `.env`.
