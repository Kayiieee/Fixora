from django.conf import settings
from django.db import models
from django.db.models import F, Q


class NotificationKind(models.TextChoices):
    ASSIGNMENT = "assignment", "Assignment"
    STATUS = "status", "Status change"


class Notification(models.Model):
    recipient = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="notifications"
    )
    request = models.ForeignKey("maintenance.ServiceRequest", on_delete=models.PROTECT)
    kind = models.CharField(max_length=16, choices=NotificationKind)
    event_key = models.CharField(max_length=120)
    created_at = models.DateTimeField(auto_now_add=True)
    read_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        indexes = [models.Index(fields=["recipient", "read_at"], name="notification_inbox_idx")]
        constraints = [
            models.UniqueConstraint(fields=["recipient", "event_key"], name="notification_unique_event"),
            models.CheckConstraint(
                condition=Q(kind__in=NotificationKind.values), name="notification_valid_kind"
            ),
            models.CheckConstraint(
                condition=Q(read_at__isnull=True) | Q(read_at__gte=F("created_at")),
                name="notification_read_order",
            ),
        ]
