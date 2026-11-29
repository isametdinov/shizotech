import uuid

from django.db import models


class OutboxEvent(models.Model):
    """A business event waiting to be published to RabbitMQ.

    Rows are written in the same transaction as the business change, which is
    the transactional outbox pattern: the database commit and the event intent
    cannot diverge. A background dispatcher publishes pending rows at least
    once, and consumers deduplicate by ``event_id``.
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    event_type = models.CharField(max_length=120, db_index=True)
    payload = models.JSONField(default=dict)
    correlation_id = models.UUIDField(null=True, blank=True, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    published_at = models.DateTimeField(null=True, blank=True, db_index=True)
    attempts = models.PositiveIntegerField(default=0)
    last_error = models.TextField(blank=True)

    class Meta:
        ordering = ("created_at",)
        indexes = [models.Index(fields=("published_at", "created_at"), name="outbox_pending_idx")]

    def __str__(self):
        return f"{self.event_type} ({self.id})"


class ProcessedEvent(models.Model):
    """Inbox record used to make consumer handlers idempotent."""

    event_id = models.UUIDField(primary_key=True)
    event_type = models.CharField(max_length=120)
    processed_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("-processed_at",)
