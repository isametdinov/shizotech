from django.urls import include, path, re_path

from tickets.views import InternalBookingTicketCancelView, InternalTicketIssueView

from .views import health, ready, service_root

urlpatterns = [
    re_path(r"^health/?$", health),
    re_path(r"^ready/?$", ready),
    path("internal/tickets/issue/", InternalTicketIssueView.as_view(), name="internal-ticket-issue"),
    path("internal/tickets/bookings/<uuid:booking_id>/cancel/", InternalBookingTicketCancelView.as_view(), name="internal-booking-ticket-cancel"),
    path("api/", include("tickets.urls")),
    path("api/tickets/health/", health),
    path("api/tickets/ready/", ready),
    re_path(r".*", service_root),
]
