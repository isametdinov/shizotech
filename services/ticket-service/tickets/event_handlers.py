import logging

from clife.events import register_handler

from .services import cancel_booking_tickets, cancel_event_tickets, issue_tickets

logger = logging.getLogger(__name__)


def on_booking_confirmed(envelope):
    data = envelope.get("data") or {}
    seats = data.get("seats")
    if not seats:
        seats = [
            {"seat_id": seat_id, "label": (data.get("seat_labels") or [])[index] if index < len(data.get("seat_labels") or []) else "Seat"}
            for index, seat_id in enumerate(data.get("seat_ids") or [])
        ]
    payload = {
        "booking_id": data.get("booking_id"),
        "customer_id": data.get("customer_id"),
        "event_id": data.get("event_id"),
        "event_title": data.get("event_title"),
        "event_date": data.get("event_date"),
        "start_time": data.get("start_time"),
        "venue_name": data.get("venue_name"),
        "seats": seats,
    }
    if payload["booking_id"] and payload["seats"]:
        issue_tickets(payload, correlation_id=envelope.get("event_id"))
        logger.info("ticket consumer issued tickets booking=%s", payload["booking_id"])


def on_booking_cancelled(envelope):
    data = envelope.get("data") or {}
    if data.get("booking_id"):
        cancel_booking_tickets(data["booking_id"], reason=data.get("reason", "Booking cancelled."))


def on_event_cancelled(envelope):
    data = envelope.get("data") or {}
    if data.get("event_id"):
        cancel_event_tickets(data["event_id"], reason="Event cancelled.")


register_handler("booking.confirmed", on_booking_confirmed)
register_handler("booking.cancelled", on_booking_cancelled)
register_handler("event.cancelled", on_event_cancelled)
