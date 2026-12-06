from django.test import TestCase
from django.urls import reverse

from accounts.models import Role, User
from facilities.models import Building, Category, Room

from .models import ServiceRequest, Status


class OperationsWebTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin = User.objects.create_superuser("web-admin")
        cls.requester = User.objects.create_user("web-requester")
        building = Building.objects.create(code="WEB", name="Web Building")
        room = Room.objects.create(building=building, code="1", name="Room 1")
        category = Category.objects.create(code="WEB-GEN", name="General")
        cls.request = ServiceRequest.objects.create(requester=cls.requester, room=room, category=category, description="Broken desk")

    def test_dashboard_requires_administrator_and_shows_database_counts(self):
        url = reverse("operations-dashboard")
        self.assertEqual(self.client.get(url).status_code, 302)
        self.client.force_login(self.requester)
        self.assertEqual(self.client.get(url).status_code, 403)
        self.client.force_login(self.admin)
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, str(self.request.reference))
        self.assertContains(response, "Submitted")

    def test_detail_can_review_and_filter(self):
        self.client.force_login(self.admin)
        detail = reverse("operations-request-detail", args=[self.request.pk])
        self.assertEqual(self.client.get(detail).status_code, 200)
        response = self.client.post(detail, {"action": "review"})
        self.assertEqual(response.status_code, 302)
        self.request.refresh_from_db()
        self.assertEqual(self.request.status, Status.UNDER_REVIEW)
        filtered = self.client.get(reverse("operations-dashboard"), {"status": Status.SUBMITTED})
        self.assertNotContains(filtered, str(self.request.reference))

    def test_reports_render_zero_safe_metrics(self):
        self.client.force_login(self.admin)
        response = self.client.get(reverse("operations-reports"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Pending requests")
        self.assertContains(response, "Unavailable")
