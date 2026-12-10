from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import APIException, ValidationError

from accounts.models import Role, User
from notifications.models import Notification, NotificationKind

from .evidence import evidence_storage
from .models import (
    Assignment, Attachment, AttachmentPurpose, AuditEvent, MaintenanceUpdate,
    ServiceRequest, Status, StatusHistory, UpdateKind,
)

PRIORITY_LOCKED_STATUSES = (Status.COMPLETED, Status.CLOSED)
ASSIGNABLE_STATUSES = (Status.UNDER_REVIEW, Status.ASSIGNED)


class WorkflowConflict(APIException):
    status_code = 409
    default_code = "workflow_conflict"


def _lock_request_for_dispatch(request_id, expected_updated_at):
    request = ServiceRequest.objects.select_for_update().get(pk=request_id)
    if expected_updated_at is not None and request.updated_at != expected_updated_at:
        raise WorkflowConflict("This request changed since you opened it. Review the current details before trying again.")
    return request


def _transition(request, actor, target):
    previous = request.status
    request.status = target
    request.save(update_fields=["status", "updated_at"])
    StatusHistory.objects.create(request=request, actor=actor, from_status=previous, to_status=target)
    Notification.objects.get_or_create(
        recipient=request.requester, request=request, kind=NotificationKind.STATUS,
        event_key=f"status:{request.pk}:{target}",
    )


def review_request(*, request_id, actor, expected_updated_at=None):
    with transaction.atomic():
        request = _lock_request_for_dispatch(request_id, expected_updated_at)
        if request.status != Status.SUBMITTED:
            raise WorkflowConflict("Only submitted requests can enter review.")
        _transition(request, actor, Status.UNDER_REVIEW)
        AuditEvent.objects.create(request=request, actor=actor, action="request.reviewed", target_type="service_request", target_id=str(request.pk))
        return request


def set_priority(*, request_id, actor, priority, expected_updated_at=None):
    with transaction.atomic():
        request = _lock_request_for_dispatch(request_id, expected_updated_at)
        if request.status in PRIORITY_LOCKED_STATUSES:
            raise WorkflowConflict("Priority cannot change after work is completed.")
        old = request.priority
        request.priority = priority
        request.save(update_fields=["priority", "updated_at"])
        AuditEvent.objects.create(request=request, actor=actor, action="request.priority_changed", target_type="service_request", target_id=str(request.pk), metadata={"from": old, "to": priority})
        return request


def assign_request(*, request_id, actor, technician_id, expected_updated_at=None):
    with transaction.atomic():
        request = _lock_request_for_dispatch(request_id, expected_updated_at)
        if request.status not in ASSIGNABLE_STATUSES:
            raise WorkflowConflict("Technicians can be assigned while a request is under review or assigned.")
        technician = User.objects.select_for_update().filter(pk=technician_id, role=Role.TECHNICIAN, is_active=True).first()
        if technician is None:
            raise ValidationError({"technician": "Select an active technician."})
        active = request.assignments.filter(ended_at__isnull=True).first()
        if active and active.technician_id != technician.pk:
            active.ended_at = timezone.now()
            active.save(update_fields=["ended_at"])
        assignment, _ = Assignment.objects.get_or_create(request=request, technician=technician, ended_at=None, defaults={"assigned_by": actor})
        if request.status != Status.ASSIGNED:
            _transition(request, actor, Status.ASSIGNED)
        else:
            request.save(update_fields=["updated_at"])
        Notification.objects.get_or_create(recipient=technician, request=request, kind=NotificationKind.ASSIGNMENT, event_key=f"assignment:{assignment.pk}")
        AuditEvent.objects.create(request=request, actor=actor, action="request.assigned", target_type="assignment", target_id=str(assignment.pk), metadata={"technician_id": technician.pk})
        return assignment


def start_request(*, request_id, actor):
    with transaction.atomic():
        request = ServiceRequest.objects.select_for_update().get(pk=request_id)
        assignment = request.assignments.filter(technician=actor, ended_at__isnull=True).first()
        if assignment is None:
            raise WorkflowConflict("Only the assigned technician can start this request.")
        if request.status != Status.ASSIGNED:
            raise WorkflowConflict("Only assigned requests can start work.")
        _transition(request, actor, Status.IN_PROGRESS)
        AuditEvent.objects.create(request=request, actor=actor, action="request.started", target_type="service_request", target_id=str(request.pk))
        return request


def add_update(*, request_id, actor, note, kind=UpdateKind.PROGRESS, photo=None, operation_key=None):
    with transaction.atomic():
        request = ServiceRequest.objects.select_for_update().get(pk=request_id)
        assignment = request.assignments.filter(technician=actor, ended_at__isnull=True).first()
        if assignment is not None and operation_key is not None:
            recorded = assignment.updates.filter(operation_key=operation_key).first()
            if recorded is not None:
                if recorded.note != note:
                    raise WorkflowConflict("This progress note was already submitted with different text.")
                return recorded
        if assignment is None or request.status != Status.IN_PROGRESS:
            raise WorkflowConflict("Only the assigned technician can add progress to active work.")
        update = MaintenanceUpdate.objects.create(
            assignment=assignment, author=actor, note=note, kind=kind, operation_key=operation_key,
        )
        if photo is not None:
            storage = evidence_storage()
            key = storage.save(f"requests/{request.reference}/after/{photo.name}", photo)
            Attachment.objects.create(request=request, update=update, uploader=actor, storage_key=key, purpose=AttachmentPurpose.AFTER, media_type="image/jpeg", byte_size=photo.size)
        return update


def complete_request(*, request_id, actor, note, photo):
    with transaction.atomic():
        request = ServiceRequest.objects.select_for_update().get(pk=request_id)
        assignment = request.assignments.filter(technician=actor, ended_at__isnull=True).first()
        if assignment is None or request.status != Status.IN_PROGRESS:
            raise WorkflowConflict("Only the assigned technician can complete active work.")
        update = MaintenanceUpdate.objects.create(assignment=assignment, author=actor, note=note, kind=UpdateKind.COMPLETION)
        storage = evidence_storage()
        key = storage.save(f"requests/{request.reference}/after/{photo.name}", photo)
        Attachment.objects.create(request=request, update=update, uploader=actor, storage_key=key, purpose=AttachmentPurpose.AFTER, media_type="image/jpeg", byte_size=photo.size)
        request.completed_at = timezone.now()
        request.save(update_fields=["completed_at", "updated_at"])
        _transition(request, actor, Status.COMPLETED)
        AuditEvent.objects.create(request=request, actor=actor, action="request.completed", target_type="service_request", target_id=str(request.pk))
        return request


def acknowledge_request(*, request_id, actor):
    with transaction.atomic():
        request = ServiceRequest.objects.select_for_update().get(pk=request_id)
        if request.requester_id != actor.pk or request.status != Status.COMPLETED:
            raise WorkflowConflict("Only the requester can acknowledge completed work.")
        if request.acknowledged_at is not None:
            return request
        request.acknowledged_at = timezone.now()
        request.acknowledged_by = actor
        request.save(update_fields=["acknowledged_at", "acknowledged_by", "updated_at"])
        AuditEvent.objects.create(request=request, actor=actor, action="request.acknowledged", target_type="service_request", target_id=str(request.pk))
        return request


def close_request(*, request_id, actor, expected_updated_at=None):
    with transaction.atomic():
        request = _lock_request_for_dispatch(request_id, expected_updated_at)
        if request.status != Status.COMPLETED or request.acknowledged_at is None:
            raise WorkflowConflict("A completed request must be acknowledged before closure.")
        request.closed_at = timezone.now()
        request.save(update_fields=["closed_at", "updated_at"])
        _transition(request, actor, Status.CLOSED)
        AuditEvent.objects.create(request=request, actor=actor, action="request.closed", target_type="service_request", target_id=str(request.pk))
        return request
