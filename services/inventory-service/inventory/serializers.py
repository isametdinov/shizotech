from rest_framework import serializers

from .models import Seat, SeatHold


class SeatLayoutSerializer(serializers.Serializer):
    event_id = serializers.UUIDField()
    section = serializers.CharField(max_length=80, trim_whitespace=True)
    rows = serializers.IntegerField(min_value=1, max_value=6)


class EventSeatDeleteSerializer(serializers.Serializer):
    event_id = serializers.UUIDField()


class SeatSerializer(serializers.ModelSerializer):
    class Meta:
        model = Seat
        fields = ("id", "event_id", "section", "row", "seat_number", "status", "hold", "created_at")
        read_only_fields = ("id", "created_at", "hold")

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


class HoldCreateSerializer(serializers.Serializer):
    event_id = serializers.UUIDField()
    seat_ids = serializers.ListField(child=serializers.UUIDField(), allow_empty=False, max_length=8)


class HoldSerializer(serializers.ModelSerializer):
    class Meta:
        model = SeatHold
        fields = ("id", "event_id", "user_id", "seat_ids", "status", "expires_at", "created_at")
        read_only_fields = fields
