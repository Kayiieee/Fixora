from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.urls import reverse
from PIL import Image
from rest_framework.test import APIClient

from accounts.models import Role, User
from accounts.tokens import create_mobile_session
from facilities.models import Building, Category, Room

from .models import Attachment, AuditEvent, Assignment, ServiceRequest, Status, StatusHistory


class MaintenanceWorkflowTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.owner = User.objects.create_user("workflow-owner")
        cls.stranger = User.objects.create_user("workflow-stranger")
        cls.admin = User.objects.create_superuser("workflow-admin")
        cls.technician = User.objects.create_user("workflow-tech", role=Role.TECHNICIAN)
        cls.other_technician = User.objects.create_user("workflow-other", role=Role.TECHNICIAN)
        building = Building.objects.create(code="WF", name="Workflow Building")
        cls.room = Room.objects.create(building=building, code="101", name="Room 101")
        cls.category = Category.objects.create(code="WF-ELEC", name="Electrical")

    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.enterContext(self.settings(PRIVATE_MEDIA_ROOT=self.root))

    def api(self, user):
        client = APIClient()
        client.credentials(HTTP_AUTHORIZATION=f"Bearer {create_mobile_session(user)['access']}")
        return client

    def image(self):
        content = BytesIO()
        Image.new("RGB", (12, 12), "orange").save(content, format="PNG")
        return SimpleUploadedFile("completion.png", content.getvalue(), content_type="image/png")

    def create_request(self):
        return ServiceRequest.objects.create(
            requester=self.owner, room=self.room, category=self.category,
            description="Leaking fixture", status=Status.SUBMITTED,
        )

    def url(self, action, request):
        return reverse(f"request-{action}", args=[request.pk])

    def test_full_lifecycle_requires_assignment_and_acknowledgement(self):
        request = self.create_request()
        admin = self.api(self.admin)
        tech = self.api(self.technician)
        owner = self.api(self.owner)

        self.assertEqual(admin.post(self.url("review", request)).status_code, 200)
        self.assertEqual(admin.patch(self.url("priority", request), {"priority": "high"}).status_code, 200)
        assigned = admin.post(self.url("assignments", request), {"technician": self.technician.pk})
        self.assertEqual(assigned.status_code, 200, assigned.data)
        self.assertEqual(assigned.data["status"], Status.ASSIGNED)
        self.assertEqual(tech.post(self.url("start", request)).status_code, 200)
        progress = tech.post(self.url("updates", request), {"note": "Inspected and isolated the fault."})
        self.assertEqual(progress.status_code, 201, progress.data)
        self.assertEqual(tech.post(self.url("complete", request), {"note": "Replaced the damaged fixture", "photo": self.image()}, format="multipart").status_code, 200)
        request.refresh_from_db()
        self.assertEqual(request.status, Status.COMPLETED)
        self.assertEqual(request.attachments.filter(purpose="after").count(), 1)
        self.assertEqual(owner.post(self.url("acknowledge", request)).status_code, 200)
        self.assertEqual(admin.post(self.url("close", request)).status_code, 200)
        request.refresh_from_db()
        self.assertEqual(request.status, Status.CLOSED)
        self.assertIsNotNone(request.acknowledged_at)
        self.assertEqual(list(request.status_history.values_list("to_status", flat=True)), [Status.UNDER_REVIEW, Status.ASSIGNED, Status.IN_PROGRESS, Status.COMPLETED, Status.CLOSED])
        self.assertEqual(AuditEvent.objects.filter(request=request).count(), 7)

    def test_invalid_transitions_and_roles_are_rejected(self):
        request = self.create_request()
        admin, tech, stranger = self.api(self.admin), self.api(self.technician), self.api(self.stranger)
        self.assertEqual(tech.post(self.url("review", request)).status_code, 403)
        self.assertEqual(admin.post(self.url("start", request)).status_code, 403)
        self.assertEqual(admin.post(self.url("close", request)).status_code, 409)
        self.assertEqual(stranger.get(reverse("request-detail", args=[request.pk])).status_code, 404)
        self.assertEqual(admin.post(self.url("review", request)).status_code, 200)
        self.assertEqual(admin.post(self.url("assignments", request), {"technician": self.other_technician.pk}).status_code, 200)
        self.assertEqual(tech.post(self.url("start", request)).status_code, 404)

    def test_completion_requires_note_and_photo(self):
        request = self.create_request()
        admin, tech = self.api(self.admin), self.api(self.technician)
        admin.post(self.url("review", request))
        admin.post(self.url("assignments", request), {"technician": self.technician.pk})
        tech.post(self.url("start", request))
        self.assertEqual(tech.post(self.url("complete", request), {"note": "missing evidence"}).status_code, 400)
        request.refresh_from_db()
        self.assertEqual(request.status, Status.IN_PROGRESS)
        self.assertEqual(Attachment.objects.count(), 0)

    def test_progress_retry_keeps_one_note_after_completion(self):
        request = self.create_request()
        admin, tech = self.api(self.admin), self.api(self.technician)
        admin.post(self.url("review", request))
        admin.post(self.url("assignments", request), {"technician": self.technician.pk})
        tech.post(self.url("start", request))

        path = self.url("updates", request)
        fields = {"note": "Inspected the fixture.", "operation_key": str(uuid4())}
        first = tech.post(path, fields)
        self.assertEqual(first.status_code, 201)
        replay = tech.post(path, fields)
        self.assertEqual(replay.data["id"], first.data["id"])
        self.assertEqual(tech.post(path, fields | {"note": "Changed note."}).status_code, 409)
        self.assertEqual(request.assignments.get().updates.filter(kind="progress").count(), 1)
        completed = tech.post(
            self.url("complete", request),
            {"note": "Repair complete.", "photo": self.image()},
            format="multipart",
        )
        self.assertEqual(completed.status_code, 200)
        self.assertEqual(tech.post(path, fields).data["id"], first.data["id"])
        self.assertEqual(request.assignments.get().updates.filter(kind="progress").count(), 1)
