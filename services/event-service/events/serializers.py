import os
from datetime import date
from decimal import Decimal
from urllib.parse import urljoin

from rest_framework import serializers

from .models import Event, Venue


class VenueSerializer(serializers.ModelSerializer):
    class Meta:
        model = Venue
        fields = ("id", "name", "address", "description", "created_at")
        read_only_fields = ("id", "created_at")


class EventSerializer(serializers.ModelSerializer):
    venue_id = serializers.PrimaryKeyRelatedField(source="venue", queryset=Venue.objects.all())
    venue_name = serializers.CharField(source="venue.name", read_only=True)
    image_url = serializers.SerializerMethodField()
    poster = serializers.FileField(write_only=True, required=False, allow_empty_file=False)
    is_bookable = serializers.BooleanField(read_only=True)

    def validate_poster(self, value):
        if value.size > 5 * 1024 * 1024:
            raise serializers.ValidationError("Poster files must be 5 MB or smaller.")
        extension = value.name.rsplit(".", 1)[-1].lower() if "." in value.name else ""
        signatures = {
            "jpg": (b"\xff\xd8\xff",),
            "jpeg": (b"\xff\xd8\xff",),
            "png": (b"\x89PNG\r\n\x1a\n",),
            "webp": (b"RIFF",),
        }
        header = value.read(12)
        value.seek(0)
        valid_signature = any(header.startswith(signature) for signature in signatures.get(extension, ()))
        if extension == "webp":
            valid_signature = valid_signature and header[8:12] == b"WEBP"
        if not valid_signature:
            raise serializers.ValidationError("Upload a JPG, PNG, or WebP poster image.")
        return value

    def validate_base_price(self, value):
        if value < 0:
            raise serializers.ValidationError("Ticket price cannot be negative.")
        return value

    def validate(self, attrs):
        status_value = attrs.get("status", getattr(self.instance, "status", Event.Status.DRAFT))
        event_date = attrs.get("event_date", getattr(self.instance, "event_date", None))
        if status_value == Event.Status.PUBLISHED and event_date and event_date < date.today():
            raise serializers.ValidationError({"event_date": "A past event cannot be published."})
        return attrs

    def get_image_url(self, obj):
        if obj.poster:
            public_base = os.environ.get("PUBLIC_API_URL", "http://localhost:8000/")
            return urljoin(public_base.rstrip("/") + "/", obj.poster.url.lstrip("/"))
        return obj.image_url

    class Meta:
        model = Event
        fields = (
            "id", "title", "description", "event_date", "start_time", "image_url", "poster",
            "venue_id", "venue_name", "base_price", "status", "category", "external_movie_id",
            "is_bookable", "created_at", "updated_at",
        )
        read_only_fields = ("id", "image_url", "created_at", "updated_at")


class ScreeningFromMovieSerializer(serializers.Serializer):
    venue_id = serializers.UUIDField()
    event_date = serializers.DateField()
    start_time = serializers.TimeField()
    base_price = serializers.DecimalField(max_digits=10, decimal_places=2, min_value=Decimal("0"))
    status = serializers.ChoiceField(choices=Event.Status.choices, default=Event.Status.DRAFT)
    category = serializers.CharField(max_length=80, required=False, allow_blank=True)
    description = serializers.CharField(required=False, allow_blank=True)
