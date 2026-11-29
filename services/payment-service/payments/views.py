from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from clife.auth import IsInternalService, is_admin

from .models import Payment
from .serializers import CreatePaymentSerializer, PaymentSerializer
from .services import PaymentConflict, create_payment, process_payment, refund_payment


class PaymentViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    serializer_class = PaymentSerializer
    permission_classes = (IsAuthenticated,)

    def get_queryset(self):
        queryset = Payment.objects.prefetch_related("events")
        if not is_admin(self.request):
            queryset = queryset.filter(customer_id=self.request.user.id)
        if self.request.query_params.get("status"):
            queryset = queryset.filter(status=self.request.query_params["status"].upper())
        if self.request.query_params.get("booking_id"):
            queryset = queryset.filter(booking_id=self.request.query_params["booking_id"])
        return queryset

    def create(self, request):
        serializer = CreatePaymentSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        payment, created = create_payment(
            request.user.id,
            serializer.validated_data["booking_id"],
            simulate=serializer.validated_data["simulate"],
            idempotency_key=serializer.validated_data.get("idempotency_key", ""),
            correlation_id=getattr(request, "correlation_id", None),
        )
        return Response(self.get_serializer(payment).data, status=status.HTTP_201_CREATED if created else status.HTTP_200_OK)

    @action(detail=True, methods=("post",), url_path="process")
    def process(self, request, pk=None):
        payment = self.get_object()
        if payment.status not in (Payment.Status.PROCESSING, Payment.Status.PENDING, Payment.Status.FAILED):
            raise PaymentConflict("This payment is already settled.")
        payment = process_payment(payment, actor="customer")
        return Response(self.get_serializer(payment).data)

    @action(detail=True, methods=("post",), url_path="refund")
    def refund(self, request, pk=None):
        if not is_admin(request):
            raise PermissionDenied("Only administrators can refund payments.")
        payment = self.get_object()
        payment = refund_payment(payment, actor="admin", reason=request.data.get("reason", "Refund requested by administrator."))
        return Response(self.get_serializer(payment).data)


class InternalPaymentRefundView(APIView):
    permission_classes = (IsInternalService,)

    def post(self, request, payment_id):
        payment = Payment.objects.filter(pk=payment_id).first()
        if payment is None:
            return Response({"detail": "Payment not found."}, status=status.HTTP_404_NOT_FOUND)
        payment = refund_payment(
            payment,
            actor="internal-service",
            reason=request.data.get("reason", "Refund requested by booking cancellation."),
            notify_booking=False,
        )
        return Response(PaymentSerializer(payment).data)
