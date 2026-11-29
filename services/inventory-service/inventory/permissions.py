from rest_framework.permissions import BasePermission


class IsServiceAdmin(BasePermission):
    def has_permission(self, request, view):
        return bool(request.auth and request.auth.get("role") == "ADMIN")
