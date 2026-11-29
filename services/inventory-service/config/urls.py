from django.urls import include, path, re_path

from inventory.views import (
    InternalEventValidateView,
    InternalHoldConfirmView,
    InternalHoldDetailView,
    InternalHoldReleaseView,
)

from .views import health, ready, service_root

urlpatterns = [
    re_path(r"^health/?$", health),
    re_path(r"^ready/?$", ready),
    path("internal/inventory/holds/<uuid:hold_id>/", InternalHoldDetailView.as_view(), name="internal-hold-detail"),
    path("internal/inventory/holds/<uuid:hold_id>/confirm/", InternalHoldConfirmView.as_view(), name="internal-hold-confirm"),
    path("internal/inventory/holds/<uuid:hold_id>/release/", InternalHoldReleaseView.as_view(), name="internal-hold-release"),
    path("internal/inventory/events/<uuid:event_id>/validate/", InternalEventValidateView.as_view(), name="internal-event-validate"),
    path("api/inventory/", include("inventory.urls")),
    path("api/inventory/health/", health),
    path("api/inventory/ready/", ready),
    re_path(r".*", service_root),
]
