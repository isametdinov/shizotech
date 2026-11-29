import uuid

from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    initial = True

    dependencies = []

    operations = [
        migrations.CreateModel(
            name="Booking",
            fields=[
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("customer_id", models.UUIDField(db_index=True)),
                ("event_id", models.UUIDField(db_index=True)),
                ("hold_id", models.UUIDField(unique=True)),
                ("payment_id", models.UUIDField(blank=True, db_index=True, null=True)),
                ("seat_ids", models.JSONField(default=list)),
                ("seat_labels", models.JSONField(default=list)),
                ("event_title", models.CharField(blank=True, max_length=250)),
                ("event_date", models.DateField(blank=True, null=True)),
                ("start_time", models.TimeField(blank=True, null=True)),
                ("venue_name", models.CharField(blank=True, max_length=200)),
                ("unit_price", models.DecimalField(decimal_places=2, max_digits=10)),
                ("total_price", models.DecimalField(decimal_places=2, max_digits=12)),
                ("currency", models.CharField(default="UZS", max_length=3)),
                ("status", models.CharField(choices=[("PENDING", "Pending"), ("CONFIRMED", "Confirmed"), ("CANCELLED", "Cancelled"), ("EXPIRED", "Expired"), ("FAILED", "Failed")], db_index=True, default="PENDING", max_length=12)),
                ("expires_at", models.DateTimeField(db_index=True)),
                ("confirmed_at", models.DateTimeField(blank=True, null=True)),
                ("cancelled_at", models.DateTimeField(blank=True, null=True)),
                ("failure_reason", models.CharField(blank=True, max_length=300)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
            ],
            options={"ordering": ("-created_at",)},
        ),
        migrations.AddIndex(
            model_name="booking",
            index=models.Index(fields=["customer_id", "status"], name="booking_customer_status_idx"),
        ),
        migrations.AddIndex(
            model_name="booking",
            index=models.Index(fields=["status", "expires_at"], name="booking_status_expiry_idx"),
        ),
        migrations.CreateModel(
            name="BookingStatusEvent",
            fields=[
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("status", models.CharField(max_length=12)),
                ("detail", models.CharField(blank=True, max_length=300)),
                ("actor", models.CharField(default="system", max_length=60)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("booking", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="history", to="bookings.booking")),
            ],
            options={"ordering": ("created_at",)},
        ),
    ]
