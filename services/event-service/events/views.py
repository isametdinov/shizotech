from datetime import date

from django.core.cache import cache
from django.db import transaction
from rest_framework import filters, status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticatedOrReadOnly
from rest_framework.response import Response
from rest_framework.views import APIView

from clife.auth import IsInternalService, IsServiceAdmin, user_role
from clife.events import EVENT_NAMES, publish_event

from .cache import catalog_cache_key, invalidate_catalog
from .models import Event, Venue
from .serializers import EventSerializer, VenueSerializer


class AdminWriteViewSet(viewsets.ModelViewSet):
    def get_permissions(self):
        if self.request.method in ("GET", "HEAD", "OPTIONS"):
            return [IsAuthenticatedOrReadOnly()]
        return [IsServiceAdmin()]

    def perform_create(self, serializer):
        instance = serializer.save()
        invalidate_catalog()
        transaction.on_commit(lambda: publish_event(
            EVENT_NAMES["event_created"],
            {"event_id": str(instance.id), "venue_id": str(instance.venue_id), "status": instance.status},
            correlation_id=getattr(self.request, "correlation_id", None),
        ))

    def perform_update(self, serializer):
        instance = serializer.save()
        invalidate_catalog()
        transaction.on_commit(lambda: publish_event(
            EVENT_NAMES["event_updated"],
            {"event_id": str(instance.id), "venue_id": str(instance.venue_id), "status": instance.status},
            correlation_id=getattr(self.request, "correlation_id", None),
        ))

    def perform_destroy(self, instance):
        event_id = str(instance.id)
        super().perform_destroy(instance)
        invalidate_catalog()
        transaction.on_commit(lambda: publish_event(
            EVENT_NAMES["event_cancelled"], {"event_id": event_id}, correlation_id=getattr(self.request, "correlation_id", None)
        ))


class VenueViewSet(AdminWriteViewSet):
    queryset = Venue.objects.all()
    serializer_class = VenueSerializer


class EventViewSet(AdminWriteViewSet):
    serializer_class = EventSerializer
    filter_backends = (filters.SearchFilter, filters.OrderingFilter)
    search_fields = ("title", "description", "category", "venue__name", "external_movie_id")
    ordering_fields = ("event_date", "base_price", "created_at")

    def get_queryset(self):
        queryset = Event.objects.select_related("venue")
        params = self.request.query_params
        if user_role(self.request) != "ADMIN":
            queryset = queryset.filter(status=Event.Status.PUBLISHED, event_date__gte=date.today())
        elif params.get("status"):
            queryset = queryset.filter(status=params["status"].upper())
        if params.get("date"):
            queryset = queryset.filter(event_date=params["date"])
        if params.get("start_date"):
            queryset = queryset.filter(event_date__gte=params["start_date"])
        if params.get("end_date"):
            queryset = queryset.filter(event_date__lte=params["end_date"])
        if params.get("category"):
            queryset = queryset.filter(category__iexact=params["category"])
        if params.get("venue_id"):
            queryset = queryset.filter(venue_id=params["venue_id"])
        if params.get("venue"):
            queryset = queryset.filter(venue__name__icontains=params["venue"])
        if params.get("min_price"):
            queryset = queryset.filter(base_price__gte=params["min_price"])
        if params.get("max_price"):
            queryset = queryset.filter(base_price__lte=params["max_price"])
        if params.get("external_movie_id"):
            queryset = queryset.filter(external_movie_id=params["external_movie_id"])
        return queryset

    def list(self, request, *args, **kwargs):
        # Public catalog reads are cached for a minute in Redis; any write bumps
        # the catalog version so stale listings are never served after an edit.
        if request.method != "GET" or user_role(request) == "ADMIN":
            return super().list(request, *args, **kwargs)
        key = catalog_cache_key(request)
        cached = cache.get(key)
        if cached is not None:
            return Response(cached)
        response = super().list(request, *args, **kwargs)
        cache.set(key, response.data, timeout=60)
        return response

    def destroy(self, request, *args, **kwargs):
        event = self.get_object()
        if event.status != Event.Status.DRAFT:
            return Response({"detail": "Only draft events can be deleted. Cancel a published event instead."}, status=status.HTTP_409_CONFLICT)
        return super().destroy(request, *args, **kwargs)

    @action(detail=True, methods=("post",), permission_classes=(IsServiceAdmin,))
    def publish(self, request, pk=None):
        event = self.get_object()
        if event.event_date < date.today():
            return Response({"detail": "A past event cannot be published."}, status=status.HTTP_409_CONFLICT)
        event.status = Event.Status.PUBLISHED
        event.save(update_fields=("status", "updated_at"))
        invalidate_catalog()
        transaction.on_commit(lambda: publish_event(
            EVENT_NAMES["event_updated"], {"event_id": str(event.id), "status": event.status},
            correlation_id=getattr(request, "correlation_id", None),
        ))
        return Response(self.get_serializer(event).data)

    @action(detail=True, methods=("post",), permission_classes=(IsServiceAdmin,))
    def unpublish(self, request, pk=None):
        event = self.get_object()
        event.status = Event.Status.DRAFT
        event.save(update_fields=("status", "updated_at"))
        invalidate_catalog()
        return Response(self.get_serializer(event).data)

    @action(detail=True, methods=("post",), permission_classes=(IsServiceAdmin,))
    def cancel(self, request, pk=None):
        event = self.get_object()
        event.status = Event.Status.CANCELLED
        event.save(update_fields=("status", "updated_at"))
        invalidate_catalog()
        transaction.on_commit(lambda: publish_event(
            EVENT_NAMES["event_cancelled"], {"event_id": str(event.id), "reason": request.data.get("reason", "")},
            correlation_id=getattr(request, "correlation_id", None),
        ))
        return Response(self.get_serializer(event).data)


class InternalEventDetailView(APIView):
    """Authoritative price and status lookup for Booking and Inventory."""

    permission_classes = (IsInternalService,)

    def get(self, request, event_id):
        try:
            event = Event.objects.select_related("venue").get(pk=event_id)
        except Event.DoesNotExist:
            return Response({"detail": "Event not found."}, status=status.HTTP_404_NOT_FOUND)
        return Response({
            "id": str(event.id),
            "title": event.title,
            "event_date": event.event_date.isoformat(),
            "start_time": event.start_time.isoformat(),
            "base_price": str(event.base_price),
            "currency": "UZS",
            "status": event.status,
            "venue_id": str(event.venue_id),
            "venue_name": event.venue.name,
            "category": event.category,
            "external_movie_id": event.external_movie_id,
            "is_bookable": event.is_bookable,
        })
