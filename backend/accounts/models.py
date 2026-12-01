from django.contrib.auth.models import AbstractUser, UserManager
from django.db import models


class Role(models.TextChoices):
    REQUESTER = "requester", "Requester"
    ADMINISTRATOR = "administrator", "Maintenance administrator"
    TECHNICIAN = "technician", "Technician"


class FixoraUserManager(UserManager):
    def create_superuser(self, username, email=None, password=None, **extra_fields):
        extra_fields.setdefault("role", Role.ADMINISTRATOR)
        return super().create_superuser(username, email, password, **extra_fields)


class User(AbstractUser):
    display_name = models.CharField(max_length=150, blank=True)
    role = models.CharField(max_length=20, choices=Role, default=Role.REQUESTER)

    objects = FixoraUserManager()

    class Meta(AbstractUser.Meta):
        constraints = [
            models.CheckConstraint(condition=models.Q(role__in=Role.values), name="user_valid_role")
        ]


class MobileSession(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="mobile_sessions")
    access_digest = models.CharField(max_length=64, unique=True)
    refresh_digest = models.CharField(max_length=64, unique=True)
    auth_hash = models.CharField(max_length=64)
    access_expires_at = models.DateTimeField()
    expires_at = models.DateTimeField()

    class Meta:
        indexes = [models.Index(fields=["user", "expires_at"], name="mobile_user_expiry_idx")]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(access_expires_at__lte=models.F("expires_at")),
                name="mobile_access_before_session_end",
            )
        ]
