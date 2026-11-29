import hmac

from django.conf import settings
from rest_framework.permissions import BasePermission


class HasRole(BasePermission):
    """Allow access only when the validated JWT carries an allowed role."""

    allowed_roles: tuple = ()

    def has_permission(self, request, view):
        if not request.user or not request.user.is_authenticated:
            return False
        role = getattr(request.user, "role", None)
        if role is None and request.auth is not None:
            try:
                role = request.auth.get("role")
            except AttributeError:
                role = None
        return role in self.allowed_roles


class IsServiceAdmin(HasRole):
    allowed_roles = ("ADMIN",)


class IsAdminOrVerifier(HasRole):
    allowed_roles = ("ADMIN", "TICKET_VERIFIER")


class IsInternalService(BasePermission):
    """Shared-secret permission for service-to-service endpoints.

    Internal routes are never routed by the public gateway. The token is
    compared in constant time and can be rotated through one environment
    variable without reissuing user tokens.
    """

    message = "This endpoint is reserved for internal service calls."

    def has_permission(self, request, view):
        expected = getattr(settings, "INTERNAL_SERVICE_TOKEN", "")
        supplied = request.headers.get("X-Internal-Token", "")
        return bool(expected) and hmac.compare_digest(str(expected), str(supplied))


def user_role(request) -> str:
    role = getattr(request.user, "role", None)
    if role:
        return role
    try:
        return request.auth.get("role", "") if request.auth else ""
    except AttributeError:
        return ""


def is_admin(request) -> bool:
    return user_role(request) == "ADMIN"
