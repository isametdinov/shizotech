from datetime import date, timedelta
from decimal import Decimal
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase
from rest_framework_simplejwt.tokens import AccessToken

from events.models import Event, Venue

User = get_user_model()


def token_for(role):
    user = User.objects.create_user(username=f"user-{role}", email=f"{role}@example.com", password="CinemaLife!2026")
    token = AccessToken.for_user(user)
    token["role"] = role
    return str(token)


class EventApiTests(APITestCase):
    def setUp(self):
        self.admin_token = token_for("ADMIN")
        self.customer_token = token_for("CUSTOMER")
        self.venue = Venue.objects.create(name="City Center", address="Main Street 1")
        self.event = Event.objects.create(
            title="Interstellar",
            event_date=date.today() + timedelta(days=2),
            start_time="18:00",
            venue=self.venue,
            base_price=Decimal("75000"),
            status=Event.Status.PUBLISHED,
            category="Sci-Fi",
        )

    def as_admin(self):
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {self.admin_token}")

    def as_customer(self):
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {self.customer_token}")

    def test_public_event_list_only_exposes_published_events(self):
        Event.objects.create(
            title="Draft movie", event_date=date.today(), start_time="12:00",
            venue=self.venue, base_price=Decimal("50000"), status=Event.Status.DRAFT,
        )
        response = self.client.get("/api/events/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        titles = [item["title"] for item in response.data]
        self.assertEqual(titles, ["Interstellar"])

    def test_filters_search_and_price(self):
        self.assertEqual(self.client.get("/api/events/?category=sci-fi").data[0]["title"], "Interstellar")
        self.assertEqual(self.client.get("/api/events/?max_price=10000").data, [])
        self.assertEqual(self.client.get("/api/events/?venue_id=" + str(self.venue.id)).data[0]["title"], "Interstellar")
        self.assertEqual(self.client.get("/api/events/?search=interstellar").data[0]["title"], "Interstellar")

    def test_admin_can_create_update_publish_and_cancel(self):
        self.as_admin()
        create = self.client.post("/api/events/", {
            "title": "New Film", "event_date": (date.today() + timedelta(days=3)).isoformat(),
            "start_time": "20:30", "venue_id": str(self.venue.id), "base_price": "60000",
            "description": "A film", "category": "Drama", "status": "DRAFT",
        }, format="json")
        self.assertEqual(create.status_code, status.HTTP_201_CREATED, create.data)
        event_id = create.data["id"]
        self.assertFalse(create.data["is_bookable"])

        publish = self.client.post(f"/api/events/{event_id}/publish/")
        self.assertEqual(publish.status_code, status.HTTP_200_OK)
        self.assertEqual(publish.data["status"], "PUBLISHED")

        cancel = self.client.post(f"/api/events/{event_id}/cancel/", {"reason": "Venue issue"}, format="json")
        self.assertEqual(cancel.status_code, status.HTTP_200_OK)
        self.assertEqual(cancel.data["status"], "CANCELLED")

        delete = self.client.delete(f"/api/events/{event_id}/")
        self.assertEqual(delete.status_code, status.HTTP_409_CONFLICT)

    def test_customer_cannot_write(self):
        self.as_customer()
        response = self.client.post("/api/venues/", {"name": "Nope", "address": "Nowhere"}, format="json")
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(self.client.patch(f"/api/events/{self.event.id}/", {"title": "Hacked"}, format="json").status_code, status.HTTP_403_FORBIDDEN)

    def test_past_event_cannot_be_published(self):
        self.as_admin()
        past = Event.objects.create(
            title="Old", event_date=date.today() - timedelta(days=1), start_time="10:00",
            venue=self.venue, base_price=Decimal("1000"), status=Event.Status.DRAFT,
        )
        response = self.client.post(f"/api/events/{past.id}/publish/")
        self.assertEqual(response.status_code, status.HTTP_409_CONFLICT)

    def test_internal_event_lookup_requires_token_and_returns_authoritative_price(self):
        url = f"/internal/events/{self.event.id}/"
        self.assertEqual(self.client.get(url).status_code, status.HTTP_401_UNAUTHORIZED)
        response = self.client.get(url, HTTP_X_INTERNAL_TOKEN="test")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["base_price"], "75000.00")
        self.assertTrue(response.data["is_bookable"])
        self.assertEqual(response.data["venue_name"], "City Center")

    def test_writes_write_outbox_events(self):
        from clife.models import OutboxEvent

        self.as_admin()
        with self.captureOnCommitCallbacks(execute=True):
            self.client.patch(f"/api/events/{self.event.id}/", {"base_price": "80000"}, format="json")
        self.assertTrue(OutboxEvent.objects.filter(event_type="event.updated").exists())

    @patch("events.screenings.fetch_movie")
    def test_omdb_movie_creates_a_real_screening(self, fetch_movie):
        fetch_movie.return_value = {
            "title": "Inception", "overview": "Dreams within dreams.", "poster_url": "https://example.com/p.jpg",
            "genres": ["Action", "Sci-Fi"],
        }
        self.as_customer()
        denied = self.client.post("/api/movies/tt1375666/screenings/", {
            "venue_id": str(self.venue.id), "event_date": date.today().isoformat(),
            "start_time": "19:00", "base_price": "70000",
        }, format="json")
        self.assertEqual(denied.status_code, status.HTTP_403_FORBIDDEN)

        self.as_admin()
        created = self.client.post("/api/movies/tt1375666/screenings/", {
            "venue_id": str(self.venue.id), "event_date": (date.today() + timedelta(days=1)).isoformat(),
            "start_time": "19:00", "base_price": "70000", "status": "PUBLISHED",
        }, format="json")
        self.assertEqual(created.status_code, status.HTTP_201_CREATED, created.data)
        self.assertEqual(created.data["external_movie_id"], "tt1375666")
        self.assertEqual(created.data["title"], "Inception")

        self.client.credentials()
        screenings = self.client.get("/api/movies/tt1375666/screenings/")
        self.assertEqual(screenings.status_code, status.HTTP_200_OK)
        self.assertEqual(len(screenings.data), 1)

    def test_venue_crud_as_admin(self):
        self.as_admin()
        created = self.client.post("/api/venues/", {"name": "Riverside", "address": "River 5"}, format="json")
        self.assertEqual(created.status_code, status.HTTP_201_CREATED)
        updated = self.client.patch(f"/api/venues/{created.data['id']}/", {"name": "Riverside 2"}, format="json")
        self.assertEqual(updated.status_code, status.HTTP_200_OK)
        self.assertEqual(self.client.delete(f"/api/venues/{created.data['id']}/").status_code, status.HTTP_204_NO_CONTENT)
