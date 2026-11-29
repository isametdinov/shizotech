# Architecture

The frontend calls one public API gateway. Nginx routes requests to six independently deployable Django services. Each service owns its data and accesses only its own PostgreSQL database and role. RabbitMQ is the asynchronous event broker; Redis is reserved for cache and temporary coordination. Neither replaces database constraints or idempotency controls.

```mermaid
flowchart LR
  Browser[React frontend] --> Gateway[Nginx API gateway]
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
  Identity -. events .-> Rabbit[(RabbitMQ)]
  Event -. events .-> Rabbit
  Inventory -. events .-> Rabbit
  Booking -. events .-> Rabbit
  Payment -. events .-> Rabbit
  Ticket -. events .-> Rabbit
  Inventory --> Redis[(Redis)]
```

Local Compose runs separate database roles and databases on one PostgreSQL server. Production should use managed secrets, HTTPS, restricted network access, and independently deployable service images. Services enforce their own authorization; the gateway is routing infrastructure, not an authorization boundary.
