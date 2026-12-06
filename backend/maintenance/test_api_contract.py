import json

from django.test import TestCase
from django.urls import reverse
from rest_framework.test import APIClient

from accounts.models import User
from accounts.tokens import create_mobile_session


class ApiContractTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user("contract-user")

    def test_schema_is_published_without_authentication(self):
        response = self.client.get(reverse("schema"), {"format": "json"})
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response["Content-Type"].startswith("application/vnd.oai.openapi"))
        self.assertIn("/api/v1/requests/", json.loads(response.content)["paths"])

    def test_docs_page_is_published(self):
        response = self.client.get(reverse("swagger-ui"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Fixora Maintenance API")

    def test_missing_credentials_return_401_on_api(self):
        response = APIClient().get(reverse("request-list"))
        self.assertEqual(response.status_code, 401)
