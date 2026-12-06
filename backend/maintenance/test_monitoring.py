from django.test import TestCase
from django.urls import reverse
from rest_framework.test import APIClient

from accounts.models import Role, User
from accounts.tokens import create_mobile_session
from facilities.models import Building, Category, Room

from .models import AuditEvent, ServiceRequest, Status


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
