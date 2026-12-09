from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from django.conf import settings
from django.db.models import Avg, Count, F

from accounts.models import Role
from facilities.models import Building, Category

from .models import Assignment, AuditEvent, ServiceRequest, Status


ACTIVE_WORK_STATUSES = (Status.ASSIGNED, Status.IN_PROGRESS)
PENDING_STATUSES = (Status.SUBMITTED, Status.UNDER_REVIEW, *ACTIVE_WORK_STATUSES)


@dataclass(frozen=True)
class ReportScope:
    date_from: date | None
    date_to: date | None
    building: Building | None
    category: Category | None

    def _period(self, queryset, field):
        campus_zone = ZoneInfo(settings.REPORT_TIME_ZONE)
        if self.date_from:
            start = datetime.combine(self.date_from, time.min, tzinfo=campus_zone)
            queryset = queryset.filter(**{f"{field}__gte": start})
        if self.date_to and self.date_to < date.max:
            end = datetime.combine(self.date_to + timedelta(days=1), time.min, tzinfo=campus_zone)
            queryset = queryset.filter(**{f"{field}__lt": end})
        return queryset

    def _requests(self):
        requests = ServiceRequest.objects.all()
        if self.building:
            requests = requests.filter(room__building_id=self.building.pk)
        if self.category:
            requests = requests.filter(category_id=self.category.pk)
        return requests

    def pending_requests(self):
        return self._period(self._requests().filter(status__in=PENDING_STATUSES), "submitted_at")

    def completed_requests(self):
        completed = self._requests().filter(
            status__in=(Status.COMPLETED, Status.CLOSED), completed_at__isnull=False,
        )
        return self._period(completed, "completed_at")

    def turnaround(self):
        return self.completed_requests().aggregate(
            count=Count("pk"), average=Avg(F("completed_at") - F("submitted_at")),
        )

    def active_assignments(self):
        active_requests = self._requests().filter(status__in=ACTIVE_WORK_STATUSES)
        return Assignment.objects.filter(
            request__in=self._period(active_requests, "submitted_at"),
            ended_at__isnull=True, technician__role=Role.TECHNICIAN, technician__is_active=True,
        )

    def workload(self, technician=None):
        assignments = self.active_assignments()
        if technician:
            assignments = assignments.filter(technician=technician)
        return (
            assignments.values("technician_id", "technician__username").annotate(total=Count("pk"))
            .order_by("-total", "technician__username")
        )

    def audit_events(self):
        events = AuditEvent.objects.select_related("actor", "request").order_by("-created_at", "-pk")
        if self.building or self.category:
            events = events.filter(request__in=self._requests())
        return self._period(events, "created_at")
