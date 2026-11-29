import uuid

from django.db import models


class Seat(models.Model):
    class Status(models.TextChoices):
        AVAILABLE = "AVAILABLE", "Available"
        UNAVAILABLE = "UNAVAILABLE", "Unavailable"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    event_id = models.UUIDField(db_index=True)
    section = models.CharField(max_length=80)
    row = models.CharField(max_length=20)
    seat_number = models.CharField(max_length=20)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.AVAILABLE)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("section", "row", "seat_number")
        constraints = [
            models.UniqueConstraint(fields=("event_id", "section", "seat_number"), name="unique_event_section_seat_number"),
        ]

