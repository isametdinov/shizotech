import uuid
from datetime import date, timedelta

from django.contrib.auth import get_user_model
from rest_framework import status
from rest_framework.test import APITestCase
from rest_framework_simplejwt.tokens import AccessToken

from tickets.event_handlers import on_booking_cancelled, on_booking_confirmed
from tickets.models import Ticket
from tickets.services import issue_tickets

User = get_user_model()


def token_for(role="CUSTOMER", username=None):
    user = User.objects.create_user(username=username or f"user-{uuid.uuid4().hex[:6]}", email=f"{uuid.uuid4().hex[:6]}@example.com", password="CinemaLife!2026")
    principal = uuid.uuid4()
    token = AccessToken.for_user(user)
    token["user_id"] = str(principal)
    token["role"] = role
    return principal, str(token)


class TicketApiTests(APITestCase):
    def setUp(self):
        self.user, self.token = token_for()
        self.other, self.other_token = token_for(username="other")
        self.verifier, self.verifier_token = token_for("TICKET_VERIFIER", username="verifier")
        self.admin, self.admin_token = token_for("ADMIN", username="admin")
        self.booking_id = uuid.uuid4()
        self.event_id = uuid.uuid4()
        self.seat_ids = [str(uuid.uuid4()), str(uuid.uuid4())]
        self.payload = {
            "booking_id": str(self.booking_id),
            "customer_id": str(self.user),
            "event_id": str(self.event_id),
            "event_title": "Interstellar",
            "event_date": (date.today() + timedelta(days=2)).isoformat(),
            "start_time": "18:00:00",
            "venue_name": "City Center",
            "seats": [{"seat_id": self.seat_ids[0], "label": "A · 11"}, {"seat_id": self.seat_ids[1], "label": "A · 12"}],
        }

    def auth(self, token):
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")

    def issue(self):
        return issue_tickets(self.payload)["tickets"]

    def test_internal_issue_is_idempotent(self):
        self.client.credentials(HTTP_X_INTERNAL_TOKEN="test")
        first = self.client.post("/internal/tickets/issue/", self.payload, format="json")
        self.assertEqual(first.status_code, status.HTTP_201_CREATED, first.data)
        self.assertEqual(first.data["created"], 2)
        second = self.client.post("/internal/tickets/issue/", self.payload, format="json")
        self.assertEqual(second.status_code, status.HTTP_200_OK)
        self.assertEqual(second.data["created"], 0)
        self.assertEqual(Ticket.objects.count(), 2)
        self.assertTrue(all(ticket.verification_code for ticket in Ticket.objects.all()))

    def test_issue_requires_internal_token(self):
        self.assertEqual(self.client.post("/internal/tickets/issue/", self.payload, format="json").status_code, status.HTTP_401_UNAUTHORIZED)

    def test_owner_can_list_tickets_and_fetch_qr(self):
        self.issue()
        self.auth(self.token)
        listing = self.client.get("/api/tickets/")
        self.assertEqual(listing.status_code, status.HTTP_200_OK)
        self.assertEqual(listing.data["count"], 2)
        ticket_id = listing.data["results"][0]["id"]
        qr = self.client.get(f"/api/tickets/{ticket_id}/qr/")
        self.assertEqual(qr.status_code, status.HTTP_200_OK)
        self.assertIn("<svg", qr.data["svg"])
        self.assertEqual(qr.data["verification_code"], listing.data["results"][0]["verification_code"])

    def test_other_customer_cannot_see_tickets(self):
        self.issue()
        self.auth(self.other_token)
        self.assertEqual(self.client.get("/api/tickets/").data["count"], 0)

    def test_verifier_accepts_a_ticket_once(self):
        ticket = self.issue()[0]
        self.auth(self.token)
        self.assertEqual(self.client.post("/api/tickets/verify/", {"code": ticket.verification_code}, format="json").status_code, status.HTTP_403_FORBIDDEN)

        self.auth(self.verifier_token)
        first = self.client.post("/api/tickets/verify/", {"code": ticket.verification_code}, format="json")
        self.assertEqual(first.status_code, status.HTTP_200_OK, first.data)
        self.assertEqual(first.data["result"], "VALID")
        self.assertEqual(first.data["ticket"]["status"], "USED")

        second = self.client.post("/api/tickets/verify/", {"code": ticket.verification_code}, format="json")
        self.assertEqual(second.status_code, status.HTTP_409_CONFLICT)
        self.assertEqual(second.data["result"], "ALREADY_USED")

        ticket.refresh_from_db()
        self.assertEqual(ticket.status, Ticket.Status.USED)
        self.assertEqual(ticket.used_by, self.verifier)

    def test_unknown_code_returns_not_found(self):
        self.auth(self.verifier_token)
        response = self.client.post("/api/tickets/verify/", {"code": "does-not-exist"}, format="json")
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_expired_event_ticket_is_rejected(self):
        expired_payload = {**self.payload, "event_date": (date.today() - timedelta(days=1)).isoformat()}
        ticket = issue_tickets(expired_payload)["tickets"][0]
        self.auth(self.verifier_token)
        response = self.client.post("/api/tickets/verify/", {"code": ticket.verification_code}, format="json")
        self.assertEqual(response.status_code, status.HTTP_409_CONFLICT)
        ticket.refresh_from_db()
        self.assertEqual(ticket.status, Ticket.Status.EXPIRED)

    def test_admin_can_cancel_ticket(self):
        ticket = self.issue()[0]
        self.auth(self.token)
        self.assertEqual(self.client.post(f"/api/tickets/{ticket.id}/cancel/").status_code, status.HTTP_403_FORBIDDEN)
        self.auth(self.admin_token)
        response = self.client.post(f"/api/tickets/{ticket.id}/cancel/", {"reason": "Event changed"}, format="json")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["status"], "CANCELLED")

    def test_booking_consumers_issue_and_cancel_tickets(self):
        on_booking_confirmed({"event_id": str(uuid.uuid4()), "data": self.payload})
        self.assertEqual(Ticket.objects.count(), 2)
        on_booking_cancelled({"event_id": str(uuid.uuid4()), "data": {"booking_id": str(self.booking_id)}})
        self.assertEqual(Ticket.objects.filter(status=Ticket.Status.CANCELLED).count(), 2)
