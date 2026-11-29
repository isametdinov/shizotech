# Testing and verification

## Service tests

Run the six Django test suites against isolated SQLite test databases:

```bash
bash scripts/run-tests.sh
```

Set `PYTHON=python` if the Python executable has another name. The runner disables background broker threads and uses test-only JWT and internal-service secrets. It does not connect to Docker, PostgreSQL, RabbitMQ, or Redis.

## Full stack QA

Start the Compose stack first, then run:

```bash
python scripts/qa-booking-flow.py
bash scripts/qa-service-isolation.sh --static
bash scripts/qa-service-isolation.sh
```

`qa-booking-flow.py` exercises the gateway checkout, failed payment compensation, QR issue, one-time verification, and refund flow. The isolation script's live checks require a running Docker daemon and a healthy Compose stack. Its static mode checks source and configuration contracts only.

## Current verification status

The tests are present in each service under its app's `tests/` directory. In this environment, the checked-in `.venv` references a Python executable that cannot be accessed, and Docker cannot connect to the Docker Engine named pipe. Therefore no runtime suite can honestly be reported as passed here. Run the commands above in an environment with Python 3.12+ and, for full-stack QA, Docker Compose v2.
