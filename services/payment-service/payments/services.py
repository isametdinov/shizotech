import logging

from django.db import IntegrityError, transaction
from django.utils import timezone
from django.utils.dateparse import parse_datetime
from rest_framework.exceptions import APIException, NotFound, PermissionDenied

from clife.events import EVENT_NAMES, publish_event
from clife.http import UpstreamRejected, UpstreamServiceError, service_request

from .models import Payment, PaymentEvent
from .providers import get_provider

logger = logging.getLogger(__name__)


class PaymentConflict(APIException):
    status_code = 409
    default_detail = "This payment cannot be processed in its current state."
    default_code = "payment_conflict"


def fetch_booking(booking_id):
    try:
        return service_request("booking", "GET", f"internal/bookings/{booking_id}/")
    except UpstreamRejected as exc:
        raise NotFound("Booking not found.") from exc


def _record(payment, status, detail=""):
    PaymentEvent.objects.create(payment=payment, status=status, detail=detail[:300])


def _booking_expiry(booking):
    try:
        value = parse_datetime(booking.get("expires_at") or "")
    except (TypeError, ValueError):
        return None
    return value


def create_payment(customer_id, booking_id, simulate="success", idempotency_key="", correlation_id=None):
    key = (idempotency_key or f"booking:{booking_id}")[:120]
    existing = Payment.objects.filter(customer_id=customer_id, idempotency_key=key).first()
    if existing:
        return existing, False

    booking = fetch_booking(booking_id)
    if str(booking.get("customer_id")) != str(customer_id):
        raise PermissionDenied("This booking belongs to another customer.")
    if booking.get("status") != "PENDING":
        raise PaymentConflict(f"Booking is {str(booking.get('status')).lower()} and cannot be paid.")
    expires_at = _booking_expiry(booking)
    if expires_at and expires_at <= timezone.now():
        raise PaymentConflict("The booking has expired. Choose seats again.")

    # A booking can never be charged twice, even with a fresh idempotency key.
    already_paid = Payment.objects.filter(booking_id=booking_id, status=Payment.Status.SUCCEEDED).first()
    if already_paid:
        return already_paid, False

    try:
        with transaction.atomic():
            payment = Payment.objects.create(
                booking_id=booking_id,
                customer_id=customer_id,
                amount=booking["amount"],
                currency=booking.get("currency", "UZS"),
                status=Payment.Status.PENDING,
                provider="mock",
                idempotency_key=key,
                simulate=simulate,
            )
            _record(payment, Payment.Status.PENDING, "Payment created.")
            transaction.on_commit(lambda: publish_event(
                EVENT_NAMES["payment_initiated"],
                {"payment_id": str(payment.id), "booking_id": str(payment.booking_id), "amount": str(payment.amount), "currency": payment.currency},
                correlation_id=correlation_id,
            ))
    except IntegrityError:
        return Payment.objects.get(customer_id=customer_id, idempotency_key=key), False
    return process_payment(payment), True


def process_payment(payment, actor="customer"):
    if payment.status in (Payment.Status.SUCCEEDED, Payment.Status.REFUNDED, Payment.Status.CANCELLED):
        return payment
    if payment.status not in (Payment.Status.PENDING, Payment.Status.PROCESSING, Payment.Status.FAILED):
        raise PaymentConflict("This payment is not processable.")

    provider = get_provider()
    result = provider.charge(payment)
    with transaction.atomic():
        locked = Payment.objects.select_for_update().get(pk=payment.pk)
        if locked.status in (Payment.Status.SUCCEEDED, Payment.Status.REFUNDED):
            return locked
        locked.status = result.status
        locked.provider_reference = result.reference
        locked.failure_code = result.failure_code
        if result.status in (Payment.Status.SUCCEEDED, Payment.Status.FAILED):
            locked.processed_at = timezone.now()
        locked.save(update_fields=("status", "provider_reference", "failure_code", "processed_at", "updated_at"))
        _record(locked, locked.status, result.detail)
        if locked.status == Payment.Status.SUCCEEDED:
            transaction.on_commit(lambda: publish_event(
                EVENT_NAMES["payment_succeeded"],
                {
                    "payment_id": str(locked.id),
                    "booking_id": str(locked.booking_id),
                    "customer_id": str(locked.customer_id),
                    "amount": str(locked.amount),
                    "currency": locked.currency,
                    "provider_reference": locked.provider_reference,
                },
                correlation_id=str(locked.booking_id),
            ))
        elif locked.status == Payment.Status.FAILED:
            transaction.on_commit(lambda: publish_event(
                EVENT_NAMES["payment_failed"],
                {
                    "payment_id": str(locked.id),
                    "booking_id": str(locked.booking_id),
                    "customer_id": str(locked.customer_id),
                    "reason": result.detail or "Payment failed.",
                },
                correlation_id=str(locked.booking_id),
            ))

    if locked.status == Payment.Status.SUCCEEDED:
        try:
            service_request("booking", "POST", f"internal/bookings/{locked.booking_id}/payment-succeeded/", payload={"payment_id": str(locked.id)})
        except Exception as exc:
            # Compensation: never leave money marked as captured against a
            # booking that could not be confirmed.
            logger.warning("booking confirmation failed after capture payment_id=%s error=%s", locked.id, exc)
            with transaction.atomic():
                compensated = Payment.objects.select_for_update().get(pk=locked.pk)
                compensated.status = Payment.Status.REFUNDED
                compensated.refunded_at = timezone.now()
                compensated.failure_code = "booking_confirmation_failed"
                compensated.save(update_fields=("status", "refunded_at", "failure_code", "updated_at"))
                _record(compensated, Payment.Status.REFUNDED, "Automatic refund: booking confirmation failed.")
                transaction.on_commit(lambda: publish_event(
                    EVENT_NAMES["payment_refunded"],
                    {"payment_id": str(compensated.id), "booking_id": str(compensated.booking_id), "reason": "booking_confirmation_failed"},
                    correlation_id=str(compensated.booking_id),
                ))
            raise PaymentConflict("The payment was captured but the booking could not be confirmed; it has been refunded.") from exc
    elif locked.status == Payment.Status.FAILED:
        try:
            service_request("booking", "POST", f"internal/bookings/{locked.booking_id}/payment-failed/", payload={"payment_id": str(locked.id), "reason": result.detail})
        except Exception:
            logger.warning("could not notify booking %s about failed payment", locked.booking_id)
    logger.info("payment processed payment_id=%s status=%s booking_id=%s", locked.id, locked.status, locked.booking_id)
    return locked


def refund_payment(payment, actor="admin", reason="Refund requested.", notify_booking=True):
    with transaction.atomic():
        locked = Payment.objects.select_for_update().get(pk=payment.pk)
        if locked.status == Payment.Status.REFUNDED:
            return locked
        if locked.status != Payment.Status.SUCCEEDED:
            raise PaymentConflict("Only a succeeded payment can be refunded.")
        result = get_provider().refund(locked)
        locked.status = Payment.Status.REFUNDED
        locked.refunded_at = timezone.now()
        locked.provider_reference = result.reference or locked.provider_reference
        locked.save(update_fields=("status", "refunded_at", "provider_reference", "updated_at"))
        _record(locked, Payment.Status.REFUNDED, reason)
        transaction.on_commit(lambda: publish_event(
            EVENT_NAMES["payment_refunded"],
            {"payment_id": str(locked.id), "booking_id": str(locked.booking_id), "amount": str(locked.amount), "reason": reason},
            correlation_id=str(locked.booking_id),
        ))
    if notify_booking:
        try:
            service_request("booking", "POST", f"internal/bookings/{locked.booking_id}/cancel/", payload={"reason": reason, "actor": actor})
        except Exception:
            logger.warning("refund recorded but booking %s was not cancelled", locked.booking_id)
    return locked
