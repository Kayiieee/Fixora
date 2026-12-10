import logging

from django.db import transaction
from django.shortcuts import get_object_or_404
from rest_framework.exceptions import APIException, ValidationError

from accounts.models import User
from facilities.models import Category, Room

from .access import visible_requests
from .evidence import evidence_storage
from .models import Attachment, AttachmentPurpose, AuditEvent, ServiceRequest, Status, StatusHistory

logger = logging.getLogger(__name__)


class RequestConflict(APIException):
    status_code = 409
    default_detail = "Only submitted requests can be edited."
    default_code = "request_not_editable"


def _validate_references(*, room=None, category=None):
    if room is not None and not Room.objects.select_related("building").select_for_update().filter(
        pk=room.pk, active=True, building__active=True
    ).exists():
        raise ValidationError({"room": "Select an active room in an active building."})
    if category is not None and not Category.objects.select_for_update().filter(
        pk=category.pk, active=True
    ).exists():
        raise ValidationError({"category": "Select an active maintenance category."})


def submit_request(*, requester, photo, submission_key=None, **fields):
    storage = evidence_storage()
    key = None
    try:
        with transaction.atomic(durable=True):
            if submission_key is not None:
                # Serialize retries for this requester before writing a file.
                User.objects.select_for_update().only("pk").get(pk=requester.pk)
                previous = ServiceRequest.objects.filter(requester=requester, submission_key=submission_key).first()
                if previous is not None:
                    return previous
            _validate_references(room=fields["room"], category=fields["category"])
            request = ServiceRequest.objects.create(requester=requester, submission_key=submission_key, **fields)
            key = f"requests/{request.reference}/{photo.name}"
            key = storage.save(key, photo)
            Attachment.objects.create(
                request=request, uploader=requester, storage_key=key, purpose=AttachmentPurpose.SUBMISSION,
                media_type="image/jpeg", byte_size=photo.size,
            )
            StatusHistory.objects.create(request=request, actor=requester, to_status=Status.SUBMITTED)
            return request
    except Exception:
        if key is not None:
            try:
                storage.delete(key)
            except OSError:
                logger.exception("Could not remove evidence after a failed request submission.")
        raise


@transaction.atomic
def edit_request(*, request_id, requester, **fields):
    request = get_object_or_404(visible_requests(requester).select_for_update(), pk=request_id)
    if request.status != Status.SUBMITTED:
        raise RequestConflict()
    if not fields:
        return request
    _validate_references(room=fields.get("room"), category=fields.get("category"))
    for key, value in fields.items():
        setattr(request, key, value)
    request.save(update_fields=[*fields, "updated_at"])
    AuditEvent.objects.create(
        request=request, actor=requester, action="request.edited",
        target_type="service_request", target_id=str(request.pk),
        metadata={"changed_fields": sorted(fields)},
    )
    return request
