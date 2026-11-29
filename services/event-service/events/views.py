from rest_framework import filters, status, viewsets
from rest_framework.permissions import IsAuthenticatedOrReadOnly
from rest_framework.response import Response

from .models import Event, Venue
from .permissions import IsServiceAdmin
from .serializers import EventSerializer, VenueSerializer


class AdminWriteViewSet(viewsets.ModelViewSet):
    def get_permissions(self):
        if self.request.method in ("GET", "HEAD", "OPTIONS"):
            return [IsAuthenticatedOrReadOnly()]
        return [IsServiceAdmin()]


class VenueViewSet(AdminWriteViewSet):
    queryset = Venue.objects.all()
    serializer_class = VenueSerializer


class EventViewSet(AdminWriteViewSet):
    serializer_class = EventSerializer
    filter_backends = (filters.SearchFilter, filters.OrderingFilter)
    search_fields = ("title", "description", "category", "venue__name")
    ordering_fields = ("event_date", "base_price", "created_at")

    def get_queryset(self):
        queryset = Event.objects.select_related("venue")
        if not self.request.auth or self.request.auth.get("role") != "ADMIN":
            queryset = queryset.filter(status=Event.Status.PUBLISHED)
        event_date = self.request.query_params.get("date")
        category = self.request.query_params.get("category")
        if event_date:
            queryset = queryset.filter(event_date=event_date)
        if category:
            queryset = queryset.filter(category__iexact=category)
        return queryset

    def destroy(self, request, *args, **kwargs):
        event = self.get_object()
        if event.status != Event.Status.DRAFT:
            return Response({"detail": "Only draft movies can be deleted."}, status=status.HTTP_409_CONFLICT)
        return super().destroy(request, *args, **kwargs)
