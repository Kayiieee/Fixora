from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db.models import Avg, Count, DurationField, ExpressionWrapper, F, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_http_methods

from accounts.models import Role, User
from accounts.permissions import has_role

from .access import visible_requests
from .models import Assignment, AuditEvent, ServiceRequest, Status
from .workflow import assign_request, close_request, review_request, set_priority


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
    if request.method == "POST":
        action = request.POST.get("action")
        if action == "review": review_request(request_id=pk, actor=request.user)
        elif action == "priority": set_priority(request_id=pk, actor=request.user, priority=request.POST.get("priority"))
        elif action == "assign": assign_request(request_id=pk, actor=request.user, technician_id=request.POST.get("technician"))
        elif action == "close": close_request(request_id=pk, actor=request.user)
        return redirect("operations-request-detail", pk=pk)
    return render(request, "maintenance/request_detail.html", {"service_request": service_request, "technicians": User.objects.filter(role=Role.TECHNICIAN, is_active=True).order_by("username"), "priorities": ServiceRequest._meta.get_field("priority").choices})


@login_required
def reports(request):
    _admin(request)
    completed = ServiceRequest.objects.filter(status__in=[Status.COMPLETED, Status.CLOSED], completed_at__isnull=False)
    turnaround = completed.annotate(duration=ExpressionWrapper(F("completed_at") - F("submitted_at"), output_field=DurationField())).aggregate(value=Avg("duration"))["value"]
    return render(request, "maintenance/reports.html", {"pending": ServiceRequest.objects.filter(status__in=[Status.SUBMITTED, Status.UNDER_REVIEW, Status.ASSIGNED, Status.IN_PROGRESS]).count(), "completed": completed.count(), "average_turnaround": turnaround, "workload": Assignment.objects.filter(ended_at__isnull=True).values("technician__username").annotate(total=Count("id")).order_by("-total", "technician__username"), "audits": AuditEvent.objects.select_related("actor", "request").order_by("-created_at")[:50]})
