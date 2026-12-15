from django.test import TestCase
from django.urls import reverse
from rest_framework.test import APIClient

from accounts.models import User
from accounts.tokens import create_mobile_session
from facilities.models import Building, Category, Room
from maintenance.models import ServiceRequest

from .models import Notification, NotificationKind


class NotificationApiTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.owner = User.objects.create_user("notify-owner")
        cls.other = User.objects.create_user("notify-other")
        building = Building.objects.create(code="NT", name="Notify")
        room = Room.objects.create(building=building, code="1", name="Room")
        category = Category.objects.create(code="NT-G", name="General")
        cls.request = ServiceRequest.objects.create(requester=cls.owner, room=room, category=category, description="Issue")
        cls.notification = Notification.objects.create(
            recipient=cls.owner, request=cls.request, kind=NotificationKind.STATUS,
            event_key=f"status:{cls.request.pk}:under_review",
        )

    def api(self, user):
        client = APIClient()
        client.credentials(HTTP_AUTHORIZATION=f"Bearer {create_mobile_session(user)['access']}")
        return client

    def test_inbox_is_scoped_and_read_is_idempotent(self):
        client = self.api(self.owner)
        response = client.get(reverse("notification-list"), {"unread": "true"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["count"], 1)
        self.assertEqual(response.data["results"][0]["request_title"], "Issue")
        self.assertEqual(response.data["results"][0]["event_status"], "under_review")
        self.assertEqual(response.data["results"][0]["request_id"], self.request.pk)
        read = client.post(reverse("notification-read", args=[self.notification.pk]))
        self.assertEqual(read.status_code, 200)
        self.assertIsNotNone(Notification.objects.get(pk=self.notification.pk).read_at)
        self.assertEqual(client.post(reverse("notification-read", args=[self.notification.pk])).status_code, 200)
        self.assertEqual(self.api(self.other).get(reverse("notification-list")).data["count"], 0)
