from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from django.test import TestCase
from django.urls import reverse
from PIL import Image
from rest_framework.test import APIClient

from accounts.models import Role, User
from facilities.models import Building, Category, Room

from .evidence import PREVIEW_SIZE
from .models import AttachmentPurpose, ServiceRequest


class WebEvidenceTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin = User.objects.create_user("evidence-admin", role=Role.ADMINISTRATOR)
        cls.requester = User.objects.create_user("evidence-owner", role=Role.REQUESTER)
        cls.technician = User.objects.create_user("evidence-tech", role=Role.TECHNICIAN)
        building = Building.objects.create(code="EVD", name="Evidence Building")
        room = Room.objects.create(building=building, code="1", name="Evidence Room")
        category = Category.objects.create(code="EVD-GEN", name="General")
        cls.request, cls.other_request = [
            ServiceRequest.objects.create(
                requester=cls.requester, room=room, category=category, description=description,
            )
            for description in ("Request with evidence", "Separate request")
        ]
        cls.attachment = cls.request.attachments.create(
            uploader=cls.requester, storage_key="requests/sample.jpg", purpose=AttachmentPurpose.SUBMISSION,
            media_type="image/jpeg", byte_size=1,
        )

    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.enterContext(self.settings(PRIVATE_MEDIA_ROOT=self.root))
        self.original_file = self.root / self.attachment.storage_key
        self.original_file.parent.mkdir()
        self.original_url = self.attachment_url("attachment")
        self.preview_url = self.attachment_url("attachment-preview")
        self.client.force_login(self.admin)

    def attachment_url(self, endpoint, request_id=None):
        return reverse(
            f"operations-request-{endpoint}",
            args=[request_id if request_id is not None else self.request.pk, self.attachment.pk],
        )

    def save_original(self, size=(1600, 1200)):
        original = Image.effect_noise(size, 54).convert("RGB")
        original.save(self.original_file, format="JPEG", quality=88)
        self.attachment.byte_size = self.original_file.stat().st_size
        self.attachment.save(update_fields=["byte_size"])

    def test_api_preview_is_small_and_uses_request_attachment_permissions(self):
        self.save_original()
        client = APIClient()
        url = reverse("request-attachment-preview", args=[self.request.pk, self.attachment.pk])
        client.force_authenticate(self.technician)
        self.assertEqual(client.get(url).status_code, 404)
        client.force_authenticate(self.requester)
        response = client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Cache-Control"], "private, no-store")
        content = b"".join(response.streaming_content)
        self.assertLess(len(content), self.attachment.byte_size * 0.30)
        with Image.open(BytesIO(content)) as image:
            self.assertEqual(image.size, PREVIEW_SIZE)
        wrong_request = reverse("request-attachment-preview", args=[self.other_request.pk, self.attachment.pk])
        self.assertEqual(client.get(wrong_request).status_code, 404)

    def test_detail_loads_only_previews_and_links_to_originals(self):
        detail = self.client.get(reverse("operations-request-detail", args=[self.request.pk]))
        self.assertContains(detail, f'src="{self.preview_url}"')
        self.assertContains(detail, 'loading="lazy"')
        self.assertContains(detail, f'height="{PREVIEW_SIZE[1]}"')
        self.assertContains(detail, f'width="{PREVIEW_SIZE[0]}"')
        self.assertContains(detail, f'href="{self.original_url}"')
        self.assertNotContains(detail, f'src="{self.original_url}"')

    def test_preview_and_original_use_three_queries_with_private_headers(self):
        self.save_original()
        with self.assertNumQueries(3):
            preview = self.client.get(self.preview_url)
        preview_bytes = b"".join(preview.streaming_content)
        self.assertLess(len(preview_bytes), self.attachment.byte_size * 0.30)
        with Image.open(BytesIO(preview_bytes)) as image:
            self.assertEqual(image.size, PREVIEW_SIZE)
            self.assertEqual(image.format, "JPEG")
        with self.assertNumQueries(3):
            original = self.client.get(self.original_url)
        self.assertEqual(b"".join(original.streaming_content), self.original_file.read_bytes())
        for response in (preview, original):
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response["Cache-Control"], "private, no-store")
            self.assertEqual(response["X-Content-Type-Options"], "nosniff")
            self.assertEqual(response["Content-Type"], "image/jpeg")
        with patch("maintenance.evidence.Image.open", side_effect=AssertionError("Cached preview should be reused")):
            cached = self.client.get(self.preview_url)
            self.assertEqual(b"".join(cached.streaming_content), preview_bytes)
        self.assertEqual(len(list(self.root.glob("previews/v1/*/*.jpg"))), 1)
        self.original_file.unlink()
        self.assertEqual(self.client.get(self.preview_url).status_code, 404)

    def test_both_routes_require_admin_and_matching_parent(self):
        self.save_original(size=(64, 48))
        for endpoint in ("attachment", "attachment-preview"):
            with self.subTest(endpoint=endpoint):
                mismatched = self.attachment_url(endpoint, self.other_request.pk)
                self.assertEqual(self.client.get(mismatched).status_code, 404)
        self.client.logout()
        for url in (self.original_url, self.preview_url):
            self.assertEqual(self.client.get(url).status_code, 302)
        for user in (self.requester, self.technician):
            self.client.force_login(user)
            for url in (self.original_url, self.preview_url):
                self.assertEqual(self.client.get(url).status_code, 403)
        self.assertFalse((self.root / "previews").exists())

    def test_missing_and_unreadable_evidence_preview_returns_404(self):
        self.assertEqual(self.client.get(self.original_url).status_code, 404)
        self.assertEqual(self.client.get(self.preview_url).status_code, 404)
        self.original_file.write_bytes(b"Not a readable photo")
        self.assertEqual(self.client.get(self.preview_url).status_code, 404)
        self.assertFalse((self.root / "previews").exists())

    def test_preview_still_serves_when_cache_cannot_publish(self):
        self.save_original(size=(64, 48))
        with patch("maintenance.evidence.Path.replace", side_effect=PermissionError):
            preview = self.client.get(self.preview_url)
        self.assertEqual(preview.status_code, 200)
        with Image.open(BytesIO(b"".join(preview.streaming_content))) as image:
            self.assertEqual(image.size, (64, 48))
        self.assertFalse(any(path.is_file() for path in (self.root / "previews").rglob("*")))
