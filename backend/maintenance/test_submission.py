from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from uuid import uuid4

from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import IntegrityError
from django.test import TestCase
from django.urls import reverse
from PIL import Image
from rest_framework.test import APIClient

from accounts.models import Role, User
from accounts.tokens import create_mobile_session
from facilities.models import Building, Category, Room

from .models import Attachment, AuditEvent, ServiceRequest, Status, StatusHistory


class RequestSubmissionTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.owner = User.objects.create_user("requester")
        cls.stranger = User.objects.create_user("other")
        cls.admin = User.objects.create_superuser("operator")
        cls.technician = User.objects.create_user("tech", role=Role.TECHNICIAN)
        cls.building = Building.objects.create(code="A", name="Annex")
        cls.room = Room.objects.create(building=cls.building, code="101", name="Classroom")
        cls.category = Category.objects.create(code="IT", name="Computers")

    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.enterContext(self.settings(PRIVATE_MEDIA_ROOT=self.root))

    def api(self, user):
        client = APIClient()
        access = create_mobile_session(user)["access"]
        client.credentials(HTTP_AUTHORIZATION=f"Bearer {access}")
        return client

    def image(self, size=(8, 8)):
        content = BytesIO()
        Image.new("RGB", size, "teal").save(content, format="PNG")
        return SimpleUploadedFile("original.png", content.getvalue(), content_type="image/png")

    def submit(self, client, *, headers=None, **extra):
        fields = {
            "room": self.room.pk, "category": self.category.pk, "description": "Demo ceiling light",
            "photo": self.image(), **extra,
        }
        return client.post(reverse("request-list"), fields, format="multipart", headers=headers)

    def test_lost_submission_response_can_be_resolved_and_replayed_by_its_owner(self):
        owner = self.api(self.owner)
        key = str(uuid4())
        headers = {"Idempotency-Key": key}
        lookup = reverse("request-submission")
        self.assertIsNone(owner.get(lookup, {"key": key}).data["reference"])
        created = self.submit(owner, headers=headers)
        self.assertEqual(created.status_code, 201)

        receipt = owner.get(lookup, {"key": key})
        self.assertEqual(receipt.status_code, 200)
        self.assertEqual(receipt["Cache-Control"], "private, no-store")
        self.assertEqual(receipt.data["reference"], created.data["reference"])
        self.assertIsNone(self.api(self.stranger).get(lookup, {"key": key}).data["reference"])

        replay = self.submit(owner, headers=headers)
        self.assertEqual(replay.data["id"], created.data["id"])
        self.assertEqual(ServiceRequest.objects.count(), 1)
        self.assertEqual(Attachment.objects.count(), 1)
        self.assertEqual(StatusHistory.objects.count(), 1)
        self.assertEqual(len(list(self.root.rglob("*.jpg"))), 1)

    def test_submission_receipt_validates_key_and_requester_role(self):
        lookup = reverse("request-submission")
        owner = self.api(self.owner)
        self.assertEqual(owner.get(lookup).status_code, 400)
        self.assertEqual(owner.get(lookup, {"key": "invalid"}).status_code, 400)
        self.assertEqual(self.submit(owner, headers={"Idempotency-Key": "invalid"}).status_code, 400)
        self.assertEqual(self.api(self.technician).get(lookup, {"key": str(uuid4())}).status_code, 403)
        self.assertFalse(ServiceRequest.objects.exists())

    def test_submits_persists_and_shows_request_in_admin(self):
        owner = self.api(self.owner)
        response = self.submit(
            owner, requester=self.stranger.pk, status=Status.CLOSED, priority="urgent", building=999
        )
        self.assertEqual(response.status_code, 201, response.data)
        request = ServiceRequest.objects.get(pk=response.data["id"])
        self.assertEqual(str(request.reference), response.data["reference"])
        self.assertEqual(response.data["title"], request.title)
        self.assertEqual(request.requester, self.owner)
        self.assertEqual(request.status, Status.SUBMITTED)
        self.assertEqual(request.priority, "normal")
        self.assertEqual(response.data["building"], self.building.pk)
        history = owner.get(reverse("request-history", args=[request.pk]))
        self.assertEqual(history.data[0]["to_status"], Status.SUBMITTED)
        self.assertIsNone(history.data[0]["from_status"])
        self.client.force_login(self.admin)
        admin_list = self.client.get(reverse("admin:maintenance_servicerequest_changelist"), {
            "q": str(request.reference),
        })
        self.assertContains(admin_list, str(request.reference))

    def test_media_is_private_and_scoped_to_the_parent_request(self):
        owner = self.api(self.owner)
        one = self.submit(owner).data["id"]
        two = self.submit(owner).data["id"]
        attachments = owner.get(reverse("request-attachments", args=[one])).data
        attachment = attachments[0]
        self.assertNotIn("storage_key", attachment)
        self.assertEqual(attachment["media_type"], "image/jpeg")
        content = reverse("request-attachment-content", args=[one, attachment["id"]])
        file = owner.get(content)
        self.assertTrue(file.streaming)
        self.assertEqual(file["Cache-Control"], "private, no-store")
        self.assertTrue(b"".join(file.streaming_content).startswith(b"\xff\xd8"))
        stranger = self.api(self.stranger)
        self.assertEqual(stranger.get(reverse("request-list")).data["count"], 0)
        hidden = (
            reverse("request-detail", args=[one]), reverse("request-history", args=[one]),
            reverse("request-attachments", args=[one]), content,
        )
        for url in hidden:
            self.assertEqual(stranger.get(url).status_code, 404)
        self.assertEqual(APIClient().get(content).status_code, 401)
        self.assertEqual(owner.get(reverse("request-attachment-content", args=[two, attachment["id"]])).status_code, 404)

    def test_invalid_input_and_nonrequester_submissions_are_rejected(self):
        owner = self.api(self.owner)
        self.assertEqual(self.submit(self.api(self.technician)).status_code, 403)
        self.assertEqual(self.submit(owner, description=" ").status_code, 400)
        self.assertEqual(self.submit(owner, room=99999).status_code, 400)
        self.assertEqual(self.submit(owner, category=99999).status_code, 400)
        self.assertEqual(owner.post(reverse("request-list"), {
            "description": "No photo", "room": self.room.pk, "category": self.category.pk,
        }).status_code, 400)
        invalid = SimpleUploadedFile("fake.png", b"not an image", content_type="image/png")
        self.assertEqual(self.submit(owner, photo=invalid).status_code, 400)
        self.assertEqual(self.submit(owner, photo=self.image((5000, 3201))).status_code, 400)
        self.category.active = False
        self.category.save(update_fields=["active"])
        self.assertEqual(self.submit(owner).status_code, 400)
        self.assertEqual(ServiceRequest.objects.count(), 0)

    def test_edit_requires_owner_and_submitted_state_and_audits_fields(self):
        owner = self.api(self.owner)
        request_id = self.submit(owner).data["id"]
        detail = reverse("request-detail", args=[request_id])
        self.assertEqual(self.api(self.stranger).patch(detail, {"description": "No"}).status_code, 404)
        self.assertEqual(self.api(self.admin).patch(detail, {"description": "No"}).status_code, 403)
        result = owner.patch(detail, {"description": "New details", "status": "closed"})
        self.assertEqual(result.status_code, 200, result.data)
        self.assertEqual(result.data["description"], "New details")
        self.assertEqual(result.data["status"], Status.SUBMITTED)
        self.assertEqual(AuditEvent.objects.get().metadata, {"changed_fields": ["description"]})
        ServiceRequest.objects.filter(pk=request_id).update(status=Status.UNDER_REVIEW)
        self.assertEqual(owner.patch(detail, {"description": "Too late"}).status_code, 409)

    def test_storage_and_database_roll_back_if_history_write_fails(self):
        owner = self.api(self.owner)
        with (
            patch("maintenance.submission.StatusHistory.objects.create", side_effect=IntegrityError("test")),
            self.assertRaises(IntegrityError),
        ):
            self.submit(owner)
        self.assertFalse(ServiceRequest.objects.exists())
        self.assertFalse(Attachment.objects.exists())
        self.assertFalse(StatusHistory.objects.exists())
        self.assertFalse(any(path.is_file() for path in self.root.rglob("*")))
