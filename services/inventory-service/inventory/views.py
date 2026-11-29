from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import IsAuthenticatedOrReadOnly
from rest_framework.response import Response
from django.db import transaction

from .models import Seat
from .permissions import IsServiceAdmin
from .serializers import EventSeatDeleteSerializer, SeatLayoutSerializer, SeatSerializer


class SeatViewSet(viewsets.ModelViewSet):
    serializer_class = SeatSerializer
    http_method_names = ("get", "post", "patch", "delete", "head", "options")

    def get_queryset(self):
        queryset = Seat.objects.all()
        event_id = self.request.query_params.get("event_id")
        if event_id:
            queryset = queryset.filter(event_id=event_id)
        elif self.action == "list":
            raise ValidationError({"event_id": "This query parameter is required."})
        return queryset

    def get_permissions(self):
        if self.request.method in ("GET", "HEAD", "OPTIONS"):
            return [IsAuthenticatedOrReadOnly()]
        return [IsServiceAdmin()]

    @action(detail=False, methods=("post",), url_path="generate-layout")
    def generate_layout(self, request):
        serializer = SeatLayoutSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        event_id = serializer.validated_data["event_id"]
        section = serializer.validated_data["section"]
        row_count = serializer.validated_data["rows"]
        if not section:
            raise ValidationError({"section": "Enter a section name."})

        locations = [
            (str(row), str((row - 1) * 10 + column))
            for row in range(1, row_count + 1)
            for column in range(1, 11)
        ]
        existing = dict(Seat.objects.filter(
            event_id=event_id, section=section,
            seat_number__in=[number for _, number in locations],
        ).values_list("seat_number", "row"))
        conflicts = [number for row, number in locations if number in existing and existing[number] != row]
        if conflicts:
            raise ValidationError({"seat_number": f"Seat number {conflicts[0]} is already assigned to another row in section {section}. Remove or edit that seat before generating the layout."})
        new_seats = [
            Seat(event_id=event_id, section=section, row=row, seat_number=number)
            for row, number in locations
            if number not in existing
        ]
        with transaction.atomic():
            Seat.objects.bulk_create(new_seats, ignore_conflicts=True)
        return Response({"created": len(new_seats), "rows": row_count, "seats_per_row": 10}, status=status.HTTP_201_CREATED)

    @action(detail=False, methods=("delete",), url_path="for-event")
    def delete_for_event(self, request):
        serializer = EventSeatDeleteSerializer(data=request.query_params)
        serializer.is_valid(raise_exception=True)
        deleted, _ = Seat.objects.filter(event_id=serializer.validated_data["event_id"]).delete()
        return Response({"deleted": deleted})
