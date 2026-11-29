import logging
import uuid
from datetime import timedelta

from django.conf import settings
from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import APIException, PermissionDenied, ValidationError

from clife.events import EVENT_NAMES, publish_event
from clife.http import UpstreamRejected, UpstreamServiceError, service_request
from clife.redis_utils import acquire_seat_locks, release_seat_locks

from .models import Seat, SeatHold

logger = logging.getLogger(__name__)
MAX_SEATS_PER_HOLD = int(getattr(settings, "MAX_SEATS_PER_HOLD", 8))
DEFAULT_HOLD_SECONDS = int(getattr(settings, "SEAT_HOLD_SECONDS", 600))


class SeatUnavailable(APIException):
    status_code = 409
    default_detail = "One or more selected seats are no longer available."
    default_code = "seat_unavailable"


class HoldNotActive(APIException):
    status_code = 409
    default_detail = "This seat hold is no longer active."
    default_code = "hold_not_active"


def validate_event(event_id) -> dict:
    try:
        event = service_request("event", "GET", f"internal/events/{event_id}/")
    except UpstreamRejected as exc:
        raise ValidationError({"event_id": "Event not found."}) from exc
    except UpstreamServiceError as exc:
        raise UpstreamServiceError("The event catalog is unavailable; seats cannot be held right now.") from exc
    if not event.get("is_bookable"):
        raise SeatUnavailable("This event is not open for booking.")
    return event


def seat_label(seat) -> str:
    return f"{seat.section} · {seat.row}{seat.seat_number}"


def hold_payload(hold) -> dict:
    seats = list(hold.seats.all()) if hold.pk else []
    return {
        "id": str(hold.id),
        "event_id": str(hold.event_id),
        "user_id": str(hold.user_id),
        "seat_ids": [str(seat_id) for seat_id in hold.seat_ids],
        "seats": [
            {"id": str(seat.id), "section": seat.section, "row": seat.row, "seat_number": seat.seat_number, "label": seat_label(seat)}
            for seat in sorted(seats, key=lambda item: (item.section, item.row, item.seat_number))
        ],
        "status": hold.status,
        "expires_at": hold.expires_at.isoformat(),
        "created_at": hold.created_at.isoformat(),
        "is_active": hold.is_active,
    }


def expire_holds(event_id=None, now=None) -> int:
    """Release holds whose TTL elapsed and return their seats to AVAILABLE."""
    now = now or timezone.now()
    queryset = SeatHold.objects.filter(status=SeatHold.Status.HELD, expires_at__lte=now)
    if event_id:
        queryset = queryset.filter(event_id=event_id)
    expired_ids = list(queryset.values_list("id", flat=True))
    count = 0
    for hold_id in expired_ids:
        with transaction.atomic():
            hold = SeatHold.objects.select_for_update().filter(pk=hold_id, status=SeatHold.Status.HELD).first()
            if not hold or hold.expires_at > now:
                continue
            hold.status = SeatHold.Status.EXPIRED
            hold.save(update_fields=("status", "updated_at"))
            seat_ids = list(hold.seats.values_list("id", flat=True))
            Seat.objects.filter(hold=hold, status=Seat.Status.HELD).update(status=Seat.Status.AVAILABLE, hold=None)
            count += 1
            transaction.on_commit(lambda h=hold, ids=seat_ids: publish_event(
                EVENT_NAMES["hold_expired"],
                {"hold_id": str(h.id), "event_id": str(h.event_id), "seat_ids": [str(seat_id) for seat_id in ids], "user_id": str(h.user_id)},
                correlation_id=str(h.id),
            ))
    return count


def _parse_seat_ids(raw_ids):
    if not isinstance(raw_ids, (list, tuple)) or not raw_ids:
        raise ValidationError({"seat_ids": "Provide a non-empty list of seat IDs."})
    parsed = []
    for value in raw_ids:
        try:
            parsed.append(uuid.UUID(str(value)))
        except (TypeError, ValueError) as exc:
            raise ValidationError({"seat_ids": f"{value!r} is not a valid seat ID."}) from exc
    if len(set(parsed)) != len(parsed):
        raise ValidationError({"seat_ids": "Seat IDs must be unique."})
    if len(parsed) > MAX_SEATS_PER_HOLD:
        raise ValidationError({"seat_ids": f"At most {MAX_SEATS_PER_HOLD} seats can be held at once."})
    return parsed


def create_hold(user_id, event_id, raw_seat_ids) -> SeatHold:
    seat_ids = _parse_seat_ids(raw_seat_ids)
    event = validate_event(event_id)
    ttl_seconds = min(DEFAULT_HOLD_SECONDS, int(getattr(settings, "MAX_HOLD_SECONDS", 900)))
    expire_holds(event_id=event_id)
    redis_lock = acquire_seat_locks(event_id, [str(seat_id) for seat_id in seat_ids], ttl_seconds)

    try:
        with transaction.atomic():
            seats = list(
                Seat.objects.select_for_update()
                .filter(event_id=event_id, id__in=seat_ids)
                .order_by("section", "row", "seat_number")
            )
            if len(seats) != len(seat_ids):
                raise ValidationError({"seat_ids": "Some seat IDs do not belong to this event."})
            unavailable = [seat for seat in seats if seat.status != Seat.Status.AVAILABLE]
            if unavailable:
                raise SeatUnavailable({
                    "detail": "Some selected seats are no longer available.",
                    "seats": [{"id": str(seat.id), "label": seat_label(seat), "status": seat.status} for seat in unavailable],
                })
            hold = SeatHold.objects.create(
                event_id=event_id,
                user_id=user_id,
                seat_ids=[str(seat_id) for seat_id in seat_ids],
                expires_at=timezone.now() + timedelta(seconds=ttl_seconds),
            )
            Seat.objects.filter(id__in=seat_ids).update(status=Seat.Status.HELD, hold=hold)
            transaction.on_commit(lambda: publish_event(
                EVENT_NAMES["seats_held"],
                {
                    "hold_id": str(hold.id),
                    "event_id": str(event_id),
                    "user_id": str(user_id),
                    "seat_ids": [str(seat_id) for seat_id in seat_ids],
                    "expires_at": hold.expires_at.isoformat(),
                },
                correlation_id=str(hold.id),
            ))
        logger.info("hold created hold_id=%s event_id=%s seats=%s event=%s", hold.id, event_id, len(seat_ids), event.get("title"))
        return hold
    except Exception:
        release_seat_locks((redis_lock or {}).get("keys"), (redis_lock or {}).get("token"))
        raise


def get_hold_for_user(hold_id, user_id, is_admin=False) -> SeatHold:
    try:
        hold = SeatHold.objects.prefetch_related("seats").get(pk=hold_id)
    except SeatHold.DoesNotExist as exc:
        from rest_framework.exceptions import NotFound
        raise NotFound("Seat hold not found.") from exc
    if not is_admin and str(hold.user_id) != str(user_id):
        raise PermissionDenied("This seat hold belongs to another customer.")
    return hold


def release_hold(hold: SeatHold, reason="customer_released", allow_confirmed=False) -> SeatHold:
    with transaction.atomic():
        hold = SeatHold.objects.select_for_update().get(pk=hold.pk)
        if hold.status == SeatHold.Status.CONFIRMED and not allow_confirmed:
            raise HoldNotActive("A confirmed reservation cannot be released through the hold API.")
        if hold.status == SeatHold.Status.RELEASED:
            return hold
        if hold.status == SeatHold.Status.EXPIRED:
            return hold
        seat_ids = list(hold.seats.values_list("id", flat=True))
        Seat.objects.filter(hold=hold, status__in=(Seat.Status.HELD, Seat.Status.BOOKED)).update(status=Seat.Status.AVAILABLE, hold=None)
        hold.status = SeatHold.Status.RELEASED
        hold.save(update_fields=("status", "updated_at"))
        transaction.on_commit(lambda: publish_event(
            EVENT_NAMES["seats_released"],
            {"hold_id": str(hold.id), "event_id": str(hold.event_id), "seat_ids": [str(seat_id) for seat_id in seat_ids], "reason": reason},
            correlation_id=str(hold.id),
        ))
    return hold


def confirm_hold(hold_id) -> SeatHold:
    """Confirm a hold exactly once and mark its seats BOOKED."""
    with transaction.atomic():
        try:
            hold = SeatHold.objects.select_for_update().prefetch_related("seats").get(pk=hold_id)
        except SeatHold.DoesNotExist as exc:
            from rest_framework.exceptions import NotFound
            raise NotFound("Seat hold not found.") from exc
        if hold.status == SeatHold.Status.CONFIRMED:
            return hold
        if hold.status != SeatHold.Status.HELD:
            raise HoldNotActive(f"This hold is {hold.status.lower()} and cannot be confirmed.")
        if hold.expires_at <= timezone.now():
            raise HoldNotActive("This seat hold has expired. Choose seats again.")
        seat_ids = list(hold.seats.values_list("id", flat=True))
        Seat.objects.filter(hold=hold, status=Seat.Status.HELD).update(status=Seat.Status.BOOKED, hold=hold)
        hold.status = SeatHold.Status.CONFIRMED
        hold.save(update_fields=("status", "updated_at"))
        transaction.on_commit(lambda: publish_event(
            EVENT_NAMES["seats_confirmed"],
            {"hold_id": str(hold.id), "event_id": str(hold.event_id), "seat_ids": [str(seat_id) for seat_id in seat_ids]},
            correlation_id=str(hold.id),
        ))
    return hold
