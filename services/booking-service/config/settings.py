import os

from clife.settings_utils import (
    build_simple_jwt_settings,
    cache_settings,
    database_settings,
    logging_settings,
    service_urls,
)

SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY", "local-only-booking-secret")
DEBUG = os.environ.get("DJANGO_DEBUG", "false").lower() == "true"
ALLOWED_HOSTS = [host for host in os.environ.get("ALLOWED_HOSTS", "*").split(",") if host]
SERVICE_NAME = os.environ.get("SERVICE_NAME", "booking-service")
ROOT_URLCONF = "config.urls"
INSTALLED_APPS = ["django.contrib.contenttypes", "django.contrib.auth", "rest_framework", "clife", "bookings"]
MIDDLEWARE = ["django.middleware.security.SecurityMiddleware", "clife.logging.CorrelationIdMiddleware"]
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
DATABASES = database_settings("booking_db", "booking_user")
CACHES = cache_settings()
REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": ["rest_framework_simplejwt.authentication.JWTStatelessUserAuthentication"],
    "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.IsAuthenticated"],
    "DEFAULT_RENDERER_CLASSES": ["rest_framework.renderers.JSONRenderer"],
    "DEFAULT_PAGINATION_CLASS": "rest_framework.pagination.PageNumberPagination",
    "PAGE_SIZE": 20,
}
SIMPLE_JWT = build_simple_jwt_settings(SECRET_KEY)
SERVICE_URLS = service_urls()
INTERNAL_SERVICE_TOKEN = os.environ.get("INTERNAL_SERVICE_TOKEN", "")
RABBITMQ_URL = os.environ.get("RABBITMQ_URL", "")
REDIS_URL = os.environ.get("REDIS_URL", "")
EVENT_QUEUE = "booking-service.events"
EVENT_ROUTING_KEYS = ["payment.succeeded", "payment.failed"]
EVENT_HANDLERS = "bookings.event_handlers"
BOOKING_EXPIRY_INTERVAL = int(os.environ.get("BOOKING_EXPIRY_INTERVAL", "20"))
OUTBOX_POLL_SECONDS = float(os.environ.get("OUTBOX_POLL_SECONDS", "2"))
LOGGING = logging_settings(SERVICE_NAME)
