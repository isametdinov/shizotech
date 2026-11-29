from rest_framework import serializers

from .models import Booking, BookingStatusEvent


class CreateBookingSerializer(serializers.Serializer):
    hold_id = serializers.UUIDField()


class BookingStatusEventSerializer(serializers.ModelSerializer):
    class Meta:
        model = BookingStatusEvent
        fields = ("status", "detail", "actor", "created_at")


class BookingSerializer(serializers.ModelSerializer):
    history = BookingStatusEventSerializer(many=True, read_only=True)
    event_date = serializers.DateField(read_only=True)
    start_time = serializers.TimeField(read_only=True)

    class Meta:
        model = Booking
        fields = (
            "id", "customer_id", "event_id", "hold_id", "payment_id", "seat_ids", "seat_labels",
            "event_title", "event_date", "start_time", "venue_name", "unit_price", "total_price",
            "currency", "status", "expires_at", "confirmed_at", "cancelled_at", "failure_reason",
            "created_at", "updated_at", "history",
        )
        read_only_fields = fields
