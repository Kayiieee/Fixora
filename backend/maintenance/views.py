from uuid import UUID

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db.models import Count, OuterRef, Prefetch, Q, Subquery
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_http_methods, require_safe
from rest_framework.exceptions import ValidationError

from accounts.models import Role
from accounts.permissions import has_role
from facilities.models import Building

from .access import visible_request_children, visible_requests
from .evidence import PREVIEW_SIZE, evidence_storage, open_evidence_preview
from .forms import DispatchForm, ReportFiltersForm
from .models import Assignment, Attachment, AuditEvent, MaintenanceUpdate, Priority, ServiceRequest, Status, StatusHistory
from .workflow import (
    ASSIGNABLE_STATUSES, PRIORITY_LOCKED_STATUSES, WorkflowConflict,
    assign_request, close_request, review_request, set_priority,
)


def _admin(request):
    if not request.user.is_authenticated or not has_role(request.user, Role.ADMINISTRATOR):
        raise PermissionDenied


def _queryset(request):
    queryset = (
        ServiceRequest.objects.select_related("requester", "room__building", "category").prefetch_related(
            "assignments__technician",
            "attachments",
            Prefetch("status_history", queryset=StatusHistory.objects.select_related("actor").order_by("created_at", "pk")),
            Prefetch("audit_events", queryset=AuditEvent.objects.select_related("actor").order_by("-created_at", "-pk")),
        )
    )
    return visible_requests(request.user, queryset)


def _queue_parameters(params):
    return {
        name: value
        for name in ("q", "status", "priority", "building", "page")
        if (value := params.get(name, "").strip())
    }


@login_required
def dashboard(request):
    _admin(request)
    requests = visible_requests(request.user)
    counts = dict(requests.values_list("status").annotate(total=Count("pk")))
    buildings = dict(Building.objects.order_by("code").values_list("code", "name"))
    filters = _queue_parameters(request.GET)
    page_number = filters.pop("page", 1)

    active_assignee = Assignment.objects.filter(
        request_id=OuterRef("pk"), ended_at__isnull=True,
    ).values("technician__username")[:1]
    queryset = (
        requests.select_related("requester", "room__building")
        .only("reference", "description", "status", "priority", "submitted_at",
              "requester__username", "room__code", "room__building__code")
        .annotate(assignee=Subquery(active_assignee))
        .order_by("-submitted_at", "-pk")
    )
    for name, lookup, choices in (
        ("status", "status", Status.values),
        ("priority", "priority", Priority.values),
        ("building", "room__building__code", buildings),
    ):
        value = filters.get(name)
        if value in choices:
            queryset = queryset.filter(**{lookup: value})
        else:
            filters.pop(name, None)

    search = filters.get("q")
    if search:
        try:
            reference = UUID(search)
        except ValueError:
            queryset = queryset.filter(
                Q(reference__icontains=search) | Q(description__icontains=search) | Q(requester__username__icontains=search)
            )
        else:
            queryset = queryset.filter(reference=reference)

    paginator = Paginator(queryset, 25)
    page = paginator.get_page(page_number)
    return render(
        request,
        "maintenance/dashboard.html",
        {
            "page": page,
            "page_links": paginator.get_elided_page_range(page.number, on_each_side=1, on_ends=1),
            "filters": filters,
            "counts": counts,
            "statuses": Status.choices,
            "priorities": Priority.choices,
            "buildings": buildings.items(),
        },
    )


@login_required
@require_http_methods(["GET", "POST"])
def request_detail(request, pk):
    _admin(request)
    service_request = get_object_or_404(_queryset(request), pk=pk)
    queue_parameters = _queue_parameters(request.GET)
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
        return redirect(reverse("operations-request-detail", args=[pk], query=queue_parameters))

    action = form["action"].value()
    assignment = next((item for item in service_request.assignments.all() if item.ended_at is None), None)
    can_assign = service_request.status in ASSIGNABLE_STATUSES
    return render(
        request,
        "maintenance/request_detail.html",
        {
            "service_request": service_request,
            "preview_width": PREVIEW_SIZE[0],
            "preview_height": PREVIEW_SIZE[1],
            "queue_url": reverse("operations-dashboard", query=queue_parameters),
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
@require_safe
def request_attachment(request, pk, file_id, *, preview=False):
    _admin(request)
    attachments = visible_request_children(request.user, Attachment.objects.only("storage_key", "media_type"))
    attachment = get_object_or_404(attachments, pk=file_id, request_id=pk)
    storage = evidence_storage()
    try:
        if preview:
            photo = open_evidence_preview(storage, attachment.storage_key)
        else:
            photo = storage.open(attachment.storage_key, "rb")
    except (FileNotFoundError, PermissionError):
        raise Http404 from None
    response = FileResponse(
        photo,
        content_type="image/jpeg" if preview else attachment.media_type,
        filename="evidence-preview.jpg" if preview else "evidence.jpg",
    )
    response["Cache-Control"] = "private, no-store"
    response["X-Content-Type-Options"] = "nosniff"
    return response


@login_required
def reports(request):
    _admin(request)
    form = ReportFiltersForm(request.GET)
    context = {"filter_form": form, "report_timezone": settings.REPORT_TIME_ZONE}
    if not form.is_valid():
        return render(request, "maintenance/reports.html", context, status=400)

    scope = form.report_scope()
    technician = form.cleaned_data["technician"]
    audit_page = Paginator(scope.audit_events(), 25).get_page(request.GET.get("page"))
    parameters = {name: request.GET[name] for name, value in form.cleaned_data.items() if value is not None}
    parameters["page"] = audit_page.number
    if technician:
        assignments = scope.active_assignments().filter(technician=technician).select_related(
            "request__room__building", "request__category",
        ).order_by("-request__submitted_at", "-request_id")
        workload_page = Paginator(assignments, 25).get_page(request.GET.get("workload_page"))
        parameters["workload_page"] = workload_page.number
        context["workload_page"] = workload_page

    turnaround = scope.turnaround()
    context.update(
        pending=scope.pending_requests().count(),
        completed=turnaround["count"],
        average_turnaround=turnaround["average"],
        workload=scope.workload(),
        technician=technician,
        audit_page=audit_page,
        parameters=parameters,
    )
    return render(request, "maintenance/reports.html", context)
