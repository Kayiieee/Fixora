from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.models import Role
from accounts.permissions import has_role
from config.api import ReferencePagination

from .forms import ReportFiltersForm


class AuditPagination(ReferencePagination):
    page_size = 100


class AdminReportView(APIView):
    permission_classes = (IsAuthenticated,)

    def initial(self, request, *args, **kwargs):
        super().initial(request, *args, **kwargs)
        if not has_role(request.user, Role.ADMINISTRATOR):
            raise PermissionDenied("Administrator access required.")
        self.report_filters = ReportFiltersForm(request.query_params)
        if not self.report_filters.is_valid():
            raise ValidationError(self.report_filters.errors)
        self.scope = self.report_filters.report_scope()


class PendingReportView(AdminReportView):
    def get(self, request):
        rows = self.scope.pending_requests().order_by("submitted_at", "pk")
        results = [
            {"id": item.pk, "reference": str(item.reference), "status": item.status,
             "priority": item.priority, "submitted_at": item.submitted_at}
            for item in rows
        ]
        return Response({"count": len(results), "results": results})


class CompletedReportView(AdminReportView):
    def get(self, request):
        rows = self.scope.completed_requests().order_by("-completed_at", "-pk")
        results = [
            {"id": item.pk, "reference": str(item.reference), "status": item.status, "completed_at": item.completed_at}
            for item in rows
        ]
        return Response({"count": len(results), "results": results})


class WorkloadReportView(AdminReportView):
    def get(self, request):
        technician = self.report_filters.cleaned_data["technician"]
        return Response({"results": list(self.scope.workload(technician))})


class TurnaroundReportView(AdminReportView):
    def get(self, request):
        summary = self.scope.turnaround()
        average = summary["average"]
        return Response({
            "count": summary["count"],
            "average_seconds": average.total_seconds() if average is not None else None,
        })


class AuditReportView(AdminReportView):
    def get(self, request):
        paginator = AuditPagination()
        events = paginator.paginate_queryset(self.scope.audit_events(), request, view=self)
        results = [
            {"id": event.pk, "action": event.action, "actor": event.actor.username,
             "request": str(event.request.reference) if event.request_id else None, "created_at": event.created_at}
            for event in events
        ]
        return paginator.get_paginated_response(results)
