from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from clife.auth import IsAdminOrVerifier, IsInternalService, is_admin, user_role

from .models import Ticket
from .qr import qr_svg
from .serializers import TicketSerializer, VerifyTicketSerializer
from .services import cancel_ticket, issue_tickets, verify_ticket


class TicketViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = TicketSerializer
    permission_classes = (IsAuthenticated,)

    def get_queryset(self):
        queryset = Ticket.objects.prefetch_related("events")
        if not is_admin(self.request):
            queryset = queryset.filter(customer_id=self.request.user.id)
        if self.request.query_params.get("booking_id"):
            queryset = queryset.filter(booking_id=self.request.query_params["booking_id"])
        if self.request.query_params.get("status"):
            queryset = queryset.filter(status=self.request.query_params["status"].upper())
        if self.request.query_params.get("event_id"):
            queryset = queryset.filter(event_id=self.request.query_params["event_id"])
        return queryset

    @action(detail=True, methods=("get",), url_path="qr")
    def qr(self, request, pk=None):
        ticket = self.get_object()
        return Response({
            "ticket_id": str(ticket.id),
            "verification_code": ticket.verification_code,
            "format": "svg",
            "svg": qr_svg(ticket.verification_code),
        })

    @action(detail=False, methods=("post",), permission_classes=(IsAdminOrVerifier,))
    def verify(self, request):
        serializer = VerifyTicketSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        ticket, result = verify_ticket(serializer.validated_data["code"], verifier_id=getattr(request.user, "id", None))
        body = {"result": result, "ticket": TicketSerializer(ticket).data}
        if result == "ALREADY_USED":
            body["detail"] = "This ticket was already scanned and cannot be used again."
            return Response(body, status=status.HTTP_409_CONFLICT)
        body["detail"] = "Ticket accepted."
        return Response(body)

    @action(detail=True, methods=("post",), url_path="cancel")
    def cancel(self, request, pk=None):
        if user_role(request) not in ("ADMIN",):
            raise PermissionDenied("Only administrators can cancel tickets.")
        ticket = cancel_ticket(self.get_object(), actor_id=getattr(request.user, "id", None), reason=request.data.get("reason", "Cancelled by administrator."))
        return Response(self.get_serializer(ticket).data)


class InternalTicketIssueView(APIView):
    permission_classes = (IsInternalService,)

    def post(self, request):
        result = issue_tickets(request.data, correlation_id=getattr(request, "correlation_id", None))
        return Response(
            {"created": result["created"], "tickets": TicketSerializer(result["tickets"], many=True).data},
            status=status.HTTP_201_CREATED if result["created"] else status.HTTP_200_OK,
        )


class InternalBookingTicketCancelView(APIView):
    permission_classes = (IsInternalService,)

    def post(self, request, booking_id):
        from .services import cancel_booking_tickets

        cancelled = cancel_booking_tickets(booking_id, reason=request.data.get("reason", "Booking cancelled by an internal service."))
        return Response({"cancelled": cancelled})
