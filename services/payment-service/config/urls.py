from django.urls import include, path, re_path

from payments.views import InternalPaymentRefundView

from .views import health, ready, service_root

urlpatterns = [
    re_path(r"^health/?$", health),
    re_path(r"^ready/?$", ready),
    path("internal/payments/<uuid:payment_id>/refund/", InternalPaymentRefundView.as_view(), name="internal-payment-refund"),
    path("api/", include("payments.urls")),
    path("api/payments/health/", health),
    path("api/payments/ready/", ready),
    re_path(r".*", service_root),
]
