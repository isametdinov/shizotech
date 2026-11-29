from rest_framework import serializers

from .models import Ticket, TicketEvent


class TicketEventSerializer(serializers.ModelSerializer):
    class Meta:
        model = TicketEvent
        fields = ("action", "detail", "created_at")


class TicketSerializer(serializers.ModelSerializer):
    events = TicketEventSerializer(many=True, read_only=True)

    class Meta:
        model = Ticket
        fields = (
            "id", "booking_id", "customer_id", "event_id", "seat_id", "seat_label", "event_title",
            "event_date", "start_time", "venue_name", "verification_code", "status", "issued_at",
            "used_at", "used_by", "cancelled_at", "events",
        )
        read_only_fields = fields


class VerifyTicketSerializer(serializers.Serializer):
    code = serializers.CharField(max_length=64, trim_whitespace=True)
