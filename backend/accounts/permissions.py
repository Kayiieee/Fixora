from rest_framework.permissions import BasePermission

from .models import Role


def has_role(user, *roles):
    return user.is_authenticated and user.is_active and user.role in roles


class IsMaintenanceAdministrator(BasePermission):
    def has_permission(self, request, view):
        return has_role(request.user, Role.ADMINISTRATOR)
