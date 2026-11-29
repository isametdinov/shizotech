import os
from django.db import connection
from django.http import JsonResponse
from django.views.decorators.http import require_GET

@require_GET
def health(request):
    return JsonResponse({"status": "ok", "service": os.environ.get("SERVICE_NAME", "inventory-service")})

@require_GET
def ready(request):
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
            cursor.fetchone()
    except Exception:
        return JsonResponse({"status": "not_ready", "service": os.environ.get("SERVICE_NAME", "inventory-service")}, status=503)
    return JsonResponse({"status": "ready", "service": os.environ.get("SERVICE_NAME", "inventory-service")})

@require_GET
def service_root(request):
    return JsonResponse({"service": os.environ.get("SERVICE_NAME", "inventory-service"), "status": "scaffold", "message": "Business API is not implemented in Phase 0."})
