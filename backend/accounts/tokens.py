import hashlib
import secrets
from datetime import timedelta

from django.db import transaction
from django.utils import timezone
from django.utils.crypto import constant_time_compare
from rest_framework.authentication import BaseAuthentication, get_authorization_header
from rest_framework.exceptions import AuthenticationFailed

from .models import MobileSession, User

ACCESS_LIFETIME = timedelta(minutes=15)
SESSION_LIFETIME = timedelta(days=7)


def digest_token(token):
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def _rotate_credentials(session, now):
    access = secrets.token_urlsafe(32)
    refresh = secrets.token_urlsafe(32)
    session.access_digest = digest_token(access)
    session.refresh_digest = digest_token(refresh)
    session.access_expires_at = min(now + ACCESS_LIFETIME, session.expires_at)
    session.save()
    return {
        "access": access,
        "refresh": refresh,
        "access_expires_at": session.access_expires_at,
        "refresh_expires_at": session.expires_at,
    }


@transaction.atomic
def create_mobile_session(user):
    current_user = User.objects.select_for_update().filter(pk=user.pk, is_active=True).first()
    if current_user is None or not constant_time_compare(
        current_user.get_session_auth_hash(), user.get_session_auth_hash()
    ):
        raise AuthenticationFailed("Invalid username or password.")
    now = timezone.now()
    MobileSession.objects.filter(user=user, expires_at__lte=now).delete()
    session = MobileSession(
        user=user, expires_at=now + SESSION_LIFETIME, auth_hash=user.get_session_auth_hash()
    )
    return _rotate_credentials(session, now)


def _account_can_use_session(session):
    return session.user.is_active and constant_time_compare(
        session.auth_hash, session.user.get_session_auth_hash()
    )


@transaction.atomic
def refresh_mobile_session(refresh):
    session = (
        MobileSession.objects.select_related("user").select_for_update(of=("self",))
        .filter(refresh_digest=digest_token(refresh)).first()
    )
    now = timezone.now()
    if session is None or session.expires_at <= now or not _account_can_use_session(session):
        raise AuthenticationFailed("Invalid or expired refresh token.")
    return _rotate_credentials(session, now)


def revoke_mobile_session(refresh):
    MobileSession.objects.filter(refresh_digest=digest_token(refresh)).delete()


class MobileTokenAuthentication(BaseAuthentication):
    def authenticate_header(self, request):
        return "Bearer"

    def authenticate(self, request):
        header = get_authorization_header(request)
        if not header:
            return None
        parts = header.split()
        if len(parts) != 2 or parts[0].lower() != b"bearer" or len(parts[1]) != 43:
            raise AuthenticationFailed("Invalid authorization header.")
        try:
            token = parts[1].decode("ascii")
        except UnicodeDecodeError:
            raise AuthenticationFailed("Invalid authorization header.") from None

        session = (
            MobileSession.objects.select_related("user")
            .filter(access_digest=digest_token(token), access_expires_at__gt=timezone.now()).first()
        )
        if session is None or not _account_can_use_session(session):
            raise AuthenticationFailed("Invalid or expired access token.")
        return session.user, session
