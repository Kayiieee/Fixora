from django.test import TestCase
from django.urls import reverse
from rest_framework.test import APIClient

from accounts.models import Role, User
from accounts.tokens import create_mobile_session
from maintenance.models import Assignment, ServiceRequest

from .models import Building, Category, Room


class DirectoryAPITests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.administrator = User.objects.create_user("dispatcher", role=Role.ADMINISTRATOR)
        cls.requester = User.objects.create_user("requester", is_staff=True)
        cls.technician = User.objects.create_user("technician", role=Role.TECHNICIAN)
        cls.building = Building.objects.create(code="MAIN", name="Main Building")
        cls.room = Room.objects.create(building=cls.building, code="101", name="Lab")
        cls.category = Category.objects.create(code="IT", name="Information Technology")
        cls.request = ServiceRequest.objects.create(
            requester=cls.requester, room=cls.room, category=cls.category, description="Fixture"
        )
        Assignment.objects.create(
            request=cls.request, technician=cls.technician, assigned_by=cls.administrator
        )

    def authenticated_client(self, user):
        client = APIClient()
        tokens = create_mobile_session(user)
        client.credentials(HTTP_AUTHORIZATION=f"Bearer {tokens['access']}")
        return client

    def test_building_and_category_admin_crud(self):
        admin = self.authenticated_client(self.administrator)
        requester = self.authenticated_client(self.requester)
        for resource, model in (("building", Building), ("category", Category)):
            with self.subTest(resource=resource):
                collection = reverse(f"{resource}-list")
                self.assertEqual(APIClient().get(collection).status_code, 401)
                self.assertEqual(requester.post(collection, {"name": "Forbidden"}).status_code, 403)
                response = admin.post(collection, {"code": "Z", "name": "Example"}, format="json")
                self.assertEqual(response.status_code, 201, response.data)
                self.assertEqual(admin.post(collection, {"code": "Z", "name": "Duplicate"}).status_code, 400)
                detail = reverse(f"{resource}-detail", args=[response.data["id"]])
                self.assertEqual(requester.get(detail).status_code, 200)
                self.assertEqual(requester.patch(detail, {"name": "Forbidden"}).status_code, 403)
                self.assertEqual(requester.delete(detail).status_code, 403)
                self.assertEqual(admin.patch(detail, {"name": "Renamed"}).status_code, 200)
                self.assertEqual(admin.delete(detail).status_code, 204)
                self.assertEqual(requester.get(detail).status_code, 404)
                self.assertFalse(model.objects.get(pk=response.data["id"]).active)
                self.assertEqual(admin.patch(detail, {"active": True}, format="json").status_code, 200)
                self.assertEqual(requester.get(detail).status_code, 200)

    def test_rooms_use_path_building_and_reject_duplicates_and_moves(self):
        admin = self.authenticated_client(self.administrator)
        other = Building.objects.create(code="ANNEX", name="Annex")
        collection = reverse("building-room-list", args=[other.pk])
        payload = {"building": self.building.pk, "code": self.room.code, "name": "Annex lab"}
        response = admin.post(collection, payload, format="json")
        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(response.data["building"], other.pk)
        self.assertEqual(admin.post(collection, payload, format="json").status_code, 400)
        detail = reverse("room-detail", args=[response.data["id"]])
        response = admin.patch(detail, {"building": self.building.pk, "name": "New name"}, format="json")
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data["building"], other.pk)
        self.assertEqual(admin.get(collection).data["count"], 1)
        self.assertEqual(admin.get(reverse("building-room-list", args=[99999])).status_code, 404)

    def test_inactive_building_hides_rooms_and_deactivation_preserves_history(self):
        admin = self.authenticated_client(self.administrator)
        requester = self.authenticated_client(self.requester)
        room = reverse("room-detail", args=[self.room.pk])
        building = reverse("building-detail", args=[self.building.pk])
        collection = reverse("building-room-list", args=[self.building.pk])
        self.assertEqual(admin.delete(building).status_code, 204)
        self.assertEqual(requester.get(collection).status_code, 404)
        self.assertEqual(requester.get(room).status_code, 404)
        self.assertEqual(admin.get(collection).data["count"], 1)
        self.assertEqual(admin.delete(room).status_code, 204)
        self.assertEqual(admin.delete(reverse("category-detail", args=[self.category.pk])).status_code, 204)
        self.request.refresh_from_db()
        self.assertEqual(self.request.room_id, self.room.pk)
        self.assertEqual(self.request.category_id, self.category.pk)

    def test_django_admin_room_edit_preserves_building(self):
        self.client.force_login(User.objects.create_superuser("operator"))
        other = Building.objects.create(code="ANNEX", name="Annex")
        response = self.client.post(
            reverse("admin:facilities_room_change", args=[self.room.pk]),
            {"building": other.pk, "code": self.room.code, "name": "Updated lab", "active": "on"},
        )
        self.assertEqual(response.status_code, 302)
        self.room.refresh_from_db()
        self.assertEqual(self.room.name, "Updated lab")
        self.assertEqual(self.room.building_id, self.building.pk)
        Room.objects.create(building=self.building, code="102", name="Another lab")
        duplicate = self.client.post(
            reverse("admin:facilities_room_change", args=[self.room.pk]),
            {"code": "102", "name": "Updated lab", "active": "on"},
        )
        self.assertEqual(duplicate.status_code, 200)
        self.assertTrue(duplicate.context["adminform"].form.errors)

    def test_technicians_see_only_references_for_their_assignments(self):
        client = self.authenticated_client(self.technician)
        other = Building.objects.create(code="ANNEX", name="Annex")
        for resource, expected in (("building", self.building), ("category", self.category)):
            with self.subTest(resource=resource):
                results = client.get(reverse(f"{resource}-list")).data["results"]
                self.assertEqual([item["id"] for item in results], [expected.pk])
        self.assertEqual(client.get(reverse("building-room-list", args=[other.pk])).status_code, 404)
        self.assertEqual(client.get(reverse("room-detail", args=[self.room.pk])).status_code, 200)
        self.assertEqual(client.delete(reverse("room-detail", args=[self.room.pk])).status_code, 403)

    def test_search_filter_and_pagination_respect_record_visibility(self):
        client = self.authenticated_client(self.requester)
        Building.objects.create(code="B", name="Main Annex")
        Building.objects.create(code="C", name="Main Closed", active=False)
        collection = reverse("building-list")
        page = client.get(collection, {"search": "Main", "active": "true", "page_size": 1})
        self.assertEqual(page.status_code, 200, page.data)
        self.assertEqual(page.data["count"], 2)
        self.assertEqual(len(page.data["results"]), 1)
        self.assertIsNotNone(page.data["next"])
        self.assertEqual(client.get(collection, {"active": "false"}).data["count"], 0)
        self.assertEqual(client.get(collection, {"active": "banana"}).status_code, 400)

    def test_technician_management_validates_password_and_blocks_privilege_changes(self):
        admin = self.authenticated_client(self.administrator)
        technician_client = self.authenticated_client(self.technician)
        collection = reverse("technician-list")
        self.assertEqual(technician_client.get(collection).status_code, 403)
        payload = {"username": "new-tech", "role": Role.ADMINISTRATOR, "is_staff": True}
        self.assertEqual(admin.post(collection, {**payload, "password": "short"}).status_code, 400)
        password = "synthetic-strong-password"
        response = admin.post(collection, {**payload, "password": password}, format="json")
        self.assertEqual(response.status_code, 201, response.data)
        self.assertNotIn("password", response.data)
        new_user = User.objects.get(pk=response.data["id"])
        self.assertTrue(new_user.check_password(password))
        self.assertFalse(new_user.is_staff)
        self.assertEqual(new_user.role, Role.TECHNICIAN)
        detail = reverse("technician-detail", args=[new_user.pk])
        self.assertEqual(admin.patch(detail, {"username": "other-user"}).status_code, 400)
        self.assertEqual(admin.patch(detail, {"email": "invalid"}).status_code, 400)
        self.assertEqual(admin.patch(detail, {"display_name": "Updated"}).status_code, 200)
        self.assertEqual(admin.get(collection, {"search": "Updated", "page_size": 1}).data["count"], 1)
        self.assertEqual(admin.get(reverse("technician-detail", args=[self.requester.pk])).status_code, 404)
        operator = User.objects.create_user("tech-operator", role=Role.TECHNICIAN, is_staff=True)
        self.assertEqual(admin.delete(reverse("technician-detail", args=[operator.pk])).status_code, 404)

    def test_deactivation_and_reactivation_revoke_sessions_and_preserve_assignment(self):
        admin = self.authenticated_client(self.administrator)
        client = self.authenticated_client(self.technician)
        detail = reverse("technician-detail", args=[self.technician.pk])
        profile = reverse("mobile_profile")
        self.assertEqual(client.get(profile).status_code, 200)
        self.assertEqual(admin.delete(detail).status_code, 204)
        self.assertEqual(admin.get(reverse("technician-list"), {"active": "false"}).data["count"], 1)
        self.assertEqual(client.get(profile).status_code, 401)
        self.assertEqual(admin.patch(detail, {"is_active": True}, format="json").status_code, 200)
        self.assertEqual(client.get(profile).status_code, 401)
        self.assertEqual(self.request.assignments.get().technician_id, self.technician.pk)
