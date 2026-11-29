import uuid
from contextvars import ContextVar

from django.utils.deprecation import MiddlewareMixin

correlation_id = ContextVar("correlation_id", default="-")


class CorrelationIdFilter:
    def filter(self, record):
        record.correlation_id = correlation_id.get()
        return True


class CorrelationIdMiddleware(MiddlewareMixin):
    """Accept or create a correlation id and echo it on the response."""

    def process_request(self, request):
        incoming = request.headers.get("X-Correlation-ID") or request.headers.get("X-Request-ID")
        try:
            value = str(uuid.UUID(incoming))
        except (TypeError, ValueError, AttributeError):
            value = str(uuid.uuid4())
        request.correlation_id = value
        correlation_id.set(value)

    def process_response(self, request, response):
        value = getattr(request, "correlation_id", correlation_id.get())
        response["X-Correlation-ID"] = value
        response["X-Request-ID"] = request.headers.get("X-Request-ID", value)
        return response
