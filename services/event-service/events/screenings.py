import re
from datetime import time, timedelta

from django.db import transaction
from django.utils import timezone
from django.conf import settings
from rest_framework import status
from rest_framework.exceptions import NotFound, ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from clife.auth import IsServiceAdmin, user_role
from clife.events import EVENT_NAMES, publish_event

from .cache import invalidate_catalog
from .models import Event, Venue
from .omdb import OMDbClient, normalize_movie
from .serializers import EventSerializer, ScreeningFromMovieSerializer


def fetch_movie(imdb_id: str) -> dict:
    if not re.fullmatch(r"tt\d{7,8}", imdb_id or ""):
        raise ValidationError({"movie_id": "Use a valid IMDb ID, for example tt3896198."})
    payload = OMDbClient().get({"i": imdb_id, "plot": "full"})
    if payload.get("Response") == "False":
        raise NotFound("Movie not found in OMDb.")
    return normalize_movie(payload)


class MovieScreeningsView(APIView):
    """List bookable screenings for an OMDb movie."""

    def get(self, request, movie_id):
        queryset = Event.objects.select_related("venue").filter(external_movie_id=movie_id)
        if user_role(request) != "ADMIN":
            queryset = queryset.filter(status=Event.Status.PUBLISHED, event_date__gte=timezone.localdate())
        if not queryset.exists() and getattr(settings, "DEMO_MODE", False):
            # In local demo mode, turning an OMDb movie into a purchasable
            # screening creates a normal Event row with a real UUID. Inventory
            # then creates persistent demo seats on the first seat-map read.
            movie = fetch_movie(movie_id)
            venue, _ = Venue.objects.get_or_create(
                name="CinemaLife Demo Cinema",
                defaults={"address": "1 Demo Avenue", "description": "Local sample venue."},
            )
            with transaction.atomic():
                Venue.objects.select_for_update().get(pk=venue.pk)
                event = Event.objects.filter(
                    external_movie_id=movie_id,
                    status=Event.Status.PUBLISHED,
                    event_date__gte=timezone.localdate(),
                ).first()
                if event is None:
                    event = Event.objects.create(
                        title=movie["title"],
                        description=movie.get("overview", "Demo screening created for local checkout."),
                        event_date=timezone.localdate() + timedelta(days=7),
                        start_time=time(19, 0),
                        image_url=movie.get("poster_url") or "",
                        venue=venue,
                        base_price="45000.00",
                        status=Event.Status.PUBLISHED,
                        category=(movie.get("genres") or ["Cinema"])[0][:80],
                        external_movie_id=movie_id,
                    )
            queryset = Event.objects.select_related("venue").filter(external_movie_id=movie_id)
            if user_role(request) != "ADMIN":
                queryset = queryset.filter(status=Event.Status.PUBLISHED, event_date__gte=timezone.localdate())
        return Response(EventSerializer(queryset, many=True, context={"request": request}).data)

    def post(self, request, movie_id):
        serializer = ScreeningFromMovieSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = getattr(request, "user", None)
        if user_role(request) != "ADMIN":
            from rest_framework.exceptions import PermissionDenied
            raise PermissionDenied("Only administrators can create screenings.")
        try:
            venue = Venue.objects.get(pk=serializer.validated_data["venue_id"])
        except Venue.DoesNotExist as exc:
            raise ValidationError({"venue_id": "Venue not found."}) from exc
        movie = fetch_movie(movie_id)
        data = serializer.validated_data
        event = Event.objects.create(
            title=movie["title"],
            description=data.get("description") or movie.get("overview", ""),
            event_date=data["event_date"],
            start_time=data["start_time"],
            image_url=movie.get("poster_url") or "",
            venue=venue,
            base_price=data["base_price"],
            status=data["status"],
            category=data.get("category") or (movie.get("genres") or ["Cinema"])[0][:80],
            external_movie_id=movie_id,
        )
        invalidate_catalog()
        transaction.on_commit(lambda: publish_event(
            EVENT_NAMES["event_created"],
            {"event_id": str(event.id), "venue_id": str(event.venue_id), "status": event.status},
            correlation_id=getattr(request, "correlation_id", None),
        ))
        return Response(EventSerializer(event, context={"request": request}).data, status=status.HTTP_201_CREATED)
