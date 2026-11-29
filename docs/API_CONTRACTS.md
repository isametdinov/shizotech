# API contracts

## Conventions

- JSON request and response bodies use UTF-8.
- Resource identifiers crossing service boundaries are UUIDs; consumers treat them as opaque values.
- Gateway API prefixes are documented in [PROJECT_START.md](./PROJECT_START.md). The gateway preserves the public path when forwarding.
- Django REST Framework validation and permission responses are used for implemented endpoints; a shared error envelope remains a later contract decision.
- The gateway adds `X-Request-ID`. Clients may send `X-Correlation-ID`; the gateway forwards it to services.
- Authentication-required endpoints use `Authorization: Bearer <access-token>`. Each service validates the signed token and permissions itself.
- Local browser development is allowed from `http://localhost:5173`; production CORS origins must be explicitly configured for the deployment.
- Local development uses one shared HMAC signing key (`JWT_SIGNING_KEY`) so services can validate tokens without calling Identity. Production should move to asymmetric signing with a public verification key per the security requirements.

## Initial endpoint ownership

| Method | Path | Owner | Behavior |
| --- | --- | --- | --- |
| GET | `/health/` | each service / gateway | liveness response |
| GET | `/ready/` | each service | database connectivity readiness |
| POST | `/api/auth/register/` | Identity | create customer account |
| POST | `/api/auth/login/` | Identity | issue access and refresh JWTs |
| POST | `/api/auth/refresh/` | Identity | refresh token rotation |
| POST | `/api/auth/logout/` | Identity | revoke submitted refresh token |
| GET/PATCH | `/api/auth/profile/` | Identity | current customer profile |
| GET/POST | `/api/events/` | Event | published event list; admin writes |
| GET | `/api/movies/featured/` | Event | 20 curated movie IDs with current details and posters from OMDb |
| GET | `/api/movies/?query={title}` | Event | OMDb title search |
| GET | `/api/movies/search/?query={title}` | Event | OMDb title search alias |
| GET | `/api/movies/{imdb_id}/` | Event | OMDb movie details |
| GET/POST | `/api/venues/` | Event | venue list; admin writes |
| GET/POST | `/api/inventory/seats/?event_id={uuid}` | Inventory | seat availability; admin writes |
| POST | `/api/inventory/holds/` | Inventory | reserved |
| GET/POST | `/api/bookings/` | Booking | reserved |
| POST | `/api/payments/` | Payment | reserved |
| GET | `/api/tickets/` | Ticket | reserved |
| POST | `/api/tickets/validate/` | Ticket | reserved |

Booking, payment, ticket, and temporary seat-hold endpoints remain contract placeholders for later milestones.
