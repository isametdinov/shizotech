import os

from django.db import transaction
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import IsAuthenticated, IsAuthenticatedOrReadOnly
from rest_framework.response import Response
from rest_framework.views import APIView

from clife.auth import IsInternalService, IsServiceAdmin, is_admin
from clife.http import service_request

from .holds import (
    confirm_hold,
    create_hold,
    expire_holds,
    get_hold_for_user,
    hold_payload,
    release_hold,
    validate_event,
)
from .models import Seat, SeatHold
from .serializers import (
    EventSeatDeleteSerializer,
    HoldCreateSerializer,
    SeatLayoutSerializer,
    SeatSerializer,
)


class SeatViewSet(viewsets.ModelViewSet):
    serializer_class = SeatSerializer
    http_method_names = ("get", "post", "patch", "delete", "head", "options")

    def get_queryset(self):
        queryset = Seat.objects.all()
        event_id = self.request.query_params.get("event_id")
        if event_id:
            expire_holds(event_id=event_id)
            queryset = queryset.filter(event_id=event_id)
            if os.environ.get("DEMO_MODE", "false").lower() == "true" and not queryset.exists():
                event = service_request("event", "GET", f"internal/events/{event_id}/")
                if event.get("is_bookable"):
                    # Demo screenings have an easy first-run seat map. The
                    # inventory database remains authoritative and generates
                    # persistent seat UUIDs just like the admin layout tool.
                    letters = "ABCDE"
                    demo_seats = [
                        Seat(event_id=event_id, section="Standard", row=row, seat_number=str(number))
                        for row in letters
                        for number in range(1, 11)
                    ]
                    with transaction.atomic():
                        Seat.objects.bulk_create(demo_seats, ignore_conflicts=True)
                    queryset = Seat.objects.filter(event_id=event_id)
            elif os.environ.get("DEMO_MODE", "false").lower() == "true":
                # Older demo runs created 80 seats. Trim only untouched
                # Standard layouts; never delete seats with a hold or booking.
                demo_layout = queryset.filter(section="Standard")
                if demo_layout.count() == 80 and not demo_layout.exclude(status=Seat.Status.AVAILABLE, hold__isnull=True).exists():
                    demo_layout.filter(row__in=("F", "G", "H")).delete()
                    queryset = Seat.objects.filter(event_id=event_id)
        elif self.action == "list":
            raise ValidationError({"event_id": "This query parameter is required."})
        if self.request.query_params.get("status"):
            queryset = queryset.filter(status=self.request.query_params["status"].upper())
        return queryset

    def get_permissions(self):
        if self.request.method in ("GET", "HEAD", "OPTIONS"):
            return [IsAuthenticatedOrReadOnly()]
        return [IsServiceAdmin()]

    @action(detail=False, methods=("post",), url_path="generate-layout", permission_classes=(IsServiceAdmin,))
    def generate_layout(self, request):
        serializer = SeatLayoutSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        event_id = serializer.validated_data["event_id"]
        section = serializer.validated_data["section"]
        row_count = serializer.validated_data["rows"]
        if not section:
            raise ValidationError({"section": "Enter a section name."})
        # Confirm the event exists in the service that owns events; inventory
        # never opens the event database.
        try:
            service_request("event", "GET", f"internal/events/{event_id}/")
        except Exception as exc:
            from clife.http import UpstreamServiceError
            raise UpstreamServiceError("The event could not be verified with the Event service.") from exc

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

    @action(detail=False, methods=("delete",), url_path="for-event", permission_classes=(IsServiceAdmin,))
    def delete_for_event(self, request):
        serializer = EventSeatDeleteSerializer(data=request.query_params)
        serializer.is_valid(raise_exception=True)
        event_id = serializer.validated_data["event_id"]
        if SeatHold.objects.filter(event_id=event_id, status__in=(SeatHold.Status.HELD, SeatHold.Status.CONFIRMED)).exists():
            return Response({"detail": "Active or confirmed holds exist for this event; seats cannot be removed."}, status=status.HTTP_409_CONFLICT)
        deleted, _ = Seat.objects.filter(event_id=event_id).delete()
        return Response({"deleted": deleted})


class HoldViewSet(viewsets.ViewSet):
    permission_classes = (IsAuthenticated,)

    def create(self, request):
        serializer = HoldCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        expire_holds(event_id=serializer.validated_data["event_id"])
        hold = create_hold(request.user.id, serializer.validated_data["event_id"], serializer.validated_data["seat_ids"])
        return Response(hold_payload(hold), status=status.HTTP_201_CREATED)

    def retrieve(self, request, pk=None):
        hold = get_hold_for_user(pk, request.user.id, is_admin(request))
        return Response(hold_payload(hold))

    @action(detail=True, methods=("post",), url_path="release")
    def release(self, request, pk=None):
        hold = get_hold_for_user(pk, request.user.id, is_admin(request))
        hold = release_hold(hold, reason=request.data.get("reason", "customer_released"))
        return Response(hold_payload(hold))

    @action(detail=False, methods=("post",), url_path="expire")
    def expire(self, request):
        if not is_admin(request):
            from rest_framework.exceptions import PermissionDenied
            raise PermissionDenied("Only administrators can force hold expiry.")
        return Response({"expired": expire_holds()})


class SeatAvailabilityView(APIView):
    def get(self, request, event_id):
        expire_holds(event_id=event_id)
        seats = Seat.objects.filter(event_id=event_id)
        counts = {choice: seats.filter(status=choice).count() for choice, _ in Seat.Status.choices}
        return Response({"event_id": str(event_id), "total": seats.count(), "counts": counts})


class InternalHoldDetailView(APIView):
    permission_classes = (IsInternalService,)

    def get(self, request, hold_id):
        try:
            hold = SeatHold.objects.prefetch_related("seats").get(pk=hold_id)
        except SeatHold.DoesNotExist:
            return Response({"detail": "Hold not found."}, status=status.HTTP_404_NOT_FOUND)
        return Response(hold_payload(hold))


class InternalHoldConfirmView(APIView):
    permission_classes = (IsInternalService,)

    def post(self, request, hold_id):
        hold = confirm_hold(hold_id)
        return Response(hold_payload(hold))


class InternalHoldReleaseView(APIView):
    permission_classes = (IsInternalService,)

    def post(self, request, hold_id):
        try:
            hold = SeatHold.objects.get(pk=hold_id)
        except SeatHold.DoesNotExist:
            return Response({"detail": "Hold not found."}, status=status.HTTP_404_NOT_FOUND)
        hold = release_hold(hold, reason=request.data.get("reason", "service_release"), allow_confirmed=True)
        return Response(hold_payload(hold))


class InternalEventValidateView(APIView):
    """Inventory-side event lookup used by tests and health diagnostics."""

    permission_classes = (IsInternalService,)

    def get(self, request, event_id):
        return Response(validate_event(event_id))
