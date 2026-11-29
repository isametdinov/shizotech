from django.urls import include, path, re_path

from bookings.views import (
    InternalBookingCancelView,
    InternalBookingDetailView,
    InternalPaymentFailedView,
    InternalPaymentSucceededView,
    InternalTicketRetryView,
)

from .views import health, ready, service_root

urlpatterns = [
    re_path(r"^health/?$", health),
    re_path(r"^ready/?$", ready),
    path("internal/bookings/<uuid:booking_id>/", InternalBookingDetailView.as_view(), name="internal-booking-detail"),
    path("internal/bookings/<uuid:booking_id>/payment-succeeded/", InternalPaymentSucceededView.as_view()),
    path("internal/bookings/<uuid:booking_id>/payment-failed/", InternalPaymentFailedView.as_view()),
    path("internal/bookings/<uuid:booking_id>/cancel/", InternalBookingCancelView.as_view()),
    path("internal/bookings/<uuid:booking_id>/tickets/", InternalTicketRetryView.as_view()),
    path("api/", include("bookings.urls")),
    path("api/bookings/health/", health),
    path("api/bookings/ready/", ready),
    re_path(r".*", service_root),
]
