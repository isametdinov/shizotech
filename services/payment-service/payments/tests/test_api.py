import uuid
from datetime import timedelta
from decimal import Decimal
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase
from rest_framework_simplejwt.tokens import AccessToken

from payments.models import Payment
from payments.services import PaymentConflict, create_payment, process_payment, refund_payment

User = get_user_model()


def token_for(role="CUSTOMER", username=None):
    user = User.objects.create_user(username=username or f"user-{uuid.uuid4().hex[:6]}", email=f"{uuid.uuid4().hex[:6]}@example.com", password="CinemaLife!2026")
    principal = uuid.uuid4()
    token = AccessToken.for_user(user)
    token["user_id"] = str(principal)
    token["role"] = role
    return principal, str(token)


class PaymentApiTests(APITestCase):
    def setUp(self):
        self.user, self.token = token_for()
        self.other, self.other_token = token_for(username="other")
        self.admin, self.admin_token = token_for("ADMIN", username="admin")
        self.booking_id = uuid.uuid4()
        self.booking = {
            "id": str(self.booking_id),
            "customer_id": str(self.user),
            "amount": "150000.00",
            "currency": "UZS",
            "status": "PENDING",
            "expires_at": (timezone.now() + timedelta(minutes=8)).isoformat(),
        }

    def create(self, simulate="success", key="key-1"):
        with patch("payments.services.fetch_booking", return_value=self.booking), patch("payments.services.service_request") as call:
            payment, created = create_payment(self.user, self.booking_id, simulate=simulate, idempotency_key=key)
        return payment, created, call

    def auth(self, token):
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")

    def test_successful_mock_payment_confirms_booking(self):
        with self.captureOnCommitCallbacks(execute=True):
            payment, created, call = self.create()
            self.assertTrue(created)
            self.assertEqual(payment.status, Payment.Status.SUCCEEDED)
            self.assertEqual(payment.amount, Decimal("150000.00"))
            self.assertTrue(payment.provider_reference.startswith("mock_"))
            self.assertTrue(any("payment-succeeded" in str(entry) for entry in call.call_args_list))
        from clife.models import OutboxEvent
        self.assertTrue(OutboxEvent.objects.filter(event_type="payment.succeeded").exists())

    def test_failed_mock_payment_notifies_booking(self):
        payment, _, call = self.create(simulate="failure")
        self.assertEqual(payment.status, Payment.Status.FAILED)
        self.assertEqual(payment.failure_code, "mock_declined")
        self.assertTrue(any("payment-failed" in str(entry) for entry in call.call_args_list))

    def test_processing_payment_can_be_settled_later(self):
        payment, _, _ = self.create(simulate="processing")
        self.assertEqual(payment.status, Payment.Status.PROCESSING)
        with patch("payments.services.service_request"):
            settled = process_payment(payment)
        self.assertEqual(settled.status, Payment.Status.SUCCEEDED)

    def test_idempotency_key_returns_the_same_payment(self):
        first, created, _ = self.create(key="stable-key")
        second, created_again, _ = self.create(key="stable-key")
        self.assertTrue(created)
        self.assertFalse(created_again)
        self.assertEqual(first.id, second.id)
        self.assertEqual(Payment.objects.count(), 1)

    def test_same_booking_cannot_be_charged_twice_with_a_new_key(self):
        first, _, _ = self.create(key="first-key")
        with patch("payments.services.fetch_booking", return_value={**self.booking, "status": "PENDING"}):
            second, created = create_payment(self.user, self.booking_id, idempotency_key="second-key")
        self.assertFalse(created)
        self.assertEqual(first.id, second.id)
        self.assertEqual(Payment.objects.count(), 1)

    def test_booking_must_be_pending(self):
        with patch("payments.services.fetch_booking", return_value={**self.booking, "status": "CONFIRMED"}):
            with self.assertRaises(PaymentConflict):
                create_payment(self.user, self.booking_id)

    def test_another_customer_cannot_pay_someone_elses_booking(self):
        with patch("payments.services.fetch_booking", return_value=self.booking):
            with self.assertRaises(Exception):
                create_payment(self.other.id, self.booking_id)

    def test_refund_marks_refunded_and_cancels_booking(self):
        payment, _, _ = self.create()
        with patch("payments.services.service_request") as call, self.captureOnCommitCallbacks(execute=True):
            refunded = refund_payment(payment, reason="Customer request")
        self.assertEqual(refunded.status, Payment.Status.REFUNDED)
        self.assertIsNotNone(refunded.refunded_at)
        self.assertTrue(any("/cancel/" in str(entry) for entry in call.call_args_list))
        from clife.models import OutboxEvent
        self.assertTrue(OutboxEvent.objects.filter(event_type="payment.refunded").exists())

    def test_only_admin_can_refund_through_api(self):
        payment, _, _ = self.create()
        self.auth(self.token)
        self.assertEqual(self.client.post(f"/api/payments/{payment.id}/refund/").status_code, status.HTTP_403_FORBIDDEN)

        self.auth(self.admin_token)
        with patch("payments.services.service_request"):
            response = self.client.post(f"/api/payments/{payment.id}/refund/", {"reason": "Admin"}, format="json")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["status"], "REFUNDED")

    def test_payment_amount_comes_from_booking_not_the_client(self):
        self.auth(self.token)
        with patch("payments.services.fetch_booking", return_value=self.booking), patch("payments.services.service_request"):
            response = self.client.post("/api/payments/", {
                "booking_id": str(self.booking_id), "amount": "1.00", "simulate": "success",
            }, format="json")
        self.assertEqual(response.status_code, status.HTTP_201_CREATED, response.data)
        self.assertEqual(response.data["amount"], "150000.00")

    def test_payment_list_is_isolated_per_customer(self):
        payment, _, _ = self.create()
        self.auth(self.other_token)
        listing = self.client.get("/api/payments/")
        self.assertEqual(listing.data["count"], 0)
        self.assertEqual(self.client.get(f"/api/payments/{payment.id}/").status_code, status.HTTP_404_NOT_FOUND)

    def test_api_requires_authentication(self):
        self.assertEqual(self.client.get("/api/payments/").status_code, status.HTTP_401_UNAUTHORIZED)

    def test_internal_refund_requires_service_token(self):
        payment, _, _ = self.create()
        url = f"/internal/payments/{payment.id}/refund/"
        self.assertEqual(self.client.post(url, {}, format="json").status_code, status.HTTP_401_UNAUTHORIZED)
        self.client.credentials(HTTP_X_INTERNAL_TOKEN="test")
        response = self.client.post(url, {"reason": "Internal"}, format="json")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["status"], "REFUNDED")
