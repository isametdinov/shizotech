import uuid

from django.db import models


class Ticket(models.Model):
    class Status(models.TextChoices):
        ACTIVE = "ACTIVE", "Active"
        USED = "USED", "Used"
        CANCELLED = "CANCELLED", "Cancelled"
        EXPIRED = "EXPIRED", "Expired"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    booking_id = models.UUIDField(db_index=True)
    customer_id = models.UUIDField(db_index=True)
    event_id = models.UUIDField(db_index=True)
    seat_id = models.UUIDField()
    seat_label = models.CharField(max_length=120)
    event_title = models.CharField(max_length=250, blank=True)
    event_date = models.DateField(null=True, blank=True)
    start_time = models.TimeField(null=True, blank=True)
    venue_name = models.CharField(max_length=200, blank=True)
    verification_code = models.CharField(max_length=64, unique=True, db_index=True)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.ACTIVE, db_index=True)
    issued_at = models.DateTimeField(auto_now_add=True)
    used_at = models.DateTimeField(null=True, blank=True)
    used_by = models.UUIDField(null=True, blank=True)
    cancelled_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ("event_date", "start_time", "seat_label")
        constraints = [
            models.UniqueConstraint(fields=("booking_id", "seat_id"), name="unique_ticket_per_booking_seat"),
        ]

    def __str__(self):
        return f"ticket {self.id} ({self.status})"


class TicketEvent(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    ticket = models.ForeignKey(Ticket, on_delete=models.CASCADE, related_name="events")
    action = models.CharField(max_length=40)
    actor_id = models.UUIDField(null=True, blank=True)
    detail = models.CharField(max_length=300, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("created_at",)
