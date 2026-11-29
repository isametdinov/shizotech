import uuid

from django.db import models
from django.utils import timezone


class SeatHold(models.Model):
    class Status(models.TextChoices):
        HELD = "HELD", "Held"
        CONFIRMED = "CONFIRMED", "Confirmed"
        RELEASED = "RELEASED", "Released"
        EXPIRED = "EXPIRED", "Expired"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    event_id = models.UUIDField(db_index=True)
    user_id = models.UUIDField(db_index=True)
    seat_ids = models.JSONField(default=list)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.HELD, db_index=True)
    expires_at = models.DateTimeField(db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("-created_at",)
        indexes = [models.Index(fields=("status", "expires_at"), name="hold_status_expiry_idx")]

    @property
    def is_active(self) -> bool:
        return self.status == self.Status.HELD and self.expires_at > timezone.now()

    def __str__(self):
        return f"hold {self.id} ({self.status})"


class Seat(models.Model):
    class Status(models.TextChoices):
        AVAILABLE = "AVAILABLE", "Available"
        HELD = "HELD", "Held"
        BOOKED = "BOOKED", "Booked"
        UNAVAILABLE = "UNAVAILABLE", "Unavailable"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    event_id = models.UUIDField(db_index=True)
    section = models.CharField(max_length=80)
    row = models.CharField(max_length=20)
    seat_number = models.CharField(max_length=20)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.AVAILABLE, db_index=True)
    hold = models.ForeignKey(SeatHold, null=True, blank=True, on_delete=models.SET_NULL, related_name="seats")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("section", "row", "seat_number")
        constraints = [
            models.UniqueConstraint(fields=("event_id", "section", "seat_number"), name="unique_event_section_seat_number"),
        ]

    @property
    def is_available(self) -> bool:
        return self.status == self.Status.AVAILABLE
