from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("events", "0001_initial"),
    ]

    operations = [
        migrations.AddField(
            model_name="event",
            name="poster",
            field=models.FileField(blank=True, upload_to="posters/"),
        ),
    ]
