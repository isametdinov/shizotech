# API Contracts

All public paths are reached through the gateway (`http://localhost:8000`). Authentication is `Authorization: Bearer <access token>` unless stated otherwise. JSON only.

Every gateway response carries `X-Request-ID` and `X-Correlation-ID`. Error bodies are JSON:

```json
{"detail": "Human readable message."}
```

Validation errors use DRF field maps:

```json
{"seat_ids": ["Ensure this list has at least 1 item."]}
```

Pagination: Booking, Payment and Ticket lists return `{"count", "next", "previous", "results"}` (20, 20 and 50 per page). Event, venue, seat and hold responses are plain JSON arrays/objects.

## Identity — `/api/auth/`

| Method | Path | Auth | Purpose |
| --- | --- | --- | --- |
| POST | `/register/` | public | create a CUSTOMER account |
| POST | `/login/` | public | access + refresh + user profile |
| POST | `/refresh/` | public (refresh token) | rotate access/refresh, blacklist the old refresh token |
| POST | `/logout/` | bearer | blacklist the supplied refresh token |
| GET/PATCH | `/profile/` | bearer | read/update first name, last name, email |
| POST | `/password/` | bearer | change password with the current one |
| GET | `/users/` | ADMIN | paginated user list (`role`, `search` filters) |
| GET/PATCH | `/users/{uuid}/` | ADMIN | inspect or change a user; role changes are admin-only |

Register: `{"username","email","password","first_name","last_name"}` → `201` user (no tokens).
Login: `{"username","password"}` → `200 {"access","refresh","user":{"id","username","email","role",...}}`.
Refresh: `{"refresh"}` → `200 {"access","refresh"}`.
Logout: `{"refresh"}` → `205`.

Rules: usernames and emails are unique; passwords are validated by Django's validators; a user cannot change their own role through `PATCH /profile/` or `PATCH /users/{self}/`.

## Event — `/api/events/`, `/api/venues/`, `/api/movies/`

### Venues

| Method | Path | Auth |
| --- | --- | --- |
| GET | `/api/venues/` | public |
| POST | `/api/venues/` | ADMIN |
| GET/PATCH/DELETE | `/api/venues/{uuid}/` | public / ADMIN / ADMIN |

Body: `{"name","address","description"}`.

### Events

| Method | Path | Auth | Purpose |
| --- | --- | --- | --- |
| GET | `/api/events/` | public | published events only; admins see drafts/cancelled |
| POST | `/api/events/` | ADMIN | create (multipart for poster) |
| GET | `/api/events/{uuid}/` | public | detail |
| PATCH | `/api/events/{uuid}/` | ADMIN | update |
| DELETE | `/api/events/{uuid}/` | ADMIN | draft only, otherwise `409` |
| POST | `/api/events/{uuid}/publish/` | ADMIN | publish |
| POST | `/api/events/{uuid}/unpublish/` | ADMIN | return to draft |
| POST | `/api/events/{uuid}/cancel/` | ADMIN | cancel and emit `event.cancelled` |

Body:

```json
{
  "title": "Interstellar",
  "description": "…",
  "event_date": "2026-12-01",
  "start_time": "19:30",
  "venue_id": "uuid",
  "base_price": "50000.00",
  "status": "DRAFT|PUBLISHED|CANCELLED",
  "category": "Sci-Fi",
  "external_movie_id": "tt0816692",
  "poster": "<file>"
}
```

Filters: `category`, `venue_id`, `venue`, `date`, `start_date`, `end_date`, `min_price`, `max_price`, `external_movie_id`, `search`, `ordering`. Poster: JPG/PNG/WebP, max 5 MB, signature-checked. Response fields include `id`, `venue_name`, `image_url`, `is_bookable`.

### Movies (OMDb)

| Method | Path | Auth | Notes |
| --- | --- | --- | --- |
| GET | `/api/movies/featured/` | public | cached 6 h; requires `OMDB_API_KEY` |
| GET | `/api/movies/?q=...` | public | `400` without `q` |
| GET | `/api/movies/{imdb_id}/` | public | details |
| GET | `/api/movies/{imdb_id}/screenings/` | public | real published Event records with that `external_movie_id` |
| POST | `/api/movies/{imdb_id}/screenings/` | ADMIN | create a bookable Event from OMDb metadata |

Screening body: `{"venue_id","event_date","start_time","base_price","status","category","description"}`. OMDb metadata alone is never bookable; a screening is an Event with a UUID.

## Inventory — `/api/inventory/`

Seat states: `AVAILABLE`, `HELD`, `BOOKED`, `UNAVAILABLE`. Hold states: `HELD`, `CONFIRMED`, `RELEASED`, `EXPIRED`.

| Method | Path | Auth | Purpose |
| --- | --- | --- | --- |
| GET | `/api/inventory/seats/?event_id={uuid}` | public | seat map; `event_id` required |
| POST | `/api/inventory/seats/` | ADMIN | create one seat |
| PATCH/DELETE | `/api/inventory/seats/{uuid}/` | ADMIN | edit/remove |
| POST | `/api/inventory/seats/generate-layout/` | ADMIN | `{event_id,section,rows}` (1–6 rows × 10 seats), idempotent |
| DELETE | `/api/inventory/seats/for-event/?event_id={uuid}` | ADMIN | remove all seats when no active holds |
| GET | `/api/inventory/events/{uuid}/availability/` | public | counts and seats by status |
| POST | `/api/inventory/holds/` | CUSTOMER | `{event_id, seat_ids}` (1–8 seats) → `201` hold |
| GET | `/api/inventory/holds/{uuid}/` | owner/ADMIN | hold detail |
| POST | `/api/inventory/holds/{uuid}/release/` | owner/ADMIN | release held seats |
| POST | `/api/inventory/holds/expire/` | ADMIN | force the expiry sweep |

Hold response: `{"id","event_id","user_id","seat_ids","status","expires_at","created_at"}`. A second hold for any held/booked seat returns `409`. Holds expire after `SEAT_HOLD_TTL_SECONDS` (default 600); expiry is enforced on reads and by a background sweep.

## Booking — `/api/bookings/`

| Method | Path | Auth | Purpose |
| --- | --- | --- | --- |
| GET | `/api/bookings/` | bearer | own bookings (ADMIN: all); `status`, `event_id` filters |
| POST | `/api/bookings/` | bearer | `{"hold_id"}`; idempotent per hold |
| GET | `/api/bookings/{uuid}/` | owner/ADMIN | detail + status history |
| POST | `/api/bookings/{uuid}/cancel/` | owner (PENDING) / ADMIN (any) | cancel, release seats; admin cancels refund first |

Statuses: `PENDING`, `CONFIRMED`, `CANCELLED`, `EXPIRED`, `FAILED`.

Response fields: `id`, `customer_id`, `event_id`, `hold_id`, `payment_id`, `seat_ids`, `seat_labels`, `event_title`, `event_date`, `start_time`, `venue_name`, `unit_price`, `total_price`, `currency`, `status`, `expires_at`, `confirmed_at`, `cancelled_at`, `failure_reason`, timestamps, and `history[]` of `{status,detail,actor,created_at}`.

Errors: `409` when the hold is missing/expired/owned by someone else, when the event is not bookable, or when seats cannot be confirmed. Another customer's booking is `404`.

## Payment — `/api/payments/`

| Method | Path | Auth | Purpose |
| --- | --- | --- | --- |
| GET | `/api/payments/` | bearer | own payments (ADMIN: all); `status`, `booking_id` filters |
| POST | `/api/payments/` | bearer | create + process a mock payment |
| GET | `/api/payments/{uuid}/` | owner/ADMIN | detail + status events |
| POST | `/api/payments/{uuid}/process/` | owner/ADMIN | settle a `PROCESSING`/`PENDING` payment |
| POST | `/api/payments/{uuid}/refund/` | ADMIN | refund a succeeded payment and cancel the booking |

Create body:

```json
{"booking_id": "uuid", "simulate": "success|failure|processing", "idempotency_key": "optional-stable-key"}
```

Statuses: `PENDING`, `PROCESSING`, `SUCCEEDED`, `FAILED`, `REFUNDED`, `CANCELLED`.

Rules:

- The amount and currency come from Booking, never from the request.
- The booking must belong to the caller and be `PENDING` and unexpired.
- `idempotency_key` defaults to `booking:<uuid>`; a repeat returns the existing payment with `200` (first creation is `201`).
- A booking that already has a `SUCCEEDED` payment can never be charged again.
- `simulate=failure` returns `201` with `FAILED` and fails the booking.
- `simulate=processing` leaves `PROCESSING`; call `process/` to settle it.
- No card data is accepted or stored. Provider is always `mock`.

## Ticket — `/api/tickets/`

| Method | Path | Auth | Purpose |
| --- | --- | --- | --- |
| GET | `/api/tickets/` | bearer | own tickets (ADMIN: all); `booking_id`, `event_id`, `status` filters |
| GET | `/api/tickets/{uuid}/` | owner/ADMIN | detail |
| GET | `/api/tickets/{uuid}/qr/` | owner/ADMIN | `{ticket_id, verification_code, format:"svg", svg}` |
| POST | `/api/tickets/verify/` | ADMIN or TICKET_VERIFIER | `{"code"}` → `200 {result:"VALID",ticket}` |
| POST | `/api/tickets/{uuid}/cancel/` | ADMIN | cancel an active ticket |

Statuses: `ACTIVE`, `USED`, `CANCELLED`, `EXPIRED`.

Ticket fields: `id`, `booking_id`, `customer_id`, `event_id`, `seat_id`, `seat_label`, `event_title`, `event_date`, `start_time`, `venue_name`, `verification_code`, `status`, `issued_at`, `used_at`, `used_by`, `cancelled_at`, `events[]`.

Verification results:

- `200 VALID`: the ticket was `ACTIVE`; it is now `USED` and `used_at`/`used_by` are recorded.
- `409 ALREADY_USED`: the ticket was already used; it is not changed again.
- `404`: no ticket matches the code.
- `409`: the ticket is cancelled or expired (detail says which).

Tickets are issued once per `(booking_id, seat_id)`; retries return the existing rows.

## Health and readiness

Every service, and the gateway, exposes `GET /health/` (liveness, always fast) and `GET /ready/` (checks the service's own database). Service-specific aliases exist under `/api/<prefix>/health/` and `/api/<prefix>/ready/`.

## Internal API (not routed publicly)

Header: `X-Internal-Token: $INTERNAL_SERVICE_TOKEN`.

| Method | Path | Owner | Caller |
| --- | --- | --- | --- |
| GET | `/internal/users/{uuid}/` | Identity | services needing a user snapshot |
| GET | `/internal/events/{uuid}/` | Event | Booking, Inventory |
| GET | `/internal/inventory/holds/{uuid}/` | Inventory | Booking |
| POST | `/internal/inventory/holds/{uuid}/confirm/` | Inventory | Booking |
| POST | `/internal/inventory/holds/{uuid}/release/` | Inventory | Booking |
| GET | `/internal/bookings/{uuid}/` | Booking | Payment |
| POST | `/internal/bookings/{uuid}/payment-succeeded/` | Booking | Payment |
| POST | `/internal/bookings/{uuid}/payment-failed/` | Booking | Payment |
| POST | `/internal/bookings/{uuid}/cancel/` | Booking | Payment |
| POST | `/internal/bookings/{uuid}/tickets/` | Booking | Ticket retry |
| POST | `/internal/payments/{uuid}/refund/` | Payment | Booking |
| POST | `/internal/tickets/issue/` | Ticket | Booking |
| POST | `/internal/tickets/bookings/{uuid}/cancel/` | Ticket | Booking |

The gateway returns `404` for every `/internal/` path. Requests without the internal token receive `401`.
