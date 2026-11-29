import re

from django.db import migrations, models


def _natural(value):
    return tuple(
        (0, int(part)) if part.isdigit() else (1, part.casefold())
        for part in re.split(r"(\d+)", str(value))
        if part
    )


def make_section_seat_numbers_unique(apps, schema_editor):
    Seat = apps.get_model("inventory", "Seat")
    database = schema_editor.connection.alias
    groups = {}
    for seat in Seat.objects.using(database).all().iterator():
        groups.setdefault((seat.event_id, seat.section), []).append(seat)

    for seats in groups.values():
        seats.sort(key=lambda seat: (_natural(seat.row), _natural(seat.seat_number), str(seat.pk)))
        for index, seat in enumerate(seats, start=1):
            seat.seat_number = f"tmp{index:016d}"
            seat.save(using=database, update_fields=("seat_number",))
        for index, seat in enumerate(seats, start=1):
            seat.seat_number = str(index)
            seat.save(using=database, update_fields=("seat_number",))


class Migration(migrations.Migration):
    dependencies = [("inventory", "0001_initial")]

    operations = [
        migrations.RunPython(make_section_seat_numbers_unique, migrations.RunPython.noop),
        migrations.RemoveConstraint(
            model_name="seat",
            name="unique_event_seat_location",
        ),
        migrations.AddConstraint(
            model_name="seat",
            constraint=models.UniqueConstraint(
                fields=("event_id", "section", "seat_number"),
                name="unique_event_section_seat_number",
            ),
        ),
    ]
