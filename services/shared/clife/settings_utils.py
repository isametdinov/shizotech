import os
from datetime import timedelta

DEFAULT_ACCESS_MINUTES = 15
DEFAULT_REFRESH_DAYS = 1


def read_secret(value_env: str, path_env: str) -> str:
    """Read a secret from an environment variable or a mounted file."""
    value = os.environ.get(value_env)
    if value:
        return value.replace("\\n", "\n")
    path = os.environ.get(path_env)
    if path and os.path.exists(path):
        with open(path, "r", encoding="utf-8") as secret_file:
            return secret_file.read()
    return ""


def _public_key_from_private(private_pem: str) -> str:
    try:
        from cryptography.hazmat.primitives import serialization
        from cryptography.hazmat.primitives.serialization import load_pem_private_key

        key = load_pem_private_key(private_pem.encode("utf-8"), password=None)
        return key.public_key().public_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PublicFormat.SubjectPublicKeyInfo,
        ).decode("utf-8")
    except Exception:
        return ""


def build_simple_jwt_settings(secret_key: str) -> dict:
    """Build SimpleJWT settings.

    Identity holds the private key and signs RS256 tokens. Every other service
    only receives the public key, so no downstream service can mint tokens.
    When keys are not provisioned the services fall back to the shared HMAC
    key so local development and the test suite keep working.
    """
    private_key = read_secret("JWT_PRIVATE_KEY", "JWT_PRIVATE_KEY_PATH")
    public_key = read_secret("JWT_PUBLIC_KEY", "JWT_PUBLIC_KEY_PATH")
    shared_key = os.environ.get("JWT_SIGNING_KEY", "")
    config = {
        "ACCESS_TOKEN_LIFETIME": timedelta(minutes=int(os.environ.get("JWT_ACCESS_MINUTES", DEFAULT_ACCESS_MINUTES))),
        "REFRESH_TOKEN_LIFETIME": timedelta(days=int(os.environ.get("JWT_REFRESH_DAYS", DEFAULT_REFRESH_DAYS))),
        "ROTATE_REFRESH_TOKENS": True,
        "BLACKLIST_AFTER_ROTATION": True,
        "UPDATE_LAST_LOGIN": True,
        "AUTH_HEADER_TYPES": ("Bearer",),
    }
    if private_key:
        config["ALGORITHM"] = "RS256"
        config["SIGNING_KEY"] = private_key
        config["VERIFYING_KEY"] = public_key or _public_key_from_private(private_key)
    elif public_key:
        config["ALGORITHM"] = "RS256"
        config["SIGNING_KEY"] = None
        config["VERIFYING_KEY"] = public_key
    else:
        config["ALGORITHM"] = "HS256"
        config["SIGNING_KEY"] = shared_key or secret_key
    return config


def database_settings(default_name: str, default_user: str) -> dict:
    """PostgreSQL in Docker, optional SQLite for local verification."""
    if os.environ.get("DATABASE_ENGINE", "postgresql").lower() == "sqlite":
        return {
            "default": {
                "ENGINE": "django.db.backends.sqlite3",
                "NAME": os.environ.get("SQLITE_PATH", f"db-{default_name}.sqlite3"),
                "OPTIONS": {"timeout": 20},
            }
        }
    return {
        "default": {
            "ENGINE": "django.db.backends.postgresql",
            "NAME": os.environ.get("DB_NAME", default_name),
            "USER": os.environ.get("DB_USER", default_user),
            "PASSWORD": os.environ.get("DB_PASSWORD", ""),
            "HOST": os.environ.get("POSTGRES_HOST", "localhost"),
            "PORT": os.environ.get("POSTGRES_PORT", "5432"),
            "CONN_MAX_AGE": 60,
        }
    }


def cache_settings() -> dict:
    """Redis cache when configured, otherwise a process-local cache."""
    redis_url = os.environ.get("REDIS_URL", "")
    if redis_url:
        return {
            "default": {
                "BACKEND": "django_redis.cache.RedisCache",
                "LOCATION": redis_url,
                "OPTIONS": {
                    "CLIENT_CLASS": "django_redis.client.DefaultClient",
                    "SOCKET_CONNECT_TIMEOUT": 2,
                    "SOCKET_TIMEOUT": 2,
                    "IGNORE_EXCEPTIONS": True,
                },
                "KEY_PREFIX": os.environ.get("SERVICE_NAME", "cinemalife"),
                "TIMEOUT": 300,
            }
        }
    return {"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache", "LOCATION": "cinemalife-local"}}


def service_urls() -> dict:
    """Internal base URLs used for synchronous service-to-service calls."""
    return {
        "identity": os.environ.get("IDENTITY_SERVICE_URL", "http://identity-service:8000"),
        "event": os.environ.get("EVENT_SERVICE_URL", "http://event-service:8000"),
        "inventory": os.environ.get("INVENTORY_SERVICE_URL", "http://inventory-service:8000"),
        "booking": os.environ.get("BOOKING_SERVICE_URL", "http://booking-service:8000"),
        "payment": os.environ.get("PAYMENT_SERVICE_URL", "http://payment-service:8000"),
        "ticket": os.environ.get("TICKET_SERVICE_URL", "http://ticket-service:8000"),
    }


def logging_settings(service_name: str) -> dict:
    return {
        "version": 1,
        "disable_existing_loggers": False,
        "filters": {"correlation": {"()": "clife.logging.CorrelationIdFilter"}},
        "formatters": {
            "default": {
                "format": f"%(asctime)s {service_name} %(levelname)s [%(correlation_id)s] %(name)s: %(message)s",
            }
        },
        "handlers": {
            "console": {"class": "logging.StreamHandler", "filters": ["correlation"], "formatter": "default"},
        },
        "root": {"handlers": ["console"], "level": os.environ.get("LOG_LEVEL", "INFO")},
        "loggers": {
            "django": {"handlers": ["console"], "level": os.environ.get("DJANGO_LOG_LEVEL", "INFO"), "propagate": False},
            "clife": {"handlers": ["console"], "level": os.environ.get("LOG_LEVEL", "INFO"), "propagate": False},
        },
    }
