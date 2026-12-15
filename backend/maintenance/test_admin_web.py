from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory

from django.contrib.auth.models import Permission
from django.core.files.base import ContentFile
from django.test import Client, TestCase
from django.urls import reverse
from django.utils import timezone
from django.utils.html import escape
from PIL import Image
from rest_framework.test import APIClient

from accounts.models import Role, User
from accounts.tokens import create_mobile_session
from facilities.models import Building, Category, Room

from .models import Assignment, Priority, ServiceRequest, Status
from .workflow import acknowledge_request, add_update, complete_request, start_request


class OperationsWebTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin = User.objects.create_user("web-admin", role=Role.ADMINISTRATOR)
        cls.requester = User.objects.create_user("web-requester")
        cls.technician = User.objects.create_user("web-technician", role=Role.TECHNICIAN)
        cls.other_technician = User.objects.create_user("web-other-tech", role=Role.TECHNICIAN)
        cls.inactive_technician = User.objects.create_user("web-inactive-tech", role=Role.TECHNICIAN, is_active=False)
        building = Building.objects.create(code="WEB", name="Web Building")
        room = Room.objects.create(building=building, code="1", name="Room 1")
        category = Category.objects.create(code="WEB-GEN", name="General")
        cls.request = ServiceRequest.objects.create(requester=cls.requester, room=room, category=category, description="Broken desk")

    def setUp(self):
        self.detail = reverse("operations-request-detail", args=[self.request.pk])

    def dispatch(self, action, *, follow=False, **fields):
        self.request.refresh_from_db()
        return self.client.post(
            self.detail, {"action": action, "revision": self.request.updated_at.isoformat(), **fields}, follow=follow,
        )

    def test_dashboard_requires_administrator_and_shows_database_counts(self):
        url = reverse("operations-dashboard")
        self.assertEqual(self.client.get(url).status_code, 302)
        self.client.force_login(self.requester)
        self.assertEqual(self.client.get(url).status_code, 403)
        self.client.force_login(self.admin)
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, self.request.title)
        self.assertNotContains(response, str(self.request.reference))
        self.assertContains(response, "Submitted")

    def test_detail_can_review_and_filter(self):
        self.client.force_login(self.admin)
        response = self.client.get(self.detail)
        self.assertContains(response, "Move to review")
        self.assertContains(response, self.request.title)
        self.assertContains(response, str(self.request.reference))
        self.assertNotContains(response, 'value="assign"')
        self.assertRedirects(self.dispatch("review"), self.detail)
        self.request.refresh_from_db()
        self.assertEqual(self.request.status, Status.UNDER_REVIEW)
        filtered = self.client.get(reverse("operations-dashboard"), {"status": Status.SUBMITTED})
        self.assertNotContains(filtered, self.request.title)

    def test_queue_paginates_stably_and_finds_older_references(self):
        self.client.force_login(self.admin)
        queue = reverse("operations-dashboard")
        additional = ServiceRequest.objects.bulk_create([
            ServiceRequest(
                requester=self.requester, room=self.request.room, category=self.request.category,
                description=f"Another request mentioning {self.request.reference}",
            )
            for _ in range(125)
        ])
        ServiceRequest.objects.update(submitted_at=self.request.submitted_at)
        with self.assertNumQueries(6):
            first = self.client.get(queue)
        self.assertEqual(list(first.context["page"]), list(reversed(additional[-25:])))
        self.assertContains(first, "Showing 1–25 of 126 requests")
        self.assertLessEqual(len(first.content), 35 * 1024)
        last = self.client.get(queue, {"page": 6})
        self.assertEqual(list(last.context["page"]), [self.request])
        exact = self.client.get(queue, {"q": str(self.request.reference).upper()})
        self.assertEqual(list(exact.context["page"]), [self.request])
        partial = self.client.get(queue, {"q": str(self.request.reference)[:8]})
        self.assertContains(partial, "Showing 1–25 of 126 requests")

    def test_queue_filters_and_page_survive_opening_and_updating_a_request(self):
        self.client.force_login(self.admin)
        other_building = Building.objects.create(code="OTHER", name="Other Building")
        other_room = Room.objects.create(building=other_building, code="1", name="Room 1")
        fields = {
            "requester": self.requester, "room": self.request.room, "category": self.request.category,
            "status": Status.UNDER_REVIEW, "priority": Priority.HIGH, "description": "Broken & loose fixtures",
        }
        matching = ServiceRequest.objects.bulk_create([ServiceRequest(**fields) for _ in range(26)])
        ServiceRequest.objects.bulk_create([
            ServiceRequest(**(fields | mismatch)) for mismatch in (
                {"room": other_room}, {"priority": Priority.NORMAL},
                {"status": Status.SUBMITTED}, {"description": "Different issue"},
            )
        ])
        filters = {"q": "Broken & loose", "status": Status.UNDER_REVIEW, "priority": Priority.HIGH, "building": "WEB"}
        first = self.client.get(reverse("operations-dashboard", query=filters))
        second_params = filters | {"page": 2}
        second_url = reverse("operations-dashboard", query=second_params)
        self.assertContains(first, escape(second_url.split("?", 1)[1]))
        self.assertEqual(first.context["counts"], {Status.SUBMITTED: 2, Status.UNDER_REVIEW: 29})
        second = self.client.get(second_url)
        self.assertEqual(list(second.context["page"]), matching[:1])
        self.assertContains(second, "Showing 26–26 of 26 requests")

        detail = reverse("operations-request-detail", args=[matching[0].pk], query=second_params)
        self.assertContains(second, f'href="{escape(detail)}"')
        response = self.client.get(detail)
        self.assertContains(response, f'href="{escape(second_url)}"')
        response = self.client.post(
            detail, {"action": "priority", "priority": Priority.HIGH, "revision": response.context["dispatch_revision"]},
            follow=True,
        )
        self.assertContains(response, "Priority saved.")
        self.assertContains(response, f'href="{escape(second_url)}"')

    def test_queue_shows_current_assignee_and_can_filter_closed_work(self):
        self.client.force_login(self.admin)
        self.request.status = Status.CLOSED
        self.request.save(update_fields=["status"])
        Assignment.objects.create(
            request=self.request, assigned_by=self.admin, technician=self.other_technician,
        )
        self.request.assignments.update(ended_at=timezone.now())
        Assignment.objects.create(
            request=self.request, assigned_by=self.admin, technician=self.technician,
        )
        response = self.client.get(reverse("operations-dashboard"), {"status": Status.CLOSED})
        self.assertContains(response, self.technician.username)
        self.assertNotContains(response, self.other_technician.username)
        self.assertEqual(list(response.context["page"]), [self.request])

    def test_invalid_dispatch_forms_leave_the_request_unchanged(self):
        self.client.force_login(self.admin)
        self.assertRedirects(self.dispatch("review"), self.detail)
        cases = (
            ("delete", {}, "Select a valid request action."),
            ("priority", {}, "Select a priority."),
            ("priority", {"priority": "invalid"}, "Select a valid priority."),
            ("priority", {"priority": Priority.HIGH, "revision": ""}, "Reload the request"),
            ("assign", {}, "Select an active technician."),
            ("assign", {"technician": "invalid"}, "Select an active technician."),
            ("assign", {"technician": self.requester.pk}, "Select an active technician."),
            ("assign", {"technician": self.inactive_technician.pk}, "Select an active technician."),
        )
        for action, fields, message in cases:
            with self.subTest(action=action, fields=fields):
                self.assertContains(self.dispatch(action, **fields), message, status_code=400)
        self.request.refresh_from_db()
        self.assertEqual(self.request.status, Status.UNDER_REVIEW)
        self.assertEqual(self.request.priority, Priority.NORMAL)
        self.assertFalse(self.request.assignments.exists())
        self.assertEqual(list(self.request.audit_events.values_list("action", flat=True)), ["request.reviewed"])

    def test_second_admin_cannot_overwrite_a_reassignment_from_a_stale_page(self):
        self.client.force_login(self.admin)
        other_admin = User.objects.create_user("web-second-admin", role=Role.ADMINISTRATOR)
        second_browser = Client()
        second_browser.force_login(other_admin)
        self.assertRedirects(self.dispatch("review"), self.detail)
        self.assertRedirects(self.dispatch("assign", technician=self.technician.pk), self.detail)
        revision = second_browser.get(self.detail).context["dispatch_revision"]
        self.assertRedirects(self.dispatch("assign", technician=self.other_technician.pk), self.detail)

        response = second_browser.post(
            self.detail, {"action": "assign", "technician": self.technician.pk, "revision": revision}, follow=True,
        )
        self.assertContains(response, "This request changed since you opened it.")
        self.assertContains(response, "Reassign technician")
        self.assertEqual(self.request.assignments.get(ended_at__isnull=True).technician, self.other_technician)
        self.assertEqual(self.request.audit_events.filter(action="request.assigned").count(), 2)

    def test_dispatch_through_closure_shows_work_notes_and_protected_evidence(self):
        self.client.force_login(self.admin)
        self.assertRedirects(self.dispatch("review"), self.detail)
        self.assertRedirects(self.dispatch("priority", priority=Priority.HIGH), self.detail)
        self.assertRedirects(self.dispatch("assign", technician=self.technician.pk), self.detail)
        start_request(request_id=self.request.pk, actor=self.technician)
        add_update(request_id=self.request.pk, actor=self.technician, note="Inspected the desk.")
        with TemporaryDirectory() as directory, self.settings(PRIVATE_MEDIA_ROOT=Path(directory)):
            image = BytesIO()
            Image.new("RGB", (12, 12), "orange").save(image, format="JPEG")
            complete_request(
                request_id=self.request.pk, actor=self.technician, note="Repaired the desk.",
                photo=ContentFile(image.getvalue(), name="desk.jpg"),
            )
            attachment = self.request.attachments.get()
            evidence = reverse("operations-request-attachment", args=[self.request.pk, attachment.pk])
            response = self.client.get(self.detail)
            for text in ("General", "Assigned technician", "web-technician", "Inspected the desk.", "Repaired the desk.", evidence):
                self.assertContains(response, text)
            for action in ("priority", "assign", "close"):
                self.assertNotContains(response, f'value="{action}"')
            photo = self.client.get(evidence)
            self.assertEqual(photo.status_code, 200)
            self.assertEqual(b"".join(photo.streaming_content), image.getvalue())

            requester_browser = Client()
            requester_browser.force_login(self.requester)
            self.assertEqual(requester_browser.get(evidence).status_code, 403)
            self.assertEqual(requester_browser.post(self.detail, {"action": "close"}).status_code, 403)

        response = self.dispatch("close", follow=True)
        self.assertRedirects(response, self.detail)
        self.assertContains(response, "A completed request must be acknowledged before closure.")
        acknowledge_request(request_id=self.request.pk, actor=self.requester)
        self.assertContains(self.client.get(self.detail), "Close acknowledged request")
        response = self.dispatch("close", follow=True)
        self.assertRedirects(response, self.detail)
        self.assertContains(response, "Request closed.")
        self.request.refresh_from_db()
        self.assertEqual(self.request.status, Status.CLOSED)
        self.assertEqual(self.request.priority, Priority.HIGH)

    def test_directory_access_uses_role_and_model_permissions(self):
        facility_admin = User.objects.create_user("web-facility-admin", role=Role.ADMINISTRATOR, is_staff=True)
        facility_admin.user_permissions.add(Permission.objects.get(codename="change_building", content_type__app_label="facilities"))
        building_list = reverse("admin:facilities_building_changelist")
        self.client.force_login(facility_admin)
        self.assertEqual(self.client.get(building_list).status_code, 200)
        self.assertEqual(self.client.get(reverse("admin:facilities_room_changelist")).status_code, 403)
        self.assertEqual(self.client.get(reverse("admin:accounts_user_changelist")).status_code, 403)

        directory = APIClient()
        directory.credentials(HTTP_AUTHORIZATION=f"Bearer {create_mobile_session(self.admin)['access']}")
        self.assertEqual(directory.get(reverse("technician-list")).status_code, 200)

    def test_reports_render_zero_safe_metrics(self):
        self.client.force_login(self.admin)
        response = self.client.get(reverse("operations-reports"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Pending requests")
        self.assertContains(response, "Unavailable")
