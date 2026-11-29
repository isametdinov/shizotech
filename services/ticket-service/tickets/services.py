import logging
import secrets
from datetime import date, time

from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import APIException, NotFound, ValidationError

from clife.events import EVENT_NAMES, publish_event

from .models import Ticket, TicketEvent

logger = logging.getLogger(__name__)


class TicketAlreadyUsed(APIException):
    status_code = 409
    default_detail = "This ticket has already been used."
    default_code = "ticket_already_used"


class TicketNotValid(APIException):
    status_code = 409
    default_detail = "This ticket is not valid for entry."
    default_code = "ticket_not_valid"


def _timestamp(value):
    if not value:
        return None
    try:
        return time.fromisoformat(value)
    except ValueError:
        return None


def issue_tickets(payload: dict, correlation_id=None):
    if not payload.get("booking_id") or not payload.get("customer_id") or not payload.get("event_id"):
        raise ValidationError({"detail": "booking_id, customer_id and event_id are required."})
    seats = payload.get("seats") or []
    if not seats:
        raise ValidationError({"seats": "At least one seat is required to issue tickets."})

    created_tickets = []
    with transaction.atomic():
        for seat in seats:
            seat_id = seat.get("seat_id")
            if not seat_id:
                raise ValidationError({"seats": "Every seat needs a seat_id."})
            ticket, created = Ticket.objects.get_or_create(
                booking_id=payload["booking_id"],
                seat_id=seat_id,
                defaults={
                    "customer_id": payload["customer_id"],
                    "event_id": payload["event_id"],
                    "seat_label": (seat.get("label") or "Seat")[:120],
                    "event_title": (payload.get("event_title") or "")[:250],
                    "event_date": payload.get("event_date"),
                    "start_time": _timestamp(payload.get("start_time")),
                    "venue_name": (payload.get("venue_name") or "")[:200],
                    "verification_code": secrets.token_urlsafe(32)[:48],
                },
            )
            if created:
                TicketEvent.objects.create(ticket=ticket, action="ISSUED", detail="Ticket issued after booking confirmation.")
                created_tickets.append(ticket)
                transaction.on_commit(lambda t=ticket: publish_event(
                    EVENT_NAMES["ticket_issued"],
                    {"ticket_id": str(t.id), "booking_id": str(t.booking_id), "customer_id": str(t.customer_id), "event_id": str(t.event_id), "seat_id": str(t.seat_id)},
                    correlation_id=correlation_id,
                ))
    all_tickets = list(Ticket.objects.filter(booking_id=payload["booking_id"]).order_by("seat_label"))
    logger.info("issued %s new tickets for booking=%s", len(created_tickets), payload["booking_id"])
    return {"created": len(created_tickets), "tickets": all_tickets}


def verify_ticket(code: str, verifier_id=None):
    expired = False
    with transaction.atomic():
        ticket = Ticket.objects.select_for_update().filter(verification_code=code).first()
        if ticket is None:
            raise NotFound("No ticket matches that verification code.")
        if ticket.status == Ticket.Status.USED:
            return ticket, "ALREADY_USED"
        if ticket.status != Ticket.Status.ACTIVE:
            raise TicketNotValid(f"This ticket is {ticket.status.lower()}.")
        if ticket.event_date and ticket.event_date < date.today():
            ticket.status = Ticket.Status.EXPIRED
            ticket.save(update_fields=("status",))
            TicketEvent.objects.create(ticket=ticket, action="EXPIRED", detail="Ticket expired after the event date.")
            # Keep the EXPIRED status committed even though the request fails.
            expired = True
        else:
            ticket.status = Ticket.Status.USED
            ticket.used_at = timezone.now()
            ticket.used_by = verifier_id
            ticket.save(update_fields=("status", "used_at", "used_by"))
            TicketEvent.objects.create(ticket=ticket, action="USED", actor_id=verifier_id, detail="Ticket scanned and accepted.")
            transaction.on_commit(lambda: publish_event(
                EVENT_NAMES["ticket_used"],
                {"ticket_id": str(ticket.id), "booking_id": str(ticket.booking_id), "verifier_id": str(verifier_id) if verifier_id else None},
                correlation_id=str(ticket.booking_id),
            ))
    if expired:
        raise TicketNotValid("This ticket has expired.")
    return ticket, "VALID"


def cancel_ticket(ticket, actor_id=None, reason="Cancelled by administrator."):
    with transaction.atomic():
        locked = Ticket.objects.select_for_update().get(pk=ticket.pk)
        if locked.status in (Ticket.Status.CANCELLED, Ticket.Status.USED):
            return locked
        locked.status = Ticket.Status.CANCELLED
        locked.cancelled_at = timezone.now()
        locked.save(update_fields=("status", "cancelled_at"))
        TicketEvent.objects.create(ticket=locked, action="CANCELLED", actor_id=actor_id, detail=reason[:300])
        transaction.on_commit(lambda: publish_event(
            EVENT_NAMES["ticket_cancelled"],
            {"ticket_id": str(locked.id), "booking_id": str(locked.booking_id), "reason": reason},
            correlation_id=str(locked.booking_id),
        ))
    return locked


def cancel_booking_tickets(booking_id, reason="Booking cancelled."):
    cancelled = 0
    for ticket in Ticket.objects.filter(booking_id=booking_id, status=Ticket.Status.ACTIVE):
        cancel_ticket(ticket, reason=reason)
        cancelled += 1
    return cancelled


def cancel_event_tickets(event_id, reason="Event cancelled."):
    cancelled = 0
    for ticket in Ticket.objects.filter(event_id=event_id, status=Ticket.Status.ACTIVE):
        cancel_ticket(ticket, reason=reason)
        cancelled += 1
    return cancelled
