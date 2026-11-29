import logging
import time
import uuid

import requests
from django.conf import settings
from rest_framework.exceptions import APIException

from .logging import correlation_id

logger = logging.getLogger(__name__)


class UpstreamServiceError(APIException):
    status_code = 502
    default_detail = "A required CinemaLife service is temporarily unavailable."
    default_code = "upstream_unavailable"


class UpstreamRejected(APIException):
    status_code = 409
    default_detail = "The upstream service rejected this operation."
    default_code = "upstream_rejected"


def service_request(service: str, method: str, path: str, *, payload=None, params=None, timeout=6, retries=2, raise_for_status=True):
    """Call another service with retries, correlation and internal auth.

    Only idempotent operations should use the default retry count. Retrying a
    payment capture is prevented at the endpoint level with idempotency keys.
    """
    base_url = settings.SERVICE_URLS[service].rstrip("/")
    url = f"{base_url}/{path.lstrip('/')}"
    headers = {
        "Accept": "application/json",
        "X-Internal-Token": settings.INTERNAL_SERVICE_TOKEN,
        "X-Correlation-ID": correlation_id.get() if correlation_id.get() != "-" else str(uuid.uuid4()),
    }
    last_error = None
    for attempt in range(retries + 1):
        try:
            response = requests.request(
                method.upper(), url, json=payload, params=params, headers=headers, timeout=timeout
            )
        except requests.RequestException as exc:
            last_error = exc
            logger.warning("service call failed service=%s method=%s path=%s attempt=%s error=%s", service, method, path, attempt + 1, exc)
            if attempt < retries:
                time.sleep(0.15 * (attempt + 1))
                continue
            raise UpstreamServiceError(f"{service} is unreachable.") from exc
        if response.status_code >= 500 and attempt < retries:
            last_error = response
            time.sleep(0.15 * (attempt + 1))
            continue
        if not raise_for_status:
            return response
        if response.status_code >= 400:
            try:
                detail = response.json()
            except ValueError:
                detail = {"detail": response.text[:500]}
            if response.status_code in (400, 404, 409, 422):
                raise UpstreamRejected(detail)
            raise UpstreamServiceError(f"{service} returned HTTP {response.status_code}.")
        if response.content:
            try:
                return response.json()
            except ValueError:
                return {}
        return {}
    raise UpstreamServiceError(f"{service} did not answer.") from last_error


def health_probe(service: str, timeout=2) -> bool:
    try:
        response = requests.get(f"{settings.SERVICE_URLS[service].rstrip('/')}/health/", timeout=timeout)
        return response.status_code == 200
    except requests.RequestException:
        return False
