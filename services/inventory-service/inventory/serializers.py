from rest_framework import serializers

from .models import Seat


class SeatLayoutSerializer(serializers.Serializer):
    event_id = serializers.UUIDField()
    section = serializers.CharField(max_length=80, trim_whitespace=True)
    rows = serializers.IntegerField(min_value=1, max_value=6)


class EventSeatDeleteSerializer(serializers.Serializer):
    event_id = serializers.UUIDField()


class SeatSerializer(serializers.ModelSerializer):
    class Meta:
        model = Seat
        fields = ("id", "event_id", "section", "row", "seat_number", "status", "created_at")
        read_only_fields = ("id", "created_at")

    def validate(self, attrs):
        event_id = attrs.get("event_id", getattr(self.instance, "event_id", None))
        section = attrs.get("section", getattr(self.instance, "section", None))
        seat_number = attrs.get("seat_number", getattr(self.instance, "seat_number", None))
        existing = Seat.objects.filter(event_id=event_id, section=section, seat_number=seat_number)
        if self.instance:
            existing = existing.exclude(pk=self.instance.pk)
        if existing.exists():
            raise serializers.ValidationError({"seat_number": "Seat numbers must be unique within a section, across all rows."})
        return attrs
