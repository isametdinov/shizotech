import os
from pathlib import Path

SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY", "local-only-event-secret")
DEBUG = os.environ.get("DJANGO_DEBUG", "false").lower() == "true"
ALLOWED_HOSTS = ["*"]
ROOT_URLCONF = "config.urls"
INSTALLED_APPS = ["django.contrib.contenttypes", "django.contrib.auth", "rest_framework", "events"]
MIDDLEWARE = ["django.middleware.security.SecurityMiddleware"]
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
MEDIA_ROOT = os.environ.get("MEDIA_ROOT", str(Path(__file__).resolve().parent.parent / "media"))
MEDIA_URL = "/media/"
PUBLIC_API_URL = os.environ.get("PUBLIC_API_URL", "http://localhost:8000/")
OMDB_API_KEY = os.environ.get("OMDB_API_KEY", "")
OMDB_API_BASE_URL = os.environ.get("OMDB_API_BASE_URL", "https://www.omdbapi.com/")
OMDB_API_TIMEOUT = float(os.environ.get("OMDB_API_TIMEOUT", "8"))
DATABASES = {"default": {
    "ENGINE": "django.db.backends.postgresql",
    "NAME": os.environ.get("DB_NAME", "event_db"),
    "USER": os.environ.get("DB_USER", "event_user"),
    "PASSWORD": os.environ.get("DB_PASSWORD", ""),
    "HOST": os.environ.get("POSTGRES_HOST", "localhost"),
    "PORT": os.environ.get("POSTGRES_PORT", "5432"),
    "CONN_MAX_AGE": 60,
}}
REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": ["rest_framework_simplejwt.authentication.JWTStatelessUserAuthentication"],
    "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.IsAuthenticatedOrReadOnly"],
}
SIMPLE_JWT = {"SIGNING_KEY": os.environ.get("JWT_SIGNING_KEY", SECRET_KEY)}
