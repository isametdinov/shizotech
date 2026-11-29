import logging
from datetime import date, time
from decimal import Decimal

from django.db import IntegrityError, transaction
from django.utils import timezone
from rest_framework.exceptions import APIException, NotFound, PermissionDenied

from clife.events import EVENT_NAMES, publish_event
from clife.http import UpstreamRejected, UpstreamServiceError, service_request

from .models import Booking, BookingStatusEvent

logger = logging.getLogger(__name__)


class BookingConflict(APIException):
    status_code = 409
    default_detail = "This booking cannot be changed in its current state."
    default_code = "booking_conflict"


def _call(service, method, path, payload=None):
    try:
        return service_request(service, method, path, payload=payload)
    except UpstreamRejected as exc:
        raise BookingConflict(exc.detail) from exc


def fetch_hold(hold_id):
    try:
        return _call("inventory", "GET", f"internal/inventory/holds/{hold_id}/")
    except UpstreamRejected as exc:
        raise NotFound("Seat hold not found.") from exc


def fetch_event(event_id):
    try:
        return _call("event", "GET", f"internal/events/{event_id}/")
    except UpstreamRejected as exc:
        raise NotFound("Event not found.") from exc


def _parse_event_time(payload):
    event_date = date.fromisoformat(payload["event_date"]) if payload.get("event_date") else None
    start_time = None
    if payload.get("start_time"):
        try:
            start_time = time.fromisoformat(payload["start_time"])
        except ValueError:
            start_time = None
    return event_date, start_time


def _record(booking, status, detail, actor):
    BookingStatusEvent.objects.create(booking=booking, status=status, detail=detail[:300], actor=actor)


def create_booking(customer_id, hold_id, correlation_id=None):
    """Create a pending booking from an inventory hold.

    The inventory hold owns the seats and their expiry; the event service owns
    the price. Booking only stores a snapshot and never trusts a price or seat
    selection sent by the browser.
    """
    existing = Booking.objects.filter(hold_id=hold_id).first()
    if existing:
        if str(existing.customer_id) != str(customer_id):
            raise PermissionDenied("This hold belongs to another customer.")
        return existing, False

    hold = fetch_hold(hold_id)
    if str(hold.get("user_id")) != str(customer_id):
        raise PermissionDenied("This seat hold belongs to another customer.")
    if hold.get("status") != "HELD" or not hold.get("is_active"):
        raise BookingConflict("The seat hold is no longer active. Choose seats again.")

    event = fetch_event(hold["event_id"])
    if not event.get("is_bookable"):
        raise BookingConflict("This event is not open for booking.")

    unit_price = Decimal(str(event["base_price"]))
    seat_ids = [str(seat_id) for seat_id in hold.get("seat_ids", [])]
    if not seat_ids:
        raise BookingConflict("The seat hold contains no seats.")
    total_price = unit_price * len(seat_ids)
    labels = [seat.get("label") or "Seat" for seat in hold.get("seats", [])]
    event_date, start_time = _parse_event_time(event)

    try:
        with transaction.atomic():
            booking = Booking.objects.create(
                customer_id=customer_id,
                event_id=hold["event_id"],
                hold_id=hold_id,
                seat_ids=seat_ids,
                seat_labels=labels,
                event_title=event.get("title", "")[:250],
                event_date=event_date,
                start_time=start_time,
                venue_name=(event.get("venue_name") or "")[:200],
                unit_price=unit_price,
                total_price=total_price,
                currency=event.get("currency", "UZS"),
                expires_at=hold["expires_at"],
            )
            _record(booking, Booking.Status.PENDING, "Booking created from seat hold.", "customer")
            transaction.on_commit(lambda: publish_event(
                EVENT_NAMES["booking_created"],
                {
                    "booking_id": str(booking.id),
                    "customer_id": str(booking.customer_id),
                    "event_id": str(booking.event_id),
                    "hold_id": str(booking.hold_id),
                    "seat_ids": booking.seat_ids,
                    "total_price": str(booking.total_price),
                    "currency": booking.currency,
                    "expires_at": booking.expires_at.isoformat(),
                },
                correlation_id=correlation_id,
            ))
    except IntegrityError:
        booking = Booking.objects.get(hold_id=hold_id)
        if str(booking.customer_id) != str(customer_id):
            raise PermissionDenied("This hold belongs to another customer.")
        return booking, False
    logger.info("booking created booking_id=%s hold_id=%s total=%s", booking.id, hold_id, total_price)
    return booking, True


def confirm_booking(booking_id, payment_id=None, actor="payment-service"):
    booking = Booking.objects.filter(pk=booking_id).first()
    if booking is None:
        raise NotFound("Booking not found.")
    if booking.status == Booking.Status.CONFIRMED:
        return booking
    if booking.status != Booking.Status.PENDING:
        raise BookingConflict(f"Booking is {booking.status.lower()} and cannot be confirmed.")
    if booking.expires_at <= timezone.now():
        with transaction.atomic():
            locked = Booking.objects.select_for_update().get(pk=booking_id)
            if locked.status == Booking.Status.PENDING:
                locked.status = Booking.Status.EXPIRED
                locked.failure_reason = "Booking hold expired before payment confirmation."
                locked.save(update_fields=("status", "failure_reason", "updated_at"))
                _record(locked, Booking.Status.EXPIRED, locked.failure_reason, "system")
                transaction.on_commit(lambda: publish_event(
                    EVENT_NAMES["booking_expired"],
                    {"booking_id": str(locked.id), "hold_id": str(locked.hold_id), "customer_id": str(locked.customer_id)},
                    correlation_id=str(locked.id),
                ))
        raise BookingConflict("The booking expired before payment completed. Choose seats again.")

    try:
        _call("inventory", "POST", f"internal/inventory/holds/{booking.hold_id}/confirm/")
    except Exception as exc:
        logger.warning("inventory confirmation failed booking_id=%s error=%s", booking_id, exc)
        with transaction.atomic():
            locked = Booking.objects.select_for_update().get(pk=booking_id)
            if locked.status == Booking.Status.PENDING:
                locked.status = Booking.Status.FAILED
                locked.failure_reason = "Seats could not be confirmed."
                locked.save(update_fields=("status", "failure_reason", "updated_at"))
                _record(locked, Booking.Status.FAILED, locked.failure_reason, "inventory-service")
                transaction.on_commit(lambda: publish_event(
                    EVENT_NAMES["booking_cancelled"],
                    {"booking_id": str(locked.id), "hold_id": str(locked.hold_id), "reason": "inventory_confirmation_failed"},
                    correlation_id=str(locked.id),
                ))
        try:
            _call("inventory", "POST", f"internal/inventory/holds/{booking.hold_id}/release/", {"reason": "confirmation_failed"})
        except Exception:
            logger.exception("could not release hold %s after failed confirmation", booking.hold_id)
        raise BookingConflict("The selected seats could not be confirmed. Please choose seats again.") from exc

    with transaction.atomic():
        locked = Booking.objects.select_for_update().get(pk=booking_id)
        if locked.status == Booking.Status.CONFIRMED:
            return locked
        if locked.status != Booking.Status.PENDING:
            raise BookingConflict(f"Booking is {locked.status.lower()} and cannot be confirmed.")
        locked.status = Booking.Status.CONFIRMED
        locked.confirmed_at = timezone.now()
        if payment_id:
            locked.payment_id = payment_id
        locked.save(update_fields=("status", "confirmed_at", "payment_id", "updated_at"))
        _record(locked, Booking.Status.CONFIRMED, "Payment confirmed and seats reserved.", actor)
        transaction.on_commit(lambda: publish_event(
            EVENT_NAMES["booking_confirmed"],
            {
                "booking_id": str(locked.id),
                "customer_id": str(locked.customer_id),
                "event_id": str(locked.event_id),
                "hold_id": str(locked.hold_id),
                "payment_id": str(locked.payment_id) if locked.payment_id else None,
                "seat_ids": locked.seat_ids,
                "seat_labels": locked.seat_labels,
                "event_title": locked.event_title,
                "event_date": locked.event_date.isoformat() if locked.event_date else None,
                "start_time": locked.start_time.isoformat() if locked.start_time else None,
                "venue_name": locked.venue_name,
            },
            correlation_id=str(locked.id),
        ))
    issue_tickets(locked)
    logger.info("booking confirmed booking_id=%s payment_id=%s", booking_id, payment_id)
    return locked


def issue_tickets(booking):
    """Best-effort synchronous ticket issue; the event consumer is the retry path."""
    payload = {
        "booking_id": str(booking.id),
        "customer_id": str(booking.customer_id),
        "event_id": str(booking.event_id),
        "event_title": booking.event_title,
        "event_date": booking.event_date.isoformat() if booking.event_date else None,
        "start_time": booking.start_time.isoformat() if booking.start_time else None,
        "venue_name": booking.venue_name,
        "seats": [
            {"seat_id": str(seat_id), "label": (booking.seat_labels[index] if index < len(booking.seat_labels) else "Seat")}
            for index, seat_id in enumerate(booking.seat_ids)
        ],
    }
    try:
        return service_request("ticket", "POST", "internal/tickets/issue/", payload=payload)
    except Exception:
        logger.exception("ticket issue failed booking_id=%s; booking.confirmed is the retry path", booking.id)
        return None


def fail_booking(booking_id, reason="Payment failed.", payment_id=None):
    with transaction.atomic():
        booking = Booking.objects.select_for_update().filter(pk=booking_id).first()
        if booking is None:
            raise NotFound("Booking not found.")
        if booking.status in (Booking.Status.FAILED, Booking.Status.CANCELLED, Booking.Status.EXPIRED):
            return booking
        if booking.status == Booking.Status.CONFIRMED:
            raise BookingConflict("A confirmed booking cannot be marked failed.")
        booking.status = Booking.Status.FAILED
        booking.failure_reason = reason[:300]
        if payment_id:
            booking.payment_id = payment_id
        booking.save(update_fields=("status", "failure_reason", "payment_id", "updated_at"))
        _record(booking, Booking.Status.FAILED, reason, "payment-service")
        transaction.on_commit(lambda: publish_event(
            EVENT_NAMES["booking_cancelled"],
            {"booking_id": str(booking.id), "hold_id": str(booking.hold_id), "reason": "payment_failed"},
            correlation_id=str(booking.id),
        ))
    try:
        _call("inventory", "POST", f"internal/inventory/holds/{booking.hold_id}/release/", {"reason": "payment_failed"})
    except Exception:
        logger.warning("hold release after failed payment deferred to event consumer hold_id=%s", booking.hold_id)
    return booking


def cancel_booking(booking, actor, reason="Cancelled by customer.", allow_confirmed=False):
    with transaction.atomic():
        locked = Booking.objects.select_for_update().get(pk=booking.pk)
        if locked.status in (Booking.Status.CANCELLED, Booking.Status.EXPIRED):
            return locked
        if locked.status == Booking.Status.CONFIRMED and not allow_confirmed:
            raise PermissionDenied("A confirmed booking can only be cancelled by an administrator.")
        if locked.status == Booking.Status.FAILED:
            raise BookingConflict("A failed booking cannot be cancelled.")
        locked.status = Booking.Status.CANCELLED
        locked.cancelled_at = timezone.now()
        locked.failure_reason = reason[:300]
        locked.save(update_fields=("status", "cancelled_at", "failure_reason", "updated_at"))
        _record(locked, Booking.Status.CANCELLED, reason, actor)
        transaction.on_commit(lambda: publish_event(
            EVENT_NAMES["booking_cancelled"],
            {
                "booking_id": str(locked.id),
                "hold_id": str(locked.hold_id),
                "customer_id": str(locked.customer_id),
                "reason": reason,
            },
            correlation_id=str(locked.id),
        ))
    try:
        _call("inventory", "POST", f"internal/inventory/holds/{locked.hold_id}/release/", {"reason": reason})
    except Exception:
        logger.warning("inventory release after cancellation deferred to event consumer hold_id=%s", locked.hold_id)
    return locked


def expire_pending_bookings(now=None):
    now = now or timezone.now()
    ids = list(Booking.objects.filter(status=Booking.Status.PENDING, expires_at__lte=now).values_list("id", flat=True))
    expired = 0
    for booking_id in ids:
        with transaction.atomic():
            booking = Booking.objects.select_for_update().filter(pk=booking_id, status=Booking.Status.PENDING).first()
            if booking is None or booking.expires_at > now:
                continue
            booking.status = Booking.Status.EXPIRED
            booking.failure_reason = "Booking expired before payment."
            booking.save(update_fields=("status", "failure_reason", "updated_at"))
            _record(booking, Booking.Status.EXPIRED, booking.failure_reason, "system")
            transaction.on_commit(lambda b=booking: publish_event(
                EVENT_NAMES["booking_expired"],
                {"booking_id": str(b.id), "hold_id": str(b.hold_id), "customer_id": str(b.customer_id)},
                correlation_id=str(b.id),
            ))
            expired += 1
        try:
            _call("inventory", "POST", f"internal/inventory/holds/{booking.hold_id}/release/", {"reason": "booking_expired"})
        except Exception:
            logger.warning("hold release after booking expiry deferred to event consumer hold_id=%s", booking.hold_id)
    return expired
