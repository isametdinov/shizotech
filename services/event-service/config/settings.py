import os
from pathlib import Path

from clife.settings_utils import (
    build_simple_jwt_settings,
    cache_settings,
    database_settings,
    logging_settings,
    service_urls,
)

SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY", "local-only-event-secret")
DEBUG = os.environ.get("DJANGO_DEBUG", "false").lower() == "true"
ALLOWED_HOSTS = [host for host in os.environ.get("ALLOWED_HOSTS", "*").split(",") if host]
SERVICE_NAME = os.environ.get("SERVICE_NAME", "event-service")
ROOT_URLCONF = "config.urls"
INSTALLED_APPS = ["django.contrib.contenttypes", "django.contrib.auth", "rest_framework", "clife", "events"]
MIDDLEWARE = ["django.middleware.security.SecurityMiddleware", "clife.logging.CorrelationIdMiddleware"]
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
MEDIA_ROOT = os.environ.get("MEDIA_ROOT", str(Path(__file__).resolve().parent.parent / "media"))
MEDIA_URL = "/media/"
PUBLIC_API_URL = os.environ.get("PUBLIC_API_URL", "http://localhost:8000/")
OMDB_API_KEY = os.environ.get("OMDB_API_KEY", "")
OMDB_API_BASE_URL = os.environ.get("OMDB_API_BASE_URL", "https://www.omdbapi.com/")
OMDB_API_TIMEOUT = float(os.environ.get("OMDB_API_TIMEOUT", "8"))
DEMO_MODE = os.environ.get("DEMO_MODE", "false").lower() == "true"
DATABASES = database_settings("event_db", "event_user")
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
EVENT_QUEUE = "event-service.events"
EVENT_ROUTING_KEYS = []
EVENT_HANDLERS = ""
OUTBOX_POLL_SECONDS = float(os.environ.get("OUTBOX_POLL_SECONDS", "2"))
LOGGING = logging_settings(SERVICE_NAME)
