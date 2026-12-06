from django.test import TestCase
from django.urls import reverse

from .models import User


class AdministratorNavigationTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin = User.objects.create_superuser("navigation-admin", password="test-password")
        cls.requester = User.objects.create_user("navigation-requester")

    def test_root_sends_anonymous_user_to_login(self):
        response = self.client.get(reverse("application-home"))
        self.assertRedirects(response, reverse("administrator_login"))

    def test_root_and_login_send_administrator_to_operations(self):
        self.client.force_login(self.admin)
        self.assertRedirects(self.client.get(reverse("application-home")), reverse("operations-dashboard"))
        self.client.logout()
        response = self.client.post(reverse("administrator_login"), {"username": "navigation-admin", "password": "test-password"})
        self.assertRedirects(response, reverse("operations-dashboard"))

