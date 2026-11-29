import uuid
from dataclasses import dataclass

from .models import Payment


@dataclass
class ProviderResult:
    status: str
    reference: str = ""
    failure_code: str = ""
    detail: str = ""


class BasePaymentProvider:
    name = "base"

    def charge(self, payment: Payment) -> ProviderResult:
        raise NotImplementedError

    def refund(self, payment: Payment) -> ProviderResult:
        raise NotImplementedError


class MockPaymentProvider(BasePaymentProvider):
    """Deterministic local provider. It never touches a real card or bank.

    ``simulate`` comes from the authenticated request:
      * ``success``    -> SUCCEEDED immediately
      * ``failure``    -> FAILED with mock_declined
      * ``processing`` -> PROCESSING, settled by POST /api/payments/{id}/process/
    """

    name = "mock"

    def charge(self, payment: Payment) -> ProviderResult:
        # A payment that is already PROCESSING is being settled on a later
        # request; the deterministic local result is success.
        if payment.status == Payment.Status.PROCESSING:
            return ProviderResult(Payment.Status.SUCCEEDED, reference=f"mock_{uuid.uuid4().hex[:20]}", detail="Mock payment settled.")
        mode = (payment.simulate or "success").lower()
        if mode == "failure":
            return ProviderResult(Payment.Status.FAILED, failure_code="mock_declined", detail="The mock provider declined this test payment.")
        if mode == "processing":
            return ProviderResult(Payment.Status.PROCESSING, reference=f"mock_pending_{uuid.uuid4().hex[:16]}", detail="Mock payment is processing.")
        return ProviderResult(Payment.Status.SUCCEEDED, reference=f"mock_{uuid.uuid4().hex[:20]}", detail="Mock payment approved.")

    def refund(self, payment: Payment) -> ProviderResult:
        return ProviderResult(Payment.Status.REFUNDED, reference=f"mock_refund_{uuid.uuid4().hex[:16]}", detail="Mock refund recorded.")


def get_provider() -> BasePaymentProvider:
    return MockPaymentProvider()
