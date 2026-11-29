# Event Catalog

Business events are published through a transactional outbox and consumed at least once. PostgreSQL is the source of truth; RabbitMQ is the transport.

## Envelope

Every message is a JSON object:

```json
{
  "event_id": "uuid",
  "event_type": "booking.confirmed",
  "event_version": 1,
  "occurred_at": "2026-11-29T12:00:00+00:00",
  "producer": "booking-service",
  "correlation_id": "uuid-or-booking-id",
  "data": { }
}
```

- `event_id` is the deduplication key. Consumers insert it into `clife_processedevent`; a duplicate is acknowledged and ignored.
- `event_version` is `1` for every event in this release. Additive fields do not bump it; a breaking payload change must publish `event_version: 2` and consumers must branch on it.
- `correlation_id` follows the originating HTTP request (`X-Correlation-ID`) or the aggregate UUID for background work.
- Routing keys are the `event_type` values exactly.

## Transport

| Item | Value |
| --- | --- |
| Exchange | `cinemalife.events` (durable, topic) |
| Dead-letter exchange | `cinemalife.dlx` (durable, fanout) |
| Dead-letter queue | `cinemalife.dead-letter` |
| Queues | `<service>.events`, e.g. `booking-service.events` |
| Ports | `5672` AMQP, `15672` management |

Outbox dispatcher: every service polls `clife_outboxevent` (pending rows), publishes with publisher confirms, sets `published_at`, and retries on the next sweep after a broker outage. Rows are never deleted automatically.

Consumer: each service starts a background thread (when `CLIFE_BACKGROUND_THREADS=true`) that declares its queue, binds the routing keys below, and processes one message at a time with manual acknowledgement. Handler exceptions are logged, the delivery is rejected without requeue, and RabbitMQ routes it to the dead-letter queue. Application-level conflicts (already-terminal booking, duplicate hold release) are handled inside the handler and acknowledged.

## Published events

| Event | Producer | Data |
| --- | --- | --- |
| `user.registered` | Identity | `user_id`, `username`, `email`, `role` |
| `user.updated` | Identity | `user_id`, `role` |
| `event.created` | Event | `event_id`, `venue_id`, `status` |
| `event.updated` | Event | `event_id`, `venue_id`, `status` |
| `event.cancelled` | Event | `event_id`, `reason` |
| `inventory.seats_held` | Inventory | `hold_id`, `event_id`, `seat_ids`, `user_id`, `expires_at` |
| `inventory.seats_released` | Inventory | `hold_id`, `event_id`, `seat_ids`, `reason` |
| `inventory.seats_confirmed` | Inventory | `hold_id`, `event_id`, `seat_ids` |
| `inventory.hold_expired` | Inventory | `hold_id`, `event_id`, `seat_ids` |
| `booking.created` | Booking | `booking_id`, `customer_id`, `event_id`, `hold_id`, `total_price`, `currency` |
| `booking.confirmed` | Booking | `booking_id`, `customer_id`, `event_id`, `hold_id`, `payment_id`, `event_title`, `event_date`, `start_time`, `venue_name`, `seat_ids`, `seat_labels` |
| `booking.cancelled` | Booking | `booking_id`, `hold_id`, `customer_id`, `reason` |
| `booking.expired` | Booking | `booking_id`, `hold_id`, `customer_id` |
| `payment.initiated` | Payment | `payment_id`, `booking_id`, `amount`, `currency` |
| `payment.succeeded` | Payment | `payment_id`, `booking_id`, `customer_id`, `amount`, `currency`, `provider_reference` |
| `payment.failed` | Payment | `payment_id`, `booking_id`, `customer_id`, `reason` |
| `payment.refunded` | Payment | `payment_id`, `booking_id`, `amount`, `reason` |
| `ticket.issued` | Ticket | `ticket_id`, `booking_id`, `customer_id`, `event_id`, `seat_id` |
| `ticket.used` | Ticket | `ticket_id`, `booking_id`, `verifier_id` |
| `ticket.cancelled` | Ticket | `ticket_id`, `booking_id`, `reason` |

## Consumers

| Service | Queue | Routing keys | Action |
| --- | --- | --- | --- |
| Booking | `booking-service.events` | `payment.succeeded` | confirm the booking, confirm the hold, issue tickets |
| Booking | `booking-service.events` | `payment.failed` | fail the booking, release the hold |
| Inventory | `inventory-service.events` | `booking.cancelled` | release the hold/seats |
| Inventory | `inventory-service.events` | `booking.expired` | release the hold/seats |
| Ticket | `ticket-service.events` | `booking.confirmed` | issue one ticket per seat (idempotent) |
| Ticket | `ticket-service.events` | `booking.cancelled` | cancel active tickets |
| Ticket | `ticket-service.events` | `event.cancelled` | cancel active tickets for the event |

Identity, Event and Payment declare queues but currently bind no routing keys; they publish only. The synchronous fallbacks mean the booking flow completes even when the broker is unavailable, and the outbox delivers the events once it recovers.

## Reliability rules

1. State and outbox rows are committed in one database transaction.
2. Publishing happens after commit; a failed publish leaves `published_at` null and is retried.
3. Consumers apply state and the `ProcessedEvent` row in one transaction, so a crash before commit causes a redelivery, not a partial apply.
4. Rejected messages are preserved in `cinemalife.dead-letter` for inspection.
5. Business idempotency does not rely on the broker: bookings are unique per hold, payments per key/booking, tickets per `(booking_id, seat_id)`.

Inspect queues and dead letters at http://localhost:15672 (default `cinemalife` / value of `RABBITMQ_DEFAULT_PASS`).
