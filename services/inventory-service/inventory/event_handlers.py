import logging

from clife.events import register_handler

from .models import SeatHold

logger = logging.getLogger(__name__)


def _release_from_event(envelope, reason):
    from .holds import release_hold

    data = envelope.get("data") or {}
    hold_id = data.get("hold_id")
    if not hold_id:
        return
    hold = SeatHold.objects.filter(pk=hold_id).exclude(status__in=(SeatHold.Status.RELEASED, SeatHold.Status.EXPIRED)).first()
    if hold is None:
        return
    release_hold(hold, reason=reason)
    logger.info("released hold %s after %s", hold_id, envelope.get("event_type"))


def on_booking_cancelled(envelope):
    _release_from_event(envelope, "booking_cancelled")


def on_booking_expired(envelope):
    _release_from_event(envelope, "booking_expired")


register_handler("booking.cancelled", on_booking_cancelled)
register_handler("booking.expired", on_booking_expired)
