import uuid

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import F, Q
from django.utils.text import Truncator


class Status(models.TextChoices):
    SUBMITTED = "submitted", "Submitted"
    UNDER_REVIEW = "under_review", "Under review"
    ASSIGNED = "assigned", "Assigned"
    IN_PROGRESS = "in_progress", "In progress"
    COMPLETED = "completed", "Completed"
    CLOSED = "closed", "Closed"


class Priority(models.TextChoices):
    LOW = "low", "Low"
    NORMAL = "normal", "Normal"
    HIGH = "high", "High"
    URGENT = "urgent", "Urgent"


class UpdateKind(models.TextChoices):
    PROGRESS = "progress", "Progress"
    COMPLETION = "completion", "Completion"


class AttachmentPurpose(models.TextChoices):
    SUBMISSION = "submission", "Submission"
    BEFORE = "before", "Before work"
    AFTER = "after", "After work"


class ServiceRequest(models.Model):
    reference = models.UUIDField(default=uuid.uuid4, editable=False, unique=True)
    submission_key = models.UUIDField(null=True, blank=True, editable=False)
    requester = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="service_requests"
    )
    room = models.ForeignKey("facilities.Room", on_delete=models.PROTECT)
    category = models.ForeignKey("facilities.Category", on_delete=models.PROTECT)
    description = models.TextField()
    status = models.CharField(max_length=16, choices=Status, default=Status.SUBMITTED)
    priority = models.CharField(max_length=8, choices=Priority, default=Priority.NORMAL)
    submitted_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    acknowledged_at = models.DateTimeField(null=True, blank=True)
    acknowledged_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, blank=True,
        related_name="acknowledged_requests",
    )
    closed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        indexes = [
            models.Index(fields=["requester", "-submitted_at"], name="request_owner_submitted_idx"),
            models.Index(fields=["status", "-submitted_at"], name="request_status_submitted_idx"),
            models.Index(fields=["completed_at"], name="request_completed_idx"),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=["requester", "submission_key"], name="request_submission_key_per_requester",
            ),
            models.CheckConstraint(condition=Q(status__in=Status.values), name="request_valid_status"),
            models.CheckConstraint(condition=Q(priority__in=Priority.values), name="request_valid_priority"),
            models.CheckConstraint(
                condition=Q(completed_at__isnull=True) | Q(completed_at__gte=F("submitted_at")),
                name="request_completion_order",
            ),
            models.CheckConstraint(
                condition=(
                    Q(acknowledged_at__isnull=True, acknowledged_by__isnull=True)
                    | Q(
                        acknowledged_at__isnull=False, acknowledged_by__isnull=False,
                        completed_at__isnull=False, acknowledged_at__gte=F("completed_at"),
                        acknowledged_by=F("requester"),
                    )
                ),
                name="request_valid_acknowledgment",
            ),
            models.CheckConstraint(
                condition=(
                    Q(closed_at__isnull=True)
                    | Q(completed_at__isnull=False, closed_at__gte=F("completed_at"))
                ),
                name="request_closure_order",
            ),
        ]

    @property
    def title(self):
        description = " ".join(self.description.split())
        return Truncator(description).chars(72) if description else "Maintenance request"

    def __str__(self):
        return self.title


class Assignment(models.Model):
    request = models.ForeignKey(ServiceRequest, on_delete=models.PROTECT, related_name="assignments")
    technician = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="maintenance_assignments"
    )
    assigned_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="dispatched_assignments"
    )
    assigned_at = models.DateTimeField(auto_now_add=True)
    ended_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        indexes = [
            models.Index(
                fields=["technician"], condition=Q(ended_at__isnull=True),
                name="assignment_active_tech_idx",
            )
        ]
        constraints = [
            models.UniqueConstraint(
                fields=["request"], condition=Q(ended_at__isnull=True),
                name="assignment_one_active_per_request",
            ),
            models.CheckConstraint(
                condition=Q(ended_at__isnull=True) | Q(ended_at__gte=F("assigned_at")),
                name="assignment_end_order",
            ),
        ]


class MaintenanceUpdate(models.Model):
    assignment = models.ForeignKey(Assignment, on_delete=models.PROTECT, related_name="updates")
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    note = models.TextField()
    operation_key = models.UUIDField(null=True, blank=True, editable=False)
    kind = models.CharField(max_length=16, choices=UpdateKind)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["assignment", "operation_key"], name="update_operation_key_per_assignment"),
            models.CheckConstraint(condition=Q(kind__in=UpdateKind.values), name="update_valid_kind")
        ]

    def clean(self):
        super().clean()
        if (
            self.assignment_id and self.author_id
            and Assignment.objects.filter(pk=self.assignment_id).exclude(technician_id=self.author_id).exists()
        ):
            raise ValidationError({"author": "The update author must be the assigned technician."})


class Attachment(models.Model):
    request = models.ForeignKey(ServiceRequest, on_delete=models.PROTECT, related_name="attachments")
    update = models.ForeignKey(
        MaintenanceUpdate, on_delete=models.PROTECT, null=True, blank=True, related_name="attachments"
    )
    uploader = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    storage_key = models.CharField(max_length=255, unique=True)
    purpose = models.CharField(max_length=12, choices=AttachmentPurpose)
    media_type = models.CharField(max_length=100)
    byte_size = models.PositiveBigIntegerField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.CheckConstraint(condition=Q(byte_size__gt=0), name="attachment_positive_size"),
            models.CheckConstraint(
                condition=Q(purpose__in=AttachmentPurpose.values), name="attachment_valid_purpose"
            ),
        ]

    def clean(self):
        super().clean()
        if (
            self.update_id and self.request_id
            and MaintenanceUpdate.objects.filter(pk=self.update_id)
            .exclude(assignment__request_id=self.request_id).exists()
        ):
            raise ValidationError({"update": "The update must belong to the same request."})


class StatusHistory(models.Model):
    request = models.ForeignKey(ServiceRequest, on_delete=models.PROTECT, related_name="status_history")
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    from_status = models.CharField(max_length=16, choices=Status, null=True, blank=True)
    to_status = models.CharField(max_length=16, choices=Status)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=Q(from_status__isnull=True) | Q(from_status__in=Status.values),
                name="history_valid_prior_status",
            ),
            models.CheckConstraint(condition=Q(to_status__in=Status.values), name="history_valid_status"),
        ]


class AuditEvent(models.Model):
    request = models.ForeignKey(
        ServiceRequest, on_delete=models.PROTECT, null=True, blank=True, related_name="audit_events"
    )
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    action = models.CharField(max_length=80)
    target_type = models.CharField(max_length=80)
    target_id = models.CharField(max_length=64)
    metadata = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
