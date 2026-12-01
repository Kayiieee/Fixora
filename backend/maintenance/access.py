from accounts.models import Role
from accounts.permissions import has_role

from .models import ServiceRequest


def visible_requests(user, queryset=None):
    if queryset is None:
        queryset = ServiceRequest.objects.all()
    if has_role(user, Role.ADMINISTRATOR):
        return queryset
    if has_role(user, Role.REQUESTER):
        return queryset.filter(requester=user)
    if has_role(user, Role.TECHNICIAN):
        return queryset.filter(assignments__technician=user, assignments__ended_at__isnull=True)
    return queryset.none()


def visible_request_children(user, queryset):
    """Scope models with a direct request FK, including attachments and history."""
    return queryset.filter(request__in=visible_requests(user))
