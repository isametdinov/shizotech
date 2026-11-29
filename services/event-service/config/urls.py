from django.conf import settings
from django.urls import include, path, re_path
from django.views.static import serve
from .views import health, ready, service_root

urlpatterns = [
    re_path(r".*health/?$", health),
    re_path(r".*ready/?$", ready),
    re_path(r"^media/(?P<path>.*)$", serve, {"document_root": settings.MEDIA_ROOT}),
    path("api/", include("events.urls")),
    re_path(r".*", service_root),
]
