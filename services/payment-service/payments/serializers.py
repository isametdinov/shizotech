from rest_framework import serializers

from .models import Payment, PaymentEvent


class CreatePaymentSerializer(serializers.Serializer):
    booking_id = serializers.UUIDField()
    simulate = serializers.ChoiceField(choices=("success", "failure", "processing"), default="success")
    idempotency_key = serializers.CharField(max_length=120, required=False, allow_blank=True)


class PaymentEventSerializer(serializers.ModelSerializer):
    class Meta:
        model = PaymentEvent
        fields = ("status", "detail", "created_at")


class PaymentSerializer(serializers.ModelSerializer):
    events = PaymentEventSerializer(many=True, read_only=True)

    class Meta:
        model = Payment
        fields = (
            "id", "booking_id", "customer_id", "amount", "currency", "status", "provider",
            "provider_reference", "idempotency_key", "failure_code", "created_at", "updated_at",
            "processed_at", "refunded_at", "events",
        )
        read_only_fields = fields
