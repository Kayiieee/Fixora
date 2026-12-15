from django.conf import settings
from django.contrib.auth.backends import BaseBackend
from django.utils.crypto import constant_time_compare

from .models import Role, User


DEMO_ADMIN_USERNAME = f"demo-{Role.ADMINISTRATOR}"


def _demo_administrator(pk=None):
    if not settings.DEBUG or not settings.DEMO_ADMIN_PASSWORD:
        return None
    users = User.objects.filter(
        username=DEMO_ADMIN_USERNAME, role=Role.ADMINISTRATOR,
        is_active=True, is_staff=False, is_superuser=False,
    )
    if pk is not None:
        users = users.filter(pk=pk)
    user = users.first()
    if user is not None and not user.has_usable_password():
        return user
    return None


def demo_administrator_credentials():
    if _demo_administrator() is not None:
        return {"username": DEMO_ADMIN_USERNAME, "password": settings.DEMO_ADMIN_PASSWORD}
    return None


class DemoAdministratorBackend(BaseBackend):
    def authenticate(self, request, username=None, password=None):
        route = getattr(request, "resolver_match", None)
        if (
            getattr(route, "url_name", None) == "administrator_login"
            and username == DEMO_ADMIN_USERNAME
            and password
            and constant_time_compare(password, settings.DEMO_ADMIN_PASSWORD)
        ):
            return _demo_administrator()
        return None

    def get_user(self, user_id):
        return _demo_administrator(pk=user_id)
