import os

from clife.settings_utils import (
    build_simple_jwt_settings,
    cache_settings,
    database_settings,
    logging_settings,
    service_urls,
)

SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY", "local-only-inventory-secret")
DEBUG = os.environ.get("DJANGO_DEBUG", "false").lower() == "true"
ALLOWED_HOSTS = [host for host in os.environ.get("ALLOWED_HOSTS", "*").split(",") if host]
SERVICE_NAME = os.environ.get("SERVICE_NAME", "inventory-service")
ROOT_URLCONF = "config.urls"
INSTALLED_APPS = ["django.contrib.contenttypes", "django.contrib.auth", "rest_framework", "clife", "inventory"]
MIDDLEWARE = ["django.middleware.security.SecurityMiddleware", "clife.logging.CorrelationIdMiddleware"]
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
DATABASES = database_settings("inventory_db", "inventory_user")
CACHES = cache_settings()
REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": ["rest_framework_simplejwt.authentication.JWTStatelessUserAuthentication"],
    "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.IsAuthenticatedOrReadOnly"],
    "DEFAULT_RENDERER_CLASSES": ["rest_framework.renderers.JSONRenderer"],
}
SIMPLE_JWT = build_simple_jwt_settings(SECRET_KEY)
SERVICE_URLS = service_urls()
INTERNAL_SERVICE_TOKEN = os.environ.get("INTERNAL_SERVICE_TOKEN", "")
RABBITMQ_URL = os.environ.get("RABBITMQ_URL", "")
REDIS_URL = os.environ.get("REDIS_URL", "")
EVENT_QUEUE = "inventory-service.events"
EVENT_ROUTING_KEYS = ["booking.cancelled", "booking.expired"]
EVENT_HANDLERS = "inventory.event_handlers"
SEAT_HOLD_SECONDS = int(os.environ.get("SEAT_HOLD_SECONDS", "600"))
MAX_SEATS_PER_HOLD = int(os.environ.get("MAX_SEATS_PER_HOLD", "8"))
HOLD_EXPIRY_INTERVAL = int(os.environ.get("HOLD_EXPIRY_INTERVAL", "15"))
OUTBOX_POLL_SECONDS = float(os.environ.get("OUTBOX_POLL_SECONDS", "2"))
LOGGING = logging_settings(SERVICE_NAME)
