from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory

from django.core.management import call_command
from django.test import TestCase, override_settings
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

    @override_settings(DEBUG=True, DEMO_ADMIN_PASSWORD="demo-password")
    def test_demo_credentials_sign_in_only_on_the_development_website(self):
        login_url = reverse("administrator_login")
        self.assertNotContains(self.client.get(login_url), "Use demo account")
        call_command("seed_demo_data", stdout=StringIO())
        credentials = {"username": "demo-administrator", "password": "demo-password"}
        self.assertContains(self.client.get(login_url), 'data-username="demo-administrator"')
        self.assertContains(self.client.get(login_url), 'data-password="demo-password"')
        self.assertEqual(self.client.post(reverse("mobile_login"), credentials).status_code, 401)
        self.assertRedirects(self.client.post(login_url, credentials), reverse("operations-dashboard"))
        self.assertFalse(User.objects.get(username="demo-administrator").has_usable_password())

        with self.settings(DEBUG=False):
            self.assertRedirects(self.client.get(reverse("application-home")), login_url)
            self.assertNotContains(self.client.post(login_url, credentials), "demo-password")

    @override_settings(DEBUG=False)
    def test_public_apk_download_uses_the_configured_file(self):
        url = reverse("android-apk-download")
        login_url = reverse("administrator_login")
        with TemporaryDirectory() as directory:
            apk = Path(directory) / "test.apk"
            with self.settings(ANDROID_APK_PATH=str(apk)):
                self.assertEqual(self.client.get(url).status_code, 404)
                self.assertNotContains(self.client.get(login_url), "Download APK")
                apk.write_bytes(b"test APK contents")
                self.assertContains(self.client.get(login_url), f'href="{url}"')
                response = self.client.get(url)
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response["Content-Type"], "application/vnd.android.package-archive")
                self.assertEqual(response["Content-Disposition"], 'attachment; filename="Fixora.apk"')
                self.assertEqual(b"".join(response.streaming_content), b"test APK contents")


    @override_settings(DEBUG=False, ANDROID_APK_PATH="", ANDROID_APK_URL="https://downloads.example.com/Fixora.apk")
    def test_public_apk_download_redirects_to_hosted_release(self):
        url = reverse("android-apk-download")
        login_url = reverse("administrator_login")
        self.assertContains(self.client.get(login_url), f'href="{url}"')
        self.assertRedirects(self.client.get(url), "https://downloads.example.com/Fixora.apk", fetch_redirect_response=False)

        with self.settings(ANDROID_APK_URL="http://downloads.example.com/Fixora.apk"):
            self.assertEqual(self.client.get(url).status_code, 404)
            self.assertNotContains(self.client.get(login_url), "Download APK")

    @override_settings(DEBUG=False, SHOW_REVIEWER_DEMO_ACCOUNTS=True, DEMO_ADMIN_PASSWORD="private-fixture")
    def test_reviewer_section_lists_roles_without_exposing_passwords(self):
        response = self.client.get(reverse("administrator_login"))
        for username in ("demo-administrator", "demo-requester", "demo-technician"):
            self.assertContains(response, username)
        self.assertContains(response, "Demo accounts for reviewers")
        self.assertNotContains(response, "private-fixture")
        self.assertNotContains(response, "data-password=")
