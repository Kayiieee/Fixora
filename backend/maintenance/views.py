from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db.models import Avg, Count, DurationField, ExpressionWrapper, F, Q
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_http_methods
from rest_framework.exceptions import ValidationError

from accounts.models import Role
from accounts.permissions import has_role

from .access import visible_requests
from .evidence import evidence_storage
from .forms import DispatchForm
from .models import Assignment, Attachment, AuditEvent, MaintenanceUpdate, ServiceRequest, Status
from .workflow import (
    ASSIGNABLE_STATUSES, PRIORITY_LOCKED_STATUSES, WorkflowConflict,
    assign_request, close_request, review_request, set_priority,
)


def _admin(request):
    if not request.user.is_authenticated or not has_role(request.user, Role.ADMINISTRATOR):
        raise PermissionDenied


def _queryset(request):
    return visible_requests(request.user, ServiceRequest.objects.select_related("requester", "room__building", "category").prefetch_related("assignments__technician", "status_history__actor", "audit_events__actor", "attachments").order_by("-submitted_at", "-pk"))


@login_required
def dashboard(request):
    _admin(request)
    queryset = _queryset(request)
    status_filter, search = request.GET.get("status", "").strip(), request.GET.get("q", "").strip()
    if status_filter in Status.values:
        queryset = queryset.filter(status=status_filter)
    if search:
        queryset = queryset.filter(Q(reference__icontains=search) | Q(description__icontains=search) | Q(requester__username__icontains=search))
    counts = {status: ServiceRequest.objects.filter(status=status).count() for status, _ in Status.choices}
    return render(request, "maintenance/dashboard.html", {"requests": queryset[:100], "counts": counts, "statuses": Status.choices, "selected_status": status_filter, "search": search})


@login_required
@require_http_methods(["GET", "POST"])
def request_detail(request, pk):
    _admin(request)
    service_request = get_object_or_404(_queryset(request), pk=pk)
    initial_form = DispatchForm(initial={"priority": service_request.priority})
    form = DispatchForm(request.POST) if request.method == "POST" else initial_form
    if request.method == "POST" and form.is_valid():
        action = form.cleaned_data["action"]
        dispatch = {"request_id": pk, "actor": request.user, "expected_updated_at": form.cleaned_data["revision"]}
        try:
            if action == "review":
                review_request(**dispatch)
                messages.success(request, "Request moved to review.")
            elif action == "priority":
                set_priority(**dispatch, priority=form.cleaned_data["priority"])
                messages.success(request, "Priority saved.")
            elif action == "assign":
                assign_request(**dispatch, technician_id=form.cleaned_data["technician"].pk)
                messages.success(request, "Technician assigned.")
            elif action == "close":
                close_request(**dispatch)
                messages.success(request, "Request closed.")
        except WorkflowConflict as error:
            messages.error(request, str(error.detail))
        except ValidationError as error:
            messages.error(request, error.detail["technician"][0])
        return redirect("operations-request-detail", pk=pk)

    action = form["action"].value()
    assignment = next((item for item in service_request.assignments.all() if item.ended_at is None), None)
    can_assign = service_request.status in ASSIGNABLE_STATUSES
    return render(
        request,
        "maintenance/request_detail.html",
        {
            "service_request": service_request,
            "assigned_technician": assignment.technician if assignment else None,
            "work_notes": MaintenanceUpdate.objects.filter(assignment__request=service_request)
            .select_related("author").order_by("-created_at", "-pk"),
            "form": form,
            "priority_field": (form if action == "priority" else initial_form)["priority"],
            "technician_field": (form if action == "assign" else initial_form)["technician"],
            "dispatch_revision": service_request.updated_at.isoformat(),
            "can_review": service_request.status == Status.SUBMITTED,
            "can_set_priority": service_request.status not in PRIORITY_LOCKED_STATUSES,
            "can_assign": can_assign,
            "has_technicians": can_assign and form.fields["technician"].queryset.exists(),
            "can_close": service_request.status == Status.COMPLETED and service_request.acknowledged_at is not None,
        },
        status=400 if form.is_bound else 200,
    )


@login_required
def request_attachment(request, pk, file_id):
    _admin(request)
    service_request = get_object_or_404(_queryset(request), pk=pk)
    attachment = get_object_or_404(Attachment, pk=file_id, request=service_request)
    try:
        photo = evidence_storage().open(attachment.storage_key)
    except FileNotFoundError:
        raise Http404 from None
    response = FileResponse(photo, content_type=attachment.media_type, filename="evidence.jpg")
    response["Cache-Control"] = "private, no-store"
    response["X-Content-Type-Options"] = "nosniff"
    return response


@login_required
def reports(request):
    _admin(request)
    completed = ServiceRequest.objects.filter(status__in=[Status.COMPLETED, Status.CLOSED], completed_at__isnull=False)
    turnaround = completed.annotate(duration=ExpressionWrapper(F("completed_at") - F("submitted_at"), output_field=DurationField())).aggregate(value=Avg("duration"))["value"]
    return render(request, "maintenance/reports.html", {"pending": ServiceRequest.objects.filter(status__in=[Status.SUBMITTED, Status.UNDER_REVIEW, Status.ASSIGNED, Status.IN_PROGRESS]).count(), "completed": completed.count(), "average_turnaround": turnaround, "workload": Assignment.objects.filter(ended_at__isnull=True).values("technician__username").annotate(total=Count("id")).order_by("-total", "technician__username"), "audits": AuditEvent.objects.select_related("actor", "request").order_by("-created_at")[:50]})
