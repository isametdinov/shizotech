import os

from django.db import connection
from django.http import JsonResponse
from django.views.decorators.http import require_GET


def _payload(status, name):
    return {"status": status, "service": os.environ.get("SERVICE_NAME", name)}


@require_GET
def health(request):
    return JsonResponse(_payload("ok", "payment-service"))


@require_GET
def ready(request):
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
            cursor.fetchone()
    except Exception:
        return JsonResponse(_payload("not_ready", "payment-service"), status=503)
    return JsonResponse(_payload("ready", "payment-service"))


@require_GET
def service_root(request):
    return JsonResponse({"service": os.environ.get("SERVICE_NAME", "payment-service"), "status": "ok", "api": "/api/payments/"})
