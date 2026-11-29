"""Shared platform code for the CinemaLife Django microservices.

Each service installs this package as the ``clife`` Django app. It provides
database/JWT configuration helpers, role-based permissions, internal service
authentication, a resilient HTTP client, the transactional outbox and the
RabbitMQ publisher/consumer used for asynchronous business events.
"""

default_app_config = "clife.apps.ClifeConfig"
