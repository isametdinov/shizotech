# Architecture

## Topology

```mermaid
flowchart LR
  Browser[React frontend] --> Gateway[Nginx gateway]
  Gateway --> Identity[Identity service]
  Gateway --> Event[Event service]
  Gateway --> Inventory[Inventory service]
  Gateway --> Booking[Booking service]
  Gateway --> Payment[Payment service]
  Gateway --> Ticket[Ticket service]

  Identity --> DB1[(identity_db)]
  Event --> DB2[(event_db)]
  Inventory --> DB3[(inventory_db)]
  Booking --> DB4[(booking_db)]
  Payment --> DB5[(payment_db)]
  Ticket --> DB6[(ticket_db)]

  Booking -->|private HTTP| Inventory
  Booking -->|private HTTP| Event
  Booking -->|private HTTP| Ticket
  Payment -->|private HTTP| Booking
  Inventory -->|private HTTP| Event

  Identity --> Rabbit[(RabbitMQ)]
  Event --> Rabbit
  Inventory --> Rabbit
  Booking --> Rabbit
  Payment --> Rabbit
  Ticket --> Rabbit

  Event --> Redis[(Redis)]
  Inventory --> Redis
```

Each service is an independently buildable Django project with its own `config` package, app, migrations, database credentials, Gunicorn process and health endpoints. The gateway is routing infrastructure, never an authorization boundary.

## Data ownership

| Service | Tables it owns | Cross-service identifiers |
| --- | --- | --- |
| Identity | users, token blacklist, outbox/inbox | user UUIDs |
| Event | venues, events, outbox/inbox | venue UUID, event UUID |
| Inventory | seats, seat holds, outbox/inbox | event UUID, user UUID, seat UUIDs |
| Booking | bookings, status history, outbox/inbox | customer UUID, event UUID, hold UUID, seat UUIDs, payment UUID |
| Payment | payments, payment events, outbox/inbox | booking UUID, customer UUID |
| Ticket | tickets, ticket events, outbox/inbox | booking UUID, customer UUID, event UUID, seat UUID |

There are no cross-service foreign keys. A service never queries another service's database, and PostgreSQL roles are granted `CONNECT` only to their own database.

## Synchronous service communication

Private endpoints live under `/internal/...`, require `X-Internal-Token`, and are not routed by the public gateway.

| Caller | Endpoint | Purpose |
| --- | --- | --- |
| Inventory | `GET /internal/events/{id}/` | verify the event exists and is bookable |
| Booking | `GET /internal/inventory/holds/{id}/` | read the hold's owner, seats and expiry |
| Booking | `GET /internal/events/{id}/` | authoritative title, venue, date and price |
| Booking | `POST /internal/inventory/holds/{id}/confirm/` | mark seats `BOOKED` |
| Booking | `POST /internal/inventory/holds/{id}/release/` | return seats to `AVAILABLE` |
| Booking | `POST /internal/tickets/issue/` | synchronous ticket-issue fallback |
| Payment | `GET /internal/bookings/{id}/` | authoritative amount, owner and status |
| Payment | `POST /internal/bookings/{id}/payment-succeeded/` | confirm after capture |
| Payment | `POST /internal/bookings/{id}/payment-failed/` | fail booking and release seats |
| Booking / Payment | `POST /internal/bookings/{id}/cancel/` | cancel after refund |

`clife.http.service_request` adds the internal token and correlation ID, retries idempotent reads, and maps unreachable services to `502` and business rejections to `409`. Each call is bounded by a timeout, so one slow service cannot hang a request indefinitely.

## Asynchronous events

Every service database contains `clife_outboxevent` and `clife_processedevent`.

1. A business transaction writes the state change and an outbox row together.
2. A background dispatcher publishes pending rows to the durable topic exchange `cinemalife.events`, marks them published, and retries on the next sweep if the broker is down.
3. Consumers declare a durable queue per service, bind only the routing keys they need, deduplicate by `event_id` in `ProcessedEvent`, and run their handler in one database transaction.
4. Handlers that keep failing are rejected to the dead-letter exchange/queue (`cinemalife.dlx` / `cinemalife.dead-letter`).

See [EVENT_CATALOG.md](EVENT_CATALOG.md) for every event and payload.

Because the outbox and the inbox are database rows, the system survives a broker outage or a service restart without losing the intent to publish or applying an event twice.

## Booking saga (choreography + synchronous fallback)

```mermaid
sequenceDiagram
  participant C as Customer
  participant I as Inventory
  participant B as Booking
  participant P as Payment
  participant T as Ticket

  C->>I: POST /holds {event_id, seat_ids}
  I-->>C: hold_id, expires_at
  C->>B: POST /bookings {hold_id}
  B->>I: GET /internal/holds/{id}
  B->>Event: GET /internal/events/{id}
  B-->>C: PENDING booking + price snapshot
  C->>P: POST /payments {booking_id}
  P->>B: GET /internal/bookings/{id}
  P-->>P: mock charge
  P->>B: POST /internal/bookings/{id}/payment-succeeded
  B->>I: POST /internal/holds/{id}/confirm
  B-->>T: POST /internal/tickets/issue (fallback)
  B-->>C: CONFIRMED + booking.confirmed event
  T-->>C: tickets with QR
```

Booking owns the booking state. Inventory owns seat state. Payment owns payment state. Ticket owns ticket state. The frontend never marks any of them successful; it only calls the service that owns the transition.

Failure handling:

| Failure | Result |
| --- | --- |
| Seat taken before hold | `409`, no hold, no booking |
| Hold expires before payment | Booking marks `EXPIRED`, releases the hold, emits `booking.expired` |
| Inventory confirmation fails | Booking marks `FAILED`, releases the hold, returns `409` |
| Mock payment declined | Payment `FAILED`, Booking `FAILED`, seats released |
| Payment captured but booking fails | Payment compensates to `REFUNDED` and raises `409` |
| Ticket issue fails | Confirmation still succeeds; `booking.confirmed` is retried by the Ticket consumer |
| Duplicate payment request | Idempotency key or existing succeeded payment returns the same record |
| Duplicate event delivery | `ProcessedEvent` drops the second delivery |

## Seat safety

`create_hold` runs inside a PostgreSQL transaction:

1. Expire stale holds for the event.
2. Take a best-effort Redis lock per seat (fails open if Redis is unavailable).
3. `SELECT ... FOR UPDATE` the requested seats.
4. Reject the request unless every seat is `AVAILABLE`.
5. Create a `SeatHold` with `expires_at` and mark seats `HELD`.

PostgreSQL row locks and the `SeatHold` row are authoritative; Redis only reduces contention. A sweep in the Inventory process expires overdue holds and returns their seats to `AVAILABLE`. Confirmation changes `HELD` to `BOOKED`; cancellation changes both `HELD` and `BOOKED` back to `AVAILABLE`.

## Caching and Redis

- Event catalog list responses are cached for 60 seconds under a versioned key. Any event write bumps the version, so stale public lists are never served.
- OMDb featured/search/detail payloads use Django's cache backend (Redis when `REDIS_URL` is set, LocMemCache otherwise); the featured list is cached for six hours.
- Inventory uses short-lived Redis `SET NX` keys per seat as a contention hint. An outage only removes the optimisation.
- No durable booking, payment, ticket or seat state exists only in Redis.

## Security model

- **JWT**: Identity signs access/refresh tokens. When the keypair is generated, signing is RS256 and every other service only receives the public key. Without key files, services fall back to the shared HMAC key for local development.
- **Roles**: `CUSTOMER`, `ADMIN`, `TICKET_VERIFIER`. Role claims are validated in each service; a profile update cannot change its own role, and admin role changes are audited by Identity.
- **Object ownership**: bookings, payments, holds and tickets are filtered by `customer_id`/`user_id` unless the caller is an admin. A customer receives `404` for another customer's booking.
- **Internal calls**: `/internal/` requires a constant-time-compared shared token and is blocked at the gateway.
- **Prices and ownership** are read from owning services, never from the request body. Payment accepts only `booking_id`, not an amount.
- **Uploads**: poster type is checked by extension and magic bytes, size limited to 5 MB, gateway body limit 6 MB.
- **Database**: one role and database per service, `CONNECT` revoked from `PUBLIC` per database.
- **Gateway**: per-IP rate limits, request/correlation IDs, JSON errors, no internal routes, restrictive CORS origins for local development.
- **Ticket QR**: opaque random verification code only; no personal data is encoded.
- **Payment**: no card numbers, CVV or real credentials are stored.

## Local vs production

Local Compose keeps one PostgreSQL server with six isolated databases and runs Gunicorn with one worker and four threads per service so the in-process outbox/consumer threads run once. Production should use managed PostgreSQL, one broker/consumer deployment per service, HTTPS, a managed secret store (private key only in Identity), and independent deployments. The transactional outbox and inbox tables already provide the delivery guarantees those deployments need.
