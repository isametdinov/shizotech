from django.urls import include, path, re_path
from .views import health, ready, service_root

urlpatterns = [
    re_path(r".*health/?$", health),
    re_path(r".*ready/?$", ready),
    path("api/inventory/", include("inventory.urls")),
    re_path(r".*", service_root),
]
