import uuid

from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies = [("inventory", "0002_unique_seat_numbers_per_section")]

    operations = [
        migrations.CreateModel(
            name="SeatHold",
            fields=[
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("event_id", models.UUIDField(db_index=True)),
                ("user_id", models.UUIDField(db_index=True)),
                ("seat_ids", models.JSONField(default=list)),
                ("status", models.CharField(choices=[("HELD", "Held"), ("CONFIRMED", "Confirmed"), ("RELEASED", "Released"), ("EXPIRED", "Expired")], db_index=True, default="HELD", max_length=12)),
                ("expires_at", models.DateTimeField(db_index=True)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
            ],
            options={"ordering": ("-created_at",)},
        ),
        migrations.AddIndex(
            model_name="seathold",
            index=models.Index(fields=["status", "expires_at"], name="hold_status_expiry_idx"),
        ),
        migrations.AlterField(
            model_name="seat",
            name="status",
            field=models.CharField(choices=[("AVAILABLE", "Available"), ("HELD", "Held"), ("BOOKED", "Booked"), ("UNAVAILABLE", "Unavailable")], db_index=True, default="AVAILABLE", max_length=12),
        ),
        migrations.AddField(
            model_name="seat",
            name="hold",
            field=models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="seats", to="inventory.seathold"),
        ),
    ]
