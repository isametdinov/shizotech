import uuid
from datetime import date, timedelta
from decimal import Decimal
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase
from rest_framework_simplejwt.tokens import AccessToken

from bookings.models import Booking
from bookings.services import (
    BookingConflict,
    confirm_booking,
    create_booking,
    expire_pending_bookings,
    fail_booking,
    cancel_booking,
)

User = get_user_model()


def token_for(role="CUSTOMER", username=None):
    user = User.objects.create_user(username=username or f"user-{uuid.uuid4().hex[:6]}", email=f"{uuid.uuid4().hex[:6]}@example.com", password="CinemaLife!2026")
    principal = uuid.uuid4()
    token = AccessToken.for_user(user)
    token["user_id"] = str(principal)
    token["role"] = role
    return principal, str(token)


class BookingApiTests(APITestCase):
    def setUp(self):
        self.user, self.token = token_for()
        self.other, self.other_token = token_for(username="other")
        self.admin, self.admin_token = token_for("ADMIN", username="admin")
        self.hold_id = uuid.uuid4()
        self.event_id = uuid.uuid4()
        self.seat_ids = [str(uuid.uuid4()), str(uuid.uuid4())]
        self.hold = {
            "id": str(self.hold_id),
            "event_id": str(self.event_id),
            "user_id": str(self.user),
            "seat_ids": self.seat_ids,
            "seats": [
                {"id": self.seat_ids[0], "label": "A · 11"},
                {"id": self.seat_ids[1], "label": "A · 12"},
            ],
            "status": "HELD",
            "is_active": True,
            "expires_at": (timezone.now() + timedelta(minutes=8)).isoformat(),
        }
        self.event = {
            "id": str(self.event_id), "title": "Interstellar", "base_price": "75000.00", "currency": "UZS",
            "is_bookable": True, "event_date": (date.today() + timedelta(days=2)).isoformat(),
            "start_time": "18:00:00", "venue_name": "City Center",
        }

    def make_booking(self, **overrides):
        with patch("bookings.services.fetch_hold", return_value=self.hold), patch("bookings.services.fetch_event", return_value=self.event):
            return create_booking(self.user, self.hold_id, **overrides)

    def auth(self, token):
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")

    def test_create_booking_snapshots_price_and_seats(self):
        booking, created = self.make_booking()
        self.assertTrue(created)
        self.assertEqual(booking.status, Booking.Status.PENDING)
        self.assertEqual(booking.total_price, Decimal("150000.00"))
        self.assertEqual(booking.unit_price, Decimal("75000.00"))
        self.assertEqual(booking.seat_labels, ["A · 11", "A · 12"])
        self.assertEqual(booking.event_title, "Interstellar")
        self.assertEqual(booking.currency, "UZS")

    def test_duplicate_booking_for_same_hold_is_idempotent(self):
        first, created = self.make_booking()
        second, created_again = self.make_booking()
        self.assertTrue(created)
        self.assertFalse(created_again)
        self.assertEqual(first.id, second.id)
        self.assertEqual(Booking.objects.count(), 1)

    def test_booking_rejects_another_customers_hold(self):
        hold = {**self.hold, "user_id": str(self.other)}
        with patch("bookings.services.fetch_hold", return_value=hold), patch("bookings.services.fetch_event", return_value=self.event):
            with self.assertRaises(Exception):
                create_booking(self.user, self.hold_id)

    def test_booking_rejects_inactive_hold(self):
        hold = {**self.hold, "status": "EXPIRED", "is_active": False}
        with patch("bookings.services.fetch_hold", return_value=hold), patch("bookings.services.fetch_event", return_value=self.event):
            with self.assertRaises(BookingConflict):
                create_booking(self.user, self.hold_id)

    def test_confirmation_marks_booking_and_publishes_event(self):
        booking, _ = self.make_booking()
        with patch("bookings.services._call") as call, patch("bookings.services.issue_tickets") as issue, self.captureOnCommitCallbacks(execute=True):
            confirmed = confirm_booking(booking.id, payment_id=uuid.uuid4())
        self.assertEqual(confirmed.status, Booking.Status.CONFIRMED)
        self.assertIsNotNone(confirmed.confirmed_at)
        self.assertEqual(call.call_args.args[0], "inventory")
        issue.assert_called_once()
        from clife.models import OutboxEvent
        self.assertTrue(OutboxEvent.objects.filter(event_type="booking.confirmed").exists())

    def test_confirmation_twice_is_idempotent(self):
        booking, _ = self.make_booking()
        payment_id = uuid.uuid4()
        with patch("bookings.services._call"), patch("bookings.services.issue_tickets"):
            confirm_booking(booking.id, payment_id=payment_id)
            again = confirm_booking(booking.id, payment_id=payment_id)
        self.assertEqual(again.status, Booking.Status.CONFIRMED)
        self.assertEqual(again.payment_id, payment_id)

    def test_expired_booking_cannot_be_confirmed(self):
        booking, _ = self.make_booking()
        Booking.objects.filter(pk=booking.pk).update(expires_at=timezone.now() - timedelta(seconds=1))
        with patch("bookings.services._call"):
            with self.assertRaises(BookingConflict):
                confirm_booking(booking.id)
        booking.refresh_from_db()
        self.assertEqual(booking.status, Booking.Status.EXPIRED)

    def test_failed_payment_marks_booking_failed(self):
        booking, _ = self.make_booking()
        with patch("bookings.services._call") as call:
            failed = fail_booking(booking.id, reason="Card declined", payment_id=uuid.uuid4())
        self.assertEqual(failed.status, Booking.Status.FAILED)
        self.assertEqual(failed.failure_reason, "Card declined")
        self.assertIn("release", call.call_args.args[2])

    def test_customer_cancellation_releases_hold(self):
        booking, _ = self.make_booking()
        with patch("bookings.services._call") as call:
            cancelled = cancel_booking(booking, actor="customer", reason="Changed plans")
        self.assertEqual(cancelled.status, Booking.Status.CANCELLED)
        self.assertIsNotNone(cancelled.cancelled_at)
        self.assertIn("release", call.call_args.args[2])

    def test_confirmed_booking_requires_admin_cancellation(self):
        booking, _ = self.make_booking()
        with patch("bookings.services._call"), patch("bookings.services.issue_tickets"):
            confirm_booking(booking.id)
        with self.assertRaises(Exception):
            cancel_booking(booking, actor="customer")
        booking.refresh_from_db()
        cancelled = cancel_booking(booking, actor="admin", allow_confirmed=True, reason="Refund approved")
        self.assertEqual(cancelled.status, Booking.Status.CANCELLED)

    def test_expiry_sweep_expires_pending_bookings(self):
        booking, _ = self.make_booking()
        Booking.objects.filter(pk=booking.pk).update(expires_at=timezone.now() - timedelta(seconds=1))
        with patch("bookings.services._call"):
            expired = expire_pending_bookings()
        self.assertEqual(expired, 1)
        booking.refresh_from_db()
        self.assertEqual(booking.status, Booking.Status.EXPIRED)

    def test_api_create_and_ownership(self):
        self.auth(self.token)
        with patch("bookings.services.fetch_hold", return_value=self.hold), patch("bookings.services.fetch_event", return_value=self.event):
            response = self.client.post("/api/bookings/", {"hold_id": str(self.hold_id)}, format="json")
        self.assertEqual(response.status_code, status.HTTP_201_CREATED, response.data)
        booking_id = response.data["id"]

        self.auth(self.other_token)
        self.assertEqual(self.client.get(f"/api/bookings/{booking_id}/").status_code, status.HTTP_404_NOT_FOUND)
        self.assertEqual(self.client.get("/api/bookings/").data["count"], 0)

        self.auth(self.admin_token)
        self.assertEqual(self.client.get(f"/api/bookings/{booking_id}/").status_code, status.HTTP_200_OK)
        self.assertEqual(self.client.get("/api/bookings/").data["count"], 1)

    def test_api_requires_authentication(self):
        self.assertEqual(self.client.post("/api/bookings/", {"hold_id": str(self.hold_id)}, format="json").status_code, status.HTTP_401_UNAUTHORIZED)

    def test_internal_endpoints_require_service_token(self):
        booking, _ = self.make_booking()
        url = f"/internal/bookings/{booking.id}/"
        self.assertEqual(self.client.get(url).status_code, status.HTTP_401_UNAUTHORIZED)
        response = self.client.get(url, HTTP_X_INTERNAL_TOKEN="test")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["amount"], "150000.00")
        self.assertEqual(response.data["customer_id"], str(self.user))
