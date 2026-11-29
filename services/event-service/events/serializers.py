import os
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

    def get_image_url(self, obj):
        if obj.poster:
            public_base = os.environ.get("PUBLIC_API_URL", "http://localhost:8000/")
            return urljoin(public_base.rstrip("/") + "/", obj.poster.url.lstrip("/"))
        return obj.image_url

    class Meta:
        model = Event
        fields = ("id", "title", "description", "event_date", "start_time", "image_url", "poster", "venue_id", "venue_name", "base_price", "status", "category", "created_at")
        read_only_fields = ("id", "image_url", "created_at")
