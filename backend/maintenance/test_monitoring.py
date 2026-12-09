from datetime import UTC, datetime, timedelta

from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils.html import escape
from rest_framework.test import APIClient

from accounts.models import Role, User
from accounts.tokens import create_mobile_session
from facilities.models import Building, Category, Room

from .models import Assignment, AuditEvent, ServiceRequest, Status


@override_settings(REPORT_TIME_ZONE="Asia/Manila")
class MonitoringApiTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin = User.objects.create_superuser("monitor-admin")
        cls.requester = User.objects.create_user("monitor-requester")
        cls.tech = User.objects.create_user("monitor-tech", role=Role.TECHNICIAN)
        building = Building.objects.create(code="MR", name="Monitor")
        room = Room.objects.create(building=building, code="1", name="Room")
        category = Category.objects.create(code="MR-G", name="General")
        cls.request = ServiceRequest.objects.create(requester=cls.requester, room=room, category=category, description="Monitor issue")
        AuditEvent.objects.create(request=cls.request, actor=cls.admin, action="test.event", target_type="request", target_id=str(cls.request.pk))

    def api(self, user):
        client = APIClient()
        client.credentials(HTTP_AUTHORIZATION=f"Bearer {create_mobile_session(user)['access']}")
        return client

    def test_admin_reports_return_live_data(self):
        admin = self.api(self.admin)
        self.assertEqual(admin.get(reverse("report-pending")).data["count"], 1)
        self.assertEqual(admin.get(reverse("report-completed")).data["count"], 0)
        self.assertIsNone(admin.get(reverse("report-turnaround")).data["average_seconds"])
        self.assertEqual(admin.get(reverse("audit-report")).data["count"], 1)

    def test_non_admin_is_denied(self):
        self.assertEqual(self.api(self.requester).get(reverse("report-pending")).status_code, 403)
        self.client.force_login(self.requester)
        self.assertEqual(self.client.get(reverse("operations-reports")).status_code, 403)

    def make_request(self, submitted_at, status, *, completed_at=None, **fields):
        request = ServiceRequest.objects.create(
            **({"requester": self.requester, "room": self.request.room, "category": self.request.category,
                "description": "Filtered report request"} | fields)
        )
        ServiceRequest.objects.filter(pk=request.pk).update(
            submitted_at=submitted_at, completed_at=completed_at, status=status,
        )
        return request

    def test_web_and_api_share_date_dimensions_workload_and_turnaround(self):
        midnight = datetime(2026, 1, 4, 16, tzinfo=UTC)
        day_end = midnight + timedelta(days=1)
        hour = timedelta(hours=1)
        other_building = Building.objects.create(code="OUT", name="Outside building")
        other_room = Room.objects.create(building=other_building, code="1", name="Outside room")
        other_category = Category.objects.create(code="OUT", name="Outside category")
        other_tech = User.objects.create_user("monitor-second-tech", role=Role.TECHNICIAN)
        inactive = User.objects.create_user("monitor-inactive-tech", role=Role.TECHNICIAN, is_active=False)
        at_open = self.make_request(midnight, Status.SUBMITTED)
        assigned = self.make_request(midnight + hour, Status.ASSIGNED)
        in_progress = self.make_request(midnight + 2 * hour, Status.IN_PROGRESS)
        ended = self.make_request(midnight + 3 * hour, Status.ASSIGNED)
        inactive_request = self.make_request(midnight + 3 * hour, Status.ASSIGNED)
        completed = self.make_request(midnight - 2 * hour, Status.COMPLETED, completed_at=midnight)
        closed = self.make_request(midnight + 2 * hour, Status.CLOSED, completed_at=midnight + 6 * hour)
        self.make_request(midnight + hour, Status.ASSIGNED, room=other_room)
        self.make_request(midnight + hour, Status.IN_PROGRESS, category=other_category)
        self.make_request(day_end, Status.SUBMITTED)
        self.make_request(midnight, Status.COMPLETED, completed_at=day_end)
        self.make_request(midnight, Status.COMPLETED)
        for request, technician in (
            (assigned, self.tech), (in_progress, other_tech), (ended, self.tech),
            (inactive_request, inactive), (completed, self.tech), (closed, self.tech),
        ):
            assignment = Assignment.objects.create(request=request, technician=technician, assigned_by=self.admin)
            if request == ended:
                assignment.ended_at = assignment.assigned_at + hour
                assignment.save(update_fields=["ended_at"])

        filters = {"date_from": "2026-01-05", "date_to": "2026-01-05", "building": "MR", "category": "MR-G"}
        self.client.force_login(self.admin)
        web = self.client.get(reverse("operations-reports"), filters)
        self.assertContains(web, "Asia/Manila")
        self.assertEqual(web.context["pending"], 5)
        self.assertEqual(web.context["completed"], 2)
        self.assertEqual(web.context["average_turnaround"], 3 * hour)
        workload = {row["technician_id"]: row["total"] for row in web.context["workload"]}
        self.assertEqual(workload, {self.tech.pk: 1, other_tech.pk: 1})

        selection = filters | {"technician": self.tech.pk}
        drill_down = self.client.get(reverse("operations-reports"), selection)
        self.assertContains(drill_down, f"Active work for {self.tech.username}")
        self.assertEqual([entry.request_id for entry in drill_down.context["workload_page"]], [assigned.pk])
        self.assertTrue(closed.assignments.filter(ended_at__isnull=True).exists())

        api = self.api(self.admin)
        pending = api.get(reverse("report-pending"), filters).data
        self.assertEqual(pending["count"], web.context["pending"])
        self.assertEqual({row["id"] for row in pending["results"]}, {
            at_open.pk, assigned.pk, in_progress.pk, ended.pk, inactive_request.pk,
        })
        done = api.get(reverse("report-completed"), filters).data
        self.assertEqual(done["count"], web.context["completed"])
        self.assertEqual([row["id"] for row in done["results"]], [closed.pk, completed.pk])
        self.assertEqual(api.get(reverse("report-turnaround"), filters).data, {"count": 2, "average_seconds": 10800.0})
        self.assertEqual(api.get(reverse("report-workload"), filters).data["results"], list(web.context["workload"]))
        self.assertEqual(api.get(reverse("report-workload"), selection).data["results"], [
            {"technician_id": self.tech.pk, "technician__username": self.tech.username, "total": 1},
        ])
        self.assertEqual(
            api.get(reverse("report-workload"), filters | {"technician": inactive.pk}).data["results"], [],
        )

    def test_audit_pages_break_timestamp_ties_and_maintain_filters(self):
        midnight = datetime(2026, 1, 4, 16, tzinfo=UTC)
        events = AuditEvent.objects.bulk_create([
            AuditEvent(request=self.request, actor=self.admin, action="fixture.event", target_type="request", target_id="1")
            for _ in range(103)
        ])
        ordered_ids = [event.pk for event in reversed(events)]
        AuditEvent.objects.filter(pk__in=ordered_ids).update(created_at=midnight)
        unlinked = AuditEvent.objects.create(actor=self.admin, action="fixture.unlinked", target_type="user", target_id="2")
        AuditEvent.objects.filter(pk=unlinked.pk).update(created_at=midnight)
        boundary = AuditEvent.objects.create(request=self.request, actor=self.admin, action="fixture.next-day", target_type="request", target_id="1")
        AuditEvent.objects.filter(pk=boundary.pk).update(created_at=midnight + timedelta(days=1))
        filters = {"date_from": "2026-01-05", "date_to": "2026-01-05", "building": "MR"}

        self.client.force_login(self.admin)
        report = reverse("operations-reports")
        first = self.client.get(report, filters)
        self.assertContains(first, "Showing 1–25 of 103 events")
        self.assertContains(first, "2026-01-05 00:00")
        query = reverse("operations-reports", query=filters | {"page": 2}).split("?", 1)[1]
        self.assertContains(first, escape(query) + "#audit-heading")
        second = self.client.get(report, filters | {"page": 2})
        self.assertEqual([event.pk for event in first.context["audit_page"]], ordered_ids[:25])
        self.assertEqual([event.pk for event in second.context["audit_page"]], ordered_ids[25:50])

        api = self.api(self.admin)
        response = api.get(reverse("audit-report"), filters).data
        self.assertEqual(response["count"], 103)
        self.assertIsNone(response["previous"])
        self.assertEqual([row["id"] for row in response["results"]], ordered_ids[:100])
        self.assertEqual(response["results"][0]["actor"], self.admin.username)
        self.assertEqual(response["results"][0]["created_at"], midnight)
        self.assertEqual(response["results"][0]["request"], str(self.request.reference))
        next_page = api.get(response["next"]).data
        self.assertEqual([row["id"] for row in next_page["results"]], ordered_ids[100:])
        self.assertIsNotNone(next_page["previous"])
        self.assertIsNone(next_page["next"])
        date_only = {name: value for name, value in filters.items() if name.startswith("date_")}
        self.assertEqual(api.get(reverse("audit-report"), date_only).data["count"], 104)

    def test_invalid_period_and_zero_duration_have_distinct_results(self):
        self.client.force_login(self.admin)
        api = self.api(self.admin)
        parameters = {"date_from": "2026-01-06", "date_to": "2026-01-05"}
        web = self.client.get(reverse("operations-reports"), parameters)
        self.assertContains(web, "Enter a through date on or after the from date.", status_code=400)
        self.assertNotContains(web, "Pending requests</dt>", status_code=400)
        validation = api.get(reverse("report-turnaround"), parameters)
        self.assertEqual(validation.status_code, 400)
        self.assertIn("date_to", validation.data)
        point = datetime(2026, 1, 5, tzinfo=UTC)
        self.make_request(point, Status.COMPLETED, completed_at=point)
        self.assertEqual(api.get(reverse("report-turnaround")).data, {"count": 1, "average_seconds": 0.0})
