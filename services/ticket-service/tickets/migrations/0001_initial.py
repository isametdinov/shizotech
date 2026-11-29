import uuid

from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    initial = True

    dependencies = []

    operations = [
        migrations.CreateModel(
            name="Ticket",
            fields=[
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("booking_id", models.UUIDField(db_index=True)),
                ("customer_id", models.UUIDField(db_index=True)),
                ("event_id", models.UUIDField(db_index=True)),
                ("seat_id", models.UUIDField()),
                ("seat_label", models.CharField(max_length=120)),
                ("event_title", models.CharField(blank=True, max_length=250)),
                ("event_date", models.DateField(blank=True, null=True)),
                ("start_time", models.TimeField(blank=True, null=True)),
                ("venue_name", models.CharField(blank=True, max_length=200)),
                ("verification_code", models.CharField(db_index=True, max_length=64, unique=True)),
                ("status", models.CharField(choices=[("ACTIVE", "Active"), ("USED", "Used"), ("CANCELLED", "Cancelled"), ("EXPIRED", "Expired")], db_index=True, default="ACTIVE", max_length=12)),
                ("issued_at", models.DateTimeField(auto_now_add=True)),
                ("used_at", models.DateTimeField(blank=True, null=True)),
                ("used_by", models.UUIDField(blank=True, null=True)),
                ("cancelled_at", models.DateTimeField(blank=True, null=True)),
            ],
            options={"ordering": ("event_date", "start_time", "seat_label")},
        ),
        migrations.AddConstraint(
            model_name="ticket",
            constraint=models.UniqueConstraint(fields=("booking_id", "seat_id"), name="unique_ticket_per_booking_seat"),
        ),
        migrations.CreateModel(
            name="TicketEvent",
            fields=[
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("action", models.CharField(max_length=40)),
                ("actor_id", models.UUIDField(blank=True, null=True)),
                ("detail", models.CharField(blank=True, max_length=300)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("ticket", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="events", to="tickets.ticket")),
            ],
            options={"ordering": ("created_at",)},
        ),
    ]
