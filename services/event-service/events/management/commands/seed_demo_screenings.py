from datetime import time, timedelta

from django.core.management.base import BaseCommand
from django.utils import timezone

from events.cache import invalidate_catalog
from events.models import Event, Venue


DEMO_FILMS = (
    ("tt0111161", "The Shawshank Redemption", "Drama", "A demo screening from the CinemaLife sample catalog.", "45000.00"),
    ("tt0468569", "The Dark Knight", "Action", "A demo screening from the CinemaLife sample catalog.", "50000.00"),
    ("tt1375666", "Inception", "Sci-Fi", "A demo screening from the CinemaLife sample catalog.", "48000.00"),
    ("tt0110912", "Pulp Fiction", "Crime", "A demo screening from the CinemaLife sample catalog.", "42000.00"),
)


class Command(BaseCommand):
    help = "Create sample bookable movie screenings for local demo environments."

    def handle(self, *args, **options):
        venue, _ = Venue.objects.get_or_create(
            name="CinemaLife Demo Cinema",
            defaults={
                "address": "1 Demo Avenue",
                "description": "Sample venue for local CinemaLife booking demonstrations.",
            },
        )
        show_date = timezone.localdate() + timedelta(days=7)
        created = 0
        for imdb_id, title, category, description, price in DEMO_FILMS:
            if Event.objects.filter(
                external_movie_id=imdb_id,
                status=Event.Status.PUBLISHED,
                event_date__gte=timezone.localdate(),
            ).exists():
                continue
            Event.objects.create(
                title=title,
                description=description,
                event_date=show_date,
                start_time=time(19, 0),
                venue=venue,
                base_price=price,
                status=Event.Status.PUBLISHED,
                category=category,
                external_movie_id=imdb_id,
            )
            created += 1
        if created:
            invalidate_catalog()
        self.stdout.write(self.style.SUCCESS(f"Demo screenings ready: created {created}; venue={venue.id}"))
