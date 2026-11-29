# Implementation progress

The repository already contained substantial implementation work when resumed. This checklist records the state visible in source; it is not a claim that the full stack has passed runtime QA.

- [x] Six independent Django service projects and per-service database configuration.
- [x] Identity registration, login, refresh/logout, profile, role handling, and JWT key support.
- [x] Event/venue APIs, OMDb endpoints, event cache, and screening records.
- [x] Inventory seat maps, expiring holds, concurrency controls, and hold lifecycle.
- [x] Booking lifecycle, ownership, price snapshots, and internal service validation.
- [x] Mock payment provider, payment idempotency, failure, and refund APIs.
- [x] Ticket issuance, QR generation, ownership, and one-time verifier workflow.
- [x] React uses backend event, inventory, booking, payment, and ticket APIs; demo catalog removed.
- [x] Compose, Gunicorn entrypoints, gateway routes, secrets example, and database isolation setup.
- [x] Service API tests and gateway/isolation QA scripts exist.
- [x] Added a documented local test runner and booking workflow documentation.
- [x] Prevented services without handlers from consuming broker messages; bounded retry attempts now use an explicit retry header and dead-letter after the configured limit.
- [ ] Execute all six Django suites and fix any failures.
- [ ] Run Compose health checks, service isolation checks, and the end-to-end booking workflow against a live stack.
- [ ] Review event publishing call sites to ensure outbox rows are written inside the same database transaction as each state change.
- [ ] Confirm production deployment settings, secrets, TLS, and operational monitoring.

Runtime verification is currently blocked in this environment: the local virtualenv points to an inaccessible Python installation, and Docker cannot reach its engine. See [testing](./TESTING.md) for commands and required environment.
