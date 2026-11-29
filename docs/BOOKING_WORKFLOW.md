# Booking workflow

The customer-facing flow runs through the gateway and the owning service APIs. UUIDs are passed between services; no service reads another service's database.

1. Event Service returns only bookable published screenings, including the canonical event UUID, venue, date, start time, and price.
2. Inventory Service returns the event's seat map. A customer requests a hold for selected seats. Inventory serializes competing holds in the database, records an expiry, and returns an opaque hold UUID.
3. Booking Service validates the hold with Inventory and fetches the event price from Event Service. It creates a pending booking with price and seat-label snapshots; client-submitted prices are ignored.
4. Payment Service fetches the booking and charges it through the deterministic mock provider. The customer can select success, failure, or processing for local demonstrations. Idempotency keys prevent duplicate payment records.
5. On success, Booking confirms the inventory hold and booking, then issues tickets through Ticket Service. A `booking.confirmed` event also supports asynchronous ticket issuance and recovery. Ticket issuance is idempotent per booking and seat.
6. Ticket Service creates one ticket per seat with a random verification code. The QR response encodes only that code. A `TICKET_VERIFIER` or `ADMIN` can verify a code; the transition from ACTIVE to USED is atomic, so subsequent scans are rejected.
7. Payment failure or booking cancellation releases the hold. Cancellation/refund events invalidate associated tickets.

RabbitMQ events use a transactional outbox table and consumer inbox deduplication. Delivery is at least once. The HTTP calls are retried on transient failures, and the event path provides recovery for business transitions that can safely be repeated. Redis is an optimization for event caching and seat contention only; database state remains authoritative.

Payments in this workflow are simulated. No actual card details are collected or transmitted.
