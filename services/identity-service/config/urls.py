from django.urls import include, path, re_path

from users.views import InternalUserDetailView

from .views import health, ready, service_root

urlpatterns = [
    re_path(r"^health/?$", health),
    re_path(r"^ready/?$", ready),
    path("internal/users/<uuid:id>/", InternalUserDetailView.as_view(), name="internal-user-detail"),
    path("api/auth/", include("users.urls")),
    path("api/auth/health/", health),
    path("api/auth/ready/", ready),
    re_path(r".*", service_root),
]
