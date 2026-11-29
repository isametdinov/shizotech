import logging

from clife.events import register_handler

from .services import BookingConflict, confirm_booking, fail_booking

logger = logging.getLogger(__name__)


def on_payment_succeeded(envelope):
    data = envelope.get("data") or {}
    booking_id = data.get("booking_id")
    if not booking_id:
        return
    try:
        confirm_booking(booking_id, payment_id=data.get("payment_id"), actor="payment-service")
    except BookingConflict as exc:
        # A duplicate or already-terminal booking is not retryable.
        logger.info("payment.succeeded ignored for booking=%s: %s", booking_id, exc.detail)


def on_payment_failed(envelope):
    data = envelope.get("data") or {}
    booking_id = data.get("booking_id")
    if not booking_id:
        return
    try:
        fail_booking(booking_id, reason=data.get("reason", "Payment failed."), payment_id=data.get("payment_id"))
    except BookingConflict as exc:
        logger.info("payment.failed ignored for booking=%s: %s", booking_id, exc.detail)


register_handler("payment.succeeded", on_payment_succeeded)
register_handler("payment.failed", on_payment_failed)
