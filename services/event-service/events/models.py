import uuid

from django.db import models
from django.utils import timezone


class Venue(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=200)
    address = models.CharField(max_length=300)
    description = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("name",)

    def __str__(self):
        return self.name


class Event(models.Model):
    class Status(models.TextChoices):
        DRAFT = "DRAFT", "Draft"
        PUBLISHED = "PUBLISHED", "Published"
        CANCELLED = "CANCELLED", "Cancelled"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    title = models.CharField(max_length=250)
    description = models.TextField(blank=True)
    event_date = models.DateField(db_index=True)
    start_time = models.TimeField()
    image_url = models.URLField(blank=True)
    poster = models.FileField(upload_to="posters/", blank=True)
    venue = models.ForeignKey(Venue, on_delete=models.PROTECT, related_name="events")
    base_price = models.DecimalField(max_digits=10, decimal_places=2)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.DRAFT, db_index=True)
    category = models.CharField(max_length=80, blank=True)
    external_movie_id = models.CharField(max_length=20, blank=True, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("event_date", "start_time")
        indexes = [models.Index(fields=("status", "event_date"), name="event_status_date_idx")]

    def __str__(self):
        return self.title

    @property
    def is_bookable(self) -> bool:
        return self.status == self.Status.PUBLISHED and self.event_date >= timezone.localdate()
