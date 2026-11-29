# Inventory Service

Owns physical seat records and availability by event UUID. Public users can query seats by `event_id`; users with the `ADMIN` role can manage seat records. Temporary holds are reserved for the booking milestone. See [API contracts](../../docs/API_CONTRACTS.md).
