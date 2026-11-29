from django.db.models import Q
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from clife.auth import IsInternalService, is_admin
from clife.http import UpstreamRejected, service_request

from .models import Booking
from .serializers import BookingSerializer, CreateBookingSerializer
from .services import cancel_booking, confirm_booking, create_booking, fail_booking, issue_tickets


class BookingViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    serializer_class = BookingSerializer
    permission_classes = (IsAuthenticated,)

    def get_queryset(self):
        queryset = Booking.objects.prefetch_related("history")
        if not is_admin(self.request):
            queryset = queryset.filter(customer_id=self.request.user.id)
        if self.request.query_params.get("status"):
            queryset = queryset.filter(status=self.request.query_params["status"].upper())
        if self.request.query_params.get("event_id"):
            queryset = queryset.filter(event_id=self.request.query_params["event_id"])
        return queryset

    def create(self, request):
        serializer = CreateBookingSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        booking, created = create_booking(
            request.user.id,
            serializer.validated_data["hold_id"],
            correlation_id=getattr(request, "correlation_id", None),
        )
        output = self.get_serializer(booking)
        return Response(output.data, status=status.HTTP_201_CREATED if created else status.HTTP_200_OK)

    @action(detail=True, methods=("post",), url_path="cancel")
    def cancel(self, request, pk=None):
        booking = self.get_object()
        admin = is_admin(request)
        if booking.status == Booking.Status.CONFIRMED and not admin:
            raise PermissionDenied("Confirmed bookings can only be cancelled by an administrator.")
        if admin and booking.status == Booking.Status.CONFIRMED and booking.payment_id:
            try:
                service_request("payment", "POST", f"internal/payments/{booking.payment_id}/refund/", payload={"reason": request.data.get("reason", "booking_cancelled")})
            except UpstreamRejected as exc:
                return Response({"detail": "The payment could not be refunded.", "upstream": exc.detail}, status=status.HTTP_409_CONFLICT)
        booking = cancel_booking(
            booking,
            actor="admin" if admin else "customer",
            reason=request.data.get("reason", "Cancelled by administrator." if admin else "Cancelled by customer."),
            allow_confirmed=admin,
        )
        return Response(self.get_serializer(booking).data)


class InternalBookingDetailView(APIView):
    permission_classes = (IsInternalService,)

    def get(self, request, booking_id):
        booking = Booking.objects.filter(pk=booking_id).first()
        if booking is None:
            return Response({"detail": "Booking not found."}, status=status.HTTP_404_NOT_FOUND)
        return Response({
            "id": str(booking.id),
            "customer_id": str(booking.customer_id),
            "event_id": str(booking.event_id),
            "hold_id": str(booking.hold_id),
            "amount": str(booking.total_price),
            "currency": booking.currency,
            "status": booking.status,
            "payment_id": str(booking.payment_id) if booking.payment_id else None,
            "expires_at": booking.expires_at.isoformat(),
            "event_title": booking.event_title,
        })


class InternalPaymentSucceededView(APIView):
    permission_classes = (IsInternalService,)

    def post(self, request, booking_id):
        payment_id = request.data.get("payment_id")
        booking = confirm_booking(booking_id, payment_id=payment_id, actor="payment-service")
        return Response(BookingSerializer(booking).data)


class InternalPaymentFailedView(APIView):
    permission_classes = (IsInternalService,)

    def post(self, request, booking_id):
        booking = fail_booking(
            booking_id,
            reason=request.data.get("reason", "Payment failed."),
            payment_id=request.data.get("payment_id"),
        )
        return Response(BookingSerializer(booking).data)


class InternalBookingCancelView(APIView):
    permission_classes = (IsInternalService,)

    def post(self, request, booking_id):
        booking = Booking.objects.filter(pk=booking_id).first()
        if booking is None:
            return Response({"detail": "Booking not found."}, status=status.HTTP_404_NOT_FOUND)
        booking = cancel_booking(
            booking,
            actor=request.data.get("actor", "payment-service"),
            reason=request.data.get("reason", "Refunded payment."),
            allow_confirmed=True,
        )
        return Response(BookingSerializer(booking).data)


class InternalTicketRetryView(APIView):
    permission_classes = (IsInternalService,)

    def post(self, request, booking_id):
        booking = Booking.objects.filter(pk=booking_id, status=Booking.Status.CONFIRMED).first()
        if booking is None:
            return Response({"detail": "Confirmed booking not found."}, status=status.HTTP_404_NOT_FOUND)
        return Response(issue_tickets(booking) or {"detail": "Ticket issue is queued for retry."})
