# CinemaLife

CinemaLife is a movie ticket booking platform. It includes customer accounts, movie and cinema management, seat selection, and a clearly labeled demo checkout. Demo bookings are stored in the current browser and no real payment is collected. The payment service is still a scaffold for a future payment provider.

## Start locally

1. Copy `.env.example` to `.env` and replace every placeholder password.
2. Run `docker compose up --build`.
3. Open the frontend at http://localhost:5173 and gateway at http://localhost:8000.
4. Check the gateway with `GET http://localhost:8000/health/` and services with `GET /ready/` under their API prefixes.

The frontend supports customer registration, login, movie search and details, seat selection, browser-only demo bookings, account ticket history, and an admin console for venues, movies, and seats. Movie and venue writes, and seat setup, require an account with the `ADMIN` role; see [docs/PROJECT_START.md](docs/PROJECT_START.md) for local role setup.

See [docs/PROJECT_START.md](docs/PROJECT_START.md), [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md), [docs/API_CONTRACTS.md](docs/API_CONTRACTS.md), and [docs/EVENT_CATALOG.md](docs/EVENT_CATALOG.md).

The services own separate databases and credentials. No service queries another service's database. See [`.env.example`](.env.example) for the local environment variable contract.
