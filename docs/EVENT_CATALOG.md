# Event catalog (draft)

Events use a versioned envelope and are delivered at least once. Consumers must deduplicate; RabbitMQ does not promise exactly-once delivery.

```json
{
  "event_id": "uuid",
  "event_type": "booking.created",
  "occurred_at": "2026-01-01T12:00:00Z",
  "version": 1,
  "correlation_id": "uuid",
  "producer": "booking-service",
  "data": {}
}
```

| Event type | Producer | Initial payload identifiers | Consumers |
| --- | --- | --- | --- |
| `user.registered` | Identity | `user_id` | Booking, Ticket |
| `user.updated` | Identity | `user_id` | Booking, Ticket |
| `event.created` | Event | `event_id`, `venue_id` | Inventory |
| `event.updated` | Event | `event_id` | Inventory, Booking |
| `event.cancelled` | Event | `event_id` | Inventory, Booking, Ticket |
| `inventory.hold.created` | Inventory | `hold_id`, `event_id`, `seat_ids`, `user_id` | Booking |
| `inventory.hold.expired` | Inventory | `hold_id`, `event_id`, `seat_ids` | Booking |
| `booking.created` | Booking | `booking_id`, `user_id`, `event_id` | Payment |
| `payment.succeeded` | Payment | `payment_id`, `booking_id` | Booking, Ticket |
| `payment.failed` | Payment | `payment_id`, `booking_id` | Booking |
| `booking.confirmed` | Booking | `booking_id`, `user_id`, `event_id` | Ticket |
| `booking.cancelled` | Booking | `booking_id`, `reason` | Inventory, Payment |
| `ticket.created` | Ticket | `ticket_id`, `booking_id`, `user_id` | — |

Consumers should persist processed `event_id` values or use an equivalent inbox pattern. Producers should use a transactional outbox when business event publishing is implemented. Retry and dead-letter policies remain to be configured with the first consumers.
