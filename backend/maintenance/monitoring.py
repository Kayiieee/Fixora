from django.db.models import Avg, Count, DurationField, ExpressionWrapper, F
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.models import Role
from accounts.permissions import has_role

from .models import Assignment, AuditEvent, ServiceRequest, Status


class AdminReportView(APIView):
    permission_classes = (IsAuthenticated,)

    def initial(self, request, *args, **kwargs):
        super().initial(request, *args, **kwargs)
        if not has_role(request.user, Role.ADMINISTRATOR):
            from rest_framework.exceptions import PermissionDenied
            raise PermissionDenied("Administrator access required.")


class PendingReportView(AdminReportView):
    def get(self, request):
        queryset = ServiceRequest.objects.filter(status__in=[Status.SUBMITTED, Status.UNDER_REVIEW, Status.ASSIGNED, Status.IN_PROGRESS]).select_related("room__building", "category")
        return Response({"count": queryset.count(), "results": [{"id": item.pk, "reference": str(item.reference), "status": item.status, "priority": item.priority, "submitted_at": item.submitted_at} for item in queryset.order_by("submitted_at", "pk")]})


class CompletedReportView(AdminReportView):
    def get(self, request):
        queryset = ServiceRequest.objects.filter(status__in=[Status.COMPLETED, Status.CLOSED], completed_at__isnull=False).order_by("-completed_at")
        return Response({"count": queryset.count(), "results": [{"id": item.pk, "reference": str(item.reference), "status": item.status, "completed_at": item.completed_at} for item in queryset]})


class WorkloadReportView(AdminReportView):
    def get(self, request):
        rows = Assignment.objects.filter(ended_at__isnull=True).values("technician_id", "technician__username").annotate(total=Count("id")).order_by("-total", "technician__username")
        return Response({"results": list(rows)})


class TurnaroundReportView(AdminReportView):
    def get(self, request):
        queryset = ServiceRequest.objects.filter(status__in=[Status.COMPLETED, Status.CLOSED], completed_at__isnull=False).annotate(duration=ExpressionWrapper(F("completed_at") - F("submitted_at"), output_field=DurationField()))
        average = queryset.aggregate(value=Avg("duration"))["value"]
        return Response({"count": queryset.count(), "average_seconds": average.total_seconds() if average else None})


class AuditReportView(AdminReportView):
    def get(self, request):
        events = AuditEvent.objects.select_related("actor", "request").order_by("-created_at", "-pk")[:100]
        return Response({"count": events.count(), "results": [{"id": event.pk, "action": event.action, "actor": event.actor.username, "request": str(event.request.reference) if event.request else None, "created_at": event.created_at} for event in events]})
