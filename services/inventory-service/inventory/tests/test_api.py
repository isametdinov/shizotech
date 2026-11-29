import uuid
from datetime import timedelta
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase
from rest_framework_simplejwt.tokens import AccessToken

from inventory.holds import create_hold, expire_holds
from inventory.models import Seat, SeatHold

User = get_user_model()


def token_for(role="CUSTOMER", username=None):
    user = User.objects.create_user(username=username or f"user-{uuid.uuid4().hex[:6]}", email=f"{uuid.uuid4().hex[:6]}@example.com", password="CinemaLife!2026")
    principal = uuid.uuid4()
    token = AccessToken.for_user(user)
    token["user_id"] = str(principal)
    token["role"] = role
    return principal, str(token)


EVENT = {
    "id": str(uuid.uuid4()),
    "title": "Interstellar",
    "base_price": "75000.00",
    "currency": "UZS",
    "is_bookable": True,
    "event_date": "2027-01-01",
    "start_time": "18:00:00",
    "venue_name": "City Center",
    "status": "PUBLISHED",
}


class InventoryApiTests(APITestCase):
    def setUp(self):
        self.event_id = EVENT["id"]
        self.user, self.customer_token = token_for()
        self.other, self.other_token = token_for(username="other")
        self.admin, self.admin_token = token_for("ADMIN", username="admin")
        self.seats = [
            Seat.objects.create(event_id=self.event_id, section="A", row="1", seat_number=str(index))
            for index in range(1, 5)
        ]

    def auth(self, token):
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")

    @patch("inventory.holds.service_request")
    def test_hold_lifecycle_and_duplicate_prevention(self, service_request):
        service_request.return_value = EVENT
        self.auth(self.customer_token)
        payload = {"event_id": self.event_id, "seat_ids": [str(self.seats[0].id), str(self.seats[1].id)]}
        created = self.client.post("/api/inventory/holds/", payload, format="json")
        self.assertEqual(created.status_code, status.HTTP_201_CREATED, created.data)
        self.assertEqual(created.data["status"], "HELD")
        self.assertEqual(len(created.data["seat_ids"]), 2)
        self.seats[0].refresh_from_db()
        self.assertEqual(self.seats[0].status, Seat.Status.HELD)

        duplicate = self.client.post("/api/inventory/holds/", payload, format="json")
        self.assertEqual(duplicate.status_code, status.HTTP_409_CONFLICT)
        self.assertEqual(SeatHold.objects.count(), 1)

        hold_id = created.data["id"]
        detail = self.client.get(f"/api/inventory/holds/{hold_id}/")
        self.assertEqual(detail.status_code, status.HTTP_200_OK)

        self.auth(self.other_token)
        self.assertEqual(self.client.get(f"/api/inventory/holds/{hold_id}/").status_code, status.HTTP_403_FORBIDDEN)

        self.auth(self.customer_token)
        released = self.client.post(f"/api/inventory/holds/{hold_id}/release/")
        self.assertEqual(released.status_code, status.HTTP_200_OK)
        self.assertEqual(released.data["status"], "RELEASED")
        self.seats[0].refresh_from_db()
        self.assertEqual(self.seats[0].status, Seat.Status.AVAILABLE)

    @patch("inventory.holds.service_request")
    def test_internal_confirmation_books_seats_and_is_idempotent(self, service_request):
        service_request.return_value = EVENT
        hold = create_hold(self.user, self.event_id, [self.seats[0].id, self.seats[1].id])
        self.client.credentials(HTTP_X_INTERNAL_TOKEN="test")
        first = self.client.post(f"/internal/inventory/holds/{hold.id}/confirm/")
        self.assertEqual(first.status_code, status.HTTP_200_OK)
        self.assertEqual(first.data["status"], "CONFIRMED")
        for seat in self.seats[:2]:
            seat.refresh_from_db()
            self.assertEqual(seat.status, Seat.Status.BOOKED)
        second = self.client.post(f"/internal/inventory/holds/{hold.id}/confirm/")
        self.assertEqual(second.status_code, status.HTTP_200_OK)
        self.assertEqual(second.data["status"], "CONFIRMED")

        released = self.client.post(f"/internal/inventory/holds/{hold.id}/release/", {"reason": "refund"}, format="json")
        self.assertEqual(released.status_code, status.HTTP_200_OK)
        self.seats[0].refresh_from_db()
        self.assertEqual(self.seats[0].status, Seat.Status.AVAILABLE)

    @patch("inventory.holds.service_request")
    def test_expired_hold_releases_seats(self, service_request):
        service_request.return_value = EVENT
        hold = create_hold(self.user, self.event_id, [self.seats[0].id])
        SeatHold.objects.filter(pk=hold.pk).update(expires_at=timezone.now() - timedelta(seconds=1))
        expired = expire_holds()
        self.assertEqual(expired, 1)
        hold.refresh_from_db()
        self.assertEqual(hold.status, SeatHold.Status.EXPIRED)
        self.seats[0].refresh_from_db()
        self.assertEqual(self.seats[0].status, Seat.Status.AVAILABLE)

    @patch("inventory.holds.service_request")
    def test_unpublished_event_cannot_be_held(self, service_request):
        service_request.return_value = {**EVENT, "is_bookable": False}
        self.auth(self.customer_token)
        response = self.client.post("/api/inventory/holds/", {"event_id": self.event_id, "seat_ids": [str(self.seats[0].id)]}, format="json")
        self.assertEqual(response.status_code, status.HTTP_409_CONFLICT)

    @patch("inventory.holds.service_request")
    def test_hold_rejects_foreign_seats_and_too_many_seats(self, service_request):
        service_request.return_value = EVENT
        self.auth(self.customer_token)
        missing = self.client.post("/api/inventory/holds/", {"event_id": self.event_id, "seat_ids": [str(uuid.uuid4())]}, format="json")
        self.assertEqual(missing.status_code, status.HTTP_400_BAD_REQUEST)
        many = self.client.post("/api/inventory/holds/", {"event_id": self.event_id, "seat_ids": [str(uuid.uuid4()) for _ in range(9)]}, format="json")
        self.assertEqual(many.status_code, status.HTTP_400_BAD_REQUEST)

    @patch("inventory.views.service_request")
    def test_admin_layout_generation(self, service_request):
        service_request.return_value = EVENT
        self.auth(self.admin_token)
        response = self.client.post("/api/inventory/seats/generate-layout/", {"event_id": self.event_id, "section": "B", "rows": 2}, format="json")
        self.assertEqual(response.status_code, status.HTTP_201_CREATED, response.data)
        self.assertEqual(response.data["created"], 20)
        again = self.client.post("/api/inventory/seats/generate-layout/", {"event_id": self.event_id, "section": "B", "rows": 2}, format="json")
        self.assertEqual(again.data["created"], 0)

    def test_seat_list_requires_event_and_reports_availability(self):
        self.assertEqual(self.client.get("/api/inventory/seats/").status_code, status.HTTP_400_BAD_REQUEST)
        listing = self.client.get(f"/api/inventory/seats/?event_id={self.event_id}")
        self.assertEqual(listing.status_code, status.HTTP_200_OK)
        self.assertEqual(len(listing.data), 4)
        availability = self.client.get(f"/api/inventory/events/{self.event_id}/availability/")
        self.assertEqual(availability.data["counts"]["AVAILABLE"], 4)

    def test_customer_cannot_create_seats(self):
        self.auth(self.customer_token)
        response = self.client.post("/api/inventory/seats/", {"event_id": self.event_id, "section": "A", "row": "2", "seat_number": "99"}, format="json")
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_internal_endpoints_reject_public_requests(self):
        hold = SeatHold.objects.create(event_id=self.event_id, user_id=self.user, seat_ids=[], expires_at=timezone.now() + timedelta(minutes=5))
        self.assertEqual(self.client.get(f"/internal/inventory/holds/{hold.id}/").status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertEqual(self.client.post(f"/internal/inventory/holds/{hold.id}/confirm/").status_code, status.HTTP_401_UNAUTHORIZED)
