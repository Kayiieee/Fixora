from datetime import timedelta

from django.core.cache import cache
from django.test import Client, TestCase
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APIClient

from .models import MobileSession, Role, User
from .tokens import digest_token


class AuthenticationTests(TestCase):
    password = "synthetic-fixture-password"

    @classmethod
    def setUpTestData(cls):
        cls.requester = User.objects.create_user("requester", password=cls.password)
        cls.admin = User.objects.create_user("dispatcher", password=cls.password, role=Role.ADMINISTRATOR)
        cls.technician = User.objects.create_user("technician", password=cls.password, role=Role.TECHNICIAN)

    def setUp(self):
        cache.clear()
        self.api = APIClient()

    def token_login(self, user):
        response = self.api.post(
            reverse("mobile_login"), {"username": user.username, "password": self.password},
            format="json",
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Cache-Control"], "no-store")
        return response.json()

    def use_access(self, access):
        self.api.credentials(HTTP_AUTHORIZATION=f"Bearer {access}")

    def test_all_roles_can_sign_in_on_mobile(self):
        for user in (self.requester, self.admin, self.technician):
            with self.subTest(role=user.role):
                tokens = self.token_login(user)
                self.assertEqual(tokens["profile"]["role"], user.role)
                self.use_access(tokens["access"])
                self.assertEqual(self.api.get(reverse("mobile_profile")).json()["id"], user.pk)

    def test_bad_credentials_return_401(self):
        response = self.api.post(
            reverse("mobile_login"), {"username": self.requester.username, "password": "wrong"},
            format="json",
        )
        self.assertEqual(response.status_code, 401)
        self.assertEqual(response["WWW-Authenticate"], "Bearer")

    def test_public_registration_creates_only_a_requester_and_can_sign_in(self):
        response = self.api.post(
            reverse("mobile_register"),
            {
                "username": "campus.visitor",
                "display_name": "Campus Visitor",
                "password": self.password,
                "role": Role.ADMINISTRATOR,
                "is_staff": True,
                "is_superuser": True,
            },
            format="json",
        )
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response["Cache-Control"], "no-store")
        user = User.objects.get(username="campus.visitor")
        self.assertEqual(user.display_name, "Campus Visitor")
        self.assertEqual(user.role, Role.REQUESTER)
        self.assertFalse(user.is_staff)
        self.assertFalse(user.is_superuser)
        self.assertTrue(user.check_password(self.password))
        self.assertEqual(set(response.json()), {"id", "username", "display_name", "role"})
        self.assertEqual(self.token_login(user)["profile"]["role"], Role.REQUESTER)

    def test_registration_validates_credentials_and_is_throttled(self):
        path = reverse("mobile_register")
        payload = {"display_name": "Visitor", "password": self.password}
        duplicate = self.api.post(path, {**payload, "username": self.admin.username}, format="json")
        self.assertEqual(duplicate.status_code, 400)
        self.assertIn("username", duplicate.json())
        weak = self.api.post(path, {**payload, "username": "guest-user", "password": "123"}, format="json")
        self.assertEqual(weak.status_code, 400)
        self.assertIn("password", weak.json())
        for _ in range(3):
            self.assertEqual(self.api.post(path, {}, format="json").status_code, 400)
        self.assertEqual(self.api.post(path, {}, format="json").status_code, 429)
        self.assertFalse(User.objects.filter(username="guest-user").exists())

    def test_profile_ignores_protected_fields_and_requires_authentication(self):
        path = reverse("mobile_profile")
        self.assertEqual(self.api.get(path).status_code, 401)
        self.use_access(self.token_login(self.requester)["access"])
        response = self.api.patch(
            path, {"id": self.admin.pk, "role": Role.ADMINISTRATOR, "is_staff": True,
                   "username": "changed", "display_name": "Student"},
            format="json",
        )
        self.assertEqual(response.status_code, 200)
        self.requester.refresh_from_db()
        self.assertEqual(self.requester.display_name, "Student")
        self.assertEqual(self.requester.username, "requester")
        self.assertEqual(self.requester.role, Role.REQUESTER)
        self.assertFalse(self.requester.is_staff)
        self.assertEqual(response.json()["id"], self.requester.pk)

    def test_rotation_rejects_old_tokens_and_logout_revokes_new_tokens(self):
        first = self.token_login(self.requester)
        other = self.token_login(self.requester)
        session = MobileSession.objects.get(access_digest=digest_token(first["access"]))
        self.assertEqual(session.refresh_digest, digest_token(first["refresh"]))
        self.assertNotEqual(session.access_digest, first["access"])
        refresh = reverse("mobile_refresh")
        logout = reverse("mobile_logout")
        profile = reverse("mobile_profile")
        self.use_access(first["refresh"])
        self.assertEqual(self.api.get(profile).status_code, 401)
        rotated = self.api.post(refresh, {"refresh": first["refresh"]}, format="json")
        self.assertEqual(rotated.status_code, 200)
        self.assertEqual(rotated.json()["refresh_expires_at"], first["refresh_expires_at"])
        self.assertEqual(self.api.post(refresh, {"refresh": first["refresh"]}, format="json").status_code, 401)
        self.use_access(first["access"])
        self.assertEqual(self.api.get(profile).status_code, 401)
        current = rotated.json()
        self.use_access(current["access"])
        self.assertEqual(self.api.get(profile).status_code, 200)
        for _ in range(2):
            self.assertEqual(self.api.post(logout, {"refresh": current["refresh"]}, format="json").status_code, 204)
        self.assertEqual(self.api.get(profile).status_code, 401)
        self.assertEqual(self.api.post(refresh, {"refresh": current["refresh"]}, format="json").status_code, 401)
        self.use_access(other["access"])
        self.assertEqual(self.api.get(profile).status_code, 200)

    def test_access_expiry_allows_refresh_until_absolute_expiry(self):
        tokens = self.token_login(self.requester)
        self.use_access(tokens["access"])
        sessions = MobileSession.objects.filter(user=self.requester)
        past = timezone.now() - timedelta(seconds=1)
        sessions.update(access_expires_at=past)
        self.assertEqual(self.api.get(reverse("mobile_profile")).status_code, 401)
        response = self.api.post(reverse("mobile_refresh"), {"refresh": tokens["refresh"]}, format="json")
        self.assertEqual(response.status_code, 200)
        sessions.update(access_expires_at=past, expires_at=past)
        self.assertEqual(
            self.api.post(reverse("mobile_refresh"), {"refresh": response.json()["refresh"]}, format="json").status_code,
            401,
        )

    def test_password_change_and_deactivation_disable_access_and_refresh(self):
        for user, changes in ((self.requester, {"password": "changed"}), (self.technician, {"is_active": False})):
            with self.subTest(user=user.username):
                tokens = self.token_login(user)
                User.objects.filter(pk=user.pk).update(**changes)
                self.use_access(tokens["access"])
                self.assertEqual(self.api.get(reverse("mobile_profile")).status_code, 401)
                response = self.api.post(reverse("mobile_refresh"), {"refresh": tokens["refresh"]}, format="json")
                self.assertEqual(response.status_code, 401)

    def test_login_throttle(self):
        path = reverse("mobile_login")
        credentials = {"username": self.requester.username, "password": "wrong"}
        for _ in range(10):
            self.assertEqual(self.api.post(path, credentials, format="json").status_code, 401)
        self.assertEqual(self.api.post(path, credentials, format="json").status_code, 429)

    def test_web_login_role_gate_profile_and_post_logout(self):
        login = reverse("administrator_login")
        logout = reverse("administrator_logout")
        profile = reverse("administrator_profile")
        self.assertRedirects(self.client.get(profile), f"{login}?next={profile}", fetch_redirect_response=False)
        denied = self.client.post(login, {"username": self.requester.username, "password": self.password})
        self.assertEqual(denied.status_code, 200)
        self.assertNotIn("_auth_user_id", self.client.session)
        allowed = self.client.post(login, {"username": self.admin.username, "password": self.password})
        self.assertRedirects(allowed, reverse("operations-dashboard"))
        response = self.client.post(profile, {"display_name": "Dispatcher", "role": Role.REQUESTER})
        self.assertRedirects(response, profile)
        self.admin.refresh_from_db()
        self.assertEqual(self.admin.display_name, "Dispatcher")
        self.assertEqual(self.admin.role, Role.ADMINISTRATOR)
        self.assertEqual(self.client.get(logout).status_code, 405)
        self.assertRedirects(self.client.post(logout), login)
        self.assertEqual(self.client.get(profile).status_code, 302)

    def test_web_profile_rejects_role_change_and_expired_session(self):
        profile = reverse("administrator_profile")
        self.client.force_login(self.admin)
        User.objects.filter(pk=self.admin.pk).update(role=Role.REQUESTER)
        self.assertEqual(self.client.get(profile).status_code, 403)
        session = self.client.session
        session.set_expiry(-1)
        session.save()
        self.assertEqual(self.client.get(profile).status_code, 302)

    def test_web_mutations_require_csrf(self):
        client = Client(enforce_csrf_checks=True)
        self.assertEqual(client.post(reverse("administrator_login"), {}).status_code, 403)
        client.force_login(self.admin)
        self.assertEqual(client.post(reverse("administrator_profile"), {"display_name": "No"}).status_code, 403)
        self.assertEqual(client.post(reverse("administrator_logout")).status_code, 403)
