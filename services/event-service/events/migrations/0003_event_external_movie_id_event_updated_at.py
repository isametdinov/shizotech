from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("events", "0002_event_poster")]

    operations = [
        migrations.AddField(
            model_name="event",
            name="external_movie_id",
            field=models.CharField(blank=True, db_index=True, max_length=20),
        ),
        migrations.AddField(
            model_name="event",
            name="updated_at",
            field=models.DateTimeField(auto_now=True),
        ),
        migrations.AlterField(
            model_name="event",
            name="event_date",
            field=models.DateField(db_index=True),
        ),
        migrations.AlterField(
            model_name="event",
            name="status",
            field=models.CharField(choices=[("DRAFT", "Draft"), ("PUBLISHED", "Published"), ("CANCELLED", "Cancelled")], db_index=True, default="DRAFT", max_length=12),
        ),
        migrations.AddIndex(
            model_name="event",
            index=models.Index(fields=["status", "event_date"], name="event_status_date_idx"),
        ),
    ]
