from django.contrib.auth import get_user_model
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

User = get_user_model()
PASSWORD = "CinemaLife!2026"


class IdentityApiTests(APITestCase):
    def register(self, username="customer", email="customer@example.com", password=PASSWORD):
        return self.client.post(reverse("register"), {
            "username": username,
            "email": email,
            "password": password,
            "first_name": "Casey",
            "last_name": "Customer",
        }, format="json")

    def login(self, username="customer", password=PASSWORD):
        return self.client.post(reverse("login"), {"username": username, "password": password}, format="json")

    def test_registration_login_and_profile(self):
        response = self.register()
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data["username"], "customer")

        login = self.login()
        self.assertEqual(login.status_code, status.HTTP_200_OK)
        self.assertIn("access", login.data)
        self.assertIn("refresh", login.data)
        self.assertEqual(login.data["user"]["role"], "CUSTOMER")

        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {login.data['access']}")
        profile = self.client.get(reverse("profile"))
        self.assertEqual(profile.status_code, status.HTTP_200_OK)
        self.assertEqual(profile.data["email"], "customer@example.com")

        update = self.client.patch(reverse("profile"), {"first_name": "Changed", "role": "ADMIN"}, format="json")
        self.assertEqual(update.status_code, status.HTTP_200_OK)
        self.assertEqual(update.data["first_name"], "Changed")
        self.assertEqual(update.data["role"], "CUSTOMER")

    def test_weak_password_is_rejected(self):
        response = self.register(password="short")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("password", response.data)

    def test_duplicate_username_and_email_are_rejected(self):
        self.register()
        self.assertEqual(self.register(email="other@example.com").status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(self.register(username="other").status_code, status.HTTP_400_BAD_REQUEST)

    def test_refresh_rotation_blacklists_the_old_token(self):
        self.register()
        tokens = self.login().data
        refreshed = self.client.post(reverse("token_refresh"), {"refresh": tokens["refresh"]}, format="json")
        self.assertEqual(refreshed.status_code, status.HTTP_200_OK)
        self.assertNotEqual(refreshed.data["refresh"], tokens["refresh"])

        replay = self.client.post(reverse("token_refresh"), {"refresh": tokens["refresh"]}, format="json")
        self.assertEqual(replay.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_logout_blacklists_refresh_token(self):
        self.register()
        tokens = self.login().data
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {tokens['access']}")
        logout = self.client.post(reverse("logout"), {"refresh": tokens["refresh"]}, format="json")
        self.assertEqual(logout.status_code, status.HTTP_205_RESET_CONTENT)
        replay = self.client.post(reverse("token_refresh"), {"refresh": tokens["refresh"]}, format="json")
        self.assertEqual(replay.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_unauthenticated_profile_is_rejected(self):
        self.assertEqual(self.client.get(reverse("profile")).status_code, status.HTTP_401_UNAUTHORIZED)

    def test_change_password(self):
        self.register()
        tokens = self.login().data
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {tokens['access']}")
        response = self.client.post(reverse("change-password"), {
            "current_password": PASSWORD,
            "new_password": "AnotherCinema!2026",
        }, format="json")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(self.login(password="AnotherCinema!2026").status_code, status.HTTP_200_OK)

    def test_admin_user_management_and_role_protection(self):
        self.register("admin", "admin@example.com")
        admin = User.objects.get(username="admin")
        admin.role = "ADMIN"
        admin.save(update_fields=("role",))
        self.register("member", "member@example.com")

        tokens = self.login("admin").data
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {tokens['access']}")
        listing = self.client.get(reverse("admin-user-list"))
        self.assertEqual(listing.status_code, status.HTTP_200_OK)
        self.assertEqual(listing.data["count"], 2)

        member = User.objects.get(username="member")
        detail_url = reverse("admin-user-detail", args=[member.id])
        promote = self.client.patch(detail_url, {"role": "TICKET_VERIFIER"}, format="json")
        self.assertEqual(promote.status_code, status.HTTP_200_OK)
        self.assertEqual(promote.data["role"], "TICKET_VERIFIER")

        self_role = self.client.patch(reverse("admin-user-detail", args=[admin.id]), {"role": "CUSTOMER"}, format="json")
        self.assertEqual(self_role.status_code, status.HTTP_400_BAD_REQUEST)

        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {self.login('member').data['access']}")
        self.assertEqual(self.client.get(reverse("admin-user-list")).status_code, status.HTTP_403_FORBIDDEN)

    def test_internal_user_lookup_requires_service_token(self):
        self.register()
        user = User.objects.get(username="customer")
        url = f"/internal/users/{user.id}/"
        self.assertEqual(self.client.get(url).status_code, status.HTTP_401_UNAUTHORIZED)
        response = self.client.get(url, HTTP_X_INTERNAL_TOKEN="test")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["role"], "CUSTOMER")

    def test_registration_writes_user_event_to_outbox(self):
        from clife.models import OutboxEvent

        self.register()
        self.assertTrue(OutboxEvent.objects.filter(event_type="user.registered").exists())
