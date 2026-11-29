# Project start

## Current milestone

CinemaLife provides a React/Vite frontend, six independent Django projects, isolated PostgreSQL databases and roles, RabbitMQ, Redis, an Nginx API gateway, health endpoints, and initial API/event contracts. Identity registration/login, movie and venue management, seat availability, and a browser-only demo checkout are implemented. Demo bookings are stored in local browser storage; no real payment is taken, and the payment service remains a scaffold.

## Local setup

1. Copy `.env.example` to `.env`; change the local placeholder credentials.
2. Set `OMDB_API_KEY` in `.env`; it is passed only to the Event service and never to browser code.
3. Run `docker compose up --build`.
4. Use `http://localhost:5173` for the frontend, `http://localhost:8000` for the gateway, and `http://localhost:15672` for RabbitMQ management.
5. The gateway `/health/` endpoint reports gateway health. Each routed service responds to `/health/` and `/ready/`; readiness checks its owned PostgreSQL database.
6. To grant an account event and inventory management access during local development, register it first, then run `docker compose exec identity-service python manage.py shell -c "from users.models import User; User.objects.filter(username='YOUR_USERNAME').update(role='ADMIN')"`. Sign in again so the new role is included in the JWT.

The frontend supports customer accounts, movie search and details, seat selection, local demo bookings, and admin tools for venues, movie details, poster uploads, visibility, and seat maps. Admins can generate sections with 1–6 rows and 10 seats per row; generation preserves existing seats. Uploaded posters are stored in the persistent `event_media` volume and served through the gateway at `/media/`. Demo checkout simulates a successful booking in the browser and never collects card details or charges money. Nginx routes `/api/auth/*`, `/api/events/*`, `/api/venues/*`, `/api/inventory/*`, `/api/bookings/*`, `/api/payments/*`, and `/api/tickets/*` to their owning services while preserving the public path.

## Service map

| Service | Database | API prefix | Initial ownership |
| --- | --- | --- | --- |
| Identity | `identity_db` | `/api/auth/` | identities and permissions |
| Event | `event_db` | `/api/events/`, `/api/venues/` | event and venue information |
| Inventory | `inventory_db` | `/api/inventory/` | seats and temporary holds |
| Booking | `booking_db` | `/api/bookings/` | booking lifecycle and Saga |
| Payment | `payment_db` | `/api/payments/` | payment records and refunds |
| Ticket | `ticket_db` | `/api/tickets/` | ticket generation and validation |

Each service has its own settings, dependency pins, Dockerfile, and database credentials. Cross-service IDs are UUID values; cross-service Django foreign keys are prohibited.

## OMDb movie search

The Event service proxies OMDb over HTTPS. The home page automatically loads a 20-film showcase from `GET /api/movies/featured/`; it also supports title search at `GET /api/movies/search/?query={title}` and details at `GET /api/movies/{imdb_id}/`. Featured IDs are curated in the backend, while each movie title, poster, rating, and synopsis is fetched from OMDb. The featured response is cached for six hours. Set `OMDB_API_KEY` in `.env`; the key is only sent from the backend to OMDb and is not exposed to Vite/browser code. OMDb has no general popular, upcoming, or all-movies feed, so the 20-film showcase uses a curated set of IMDb IDs. OMDb metadata does not create CinemaLife screenings or seats; those remain CinemaLife event data.
