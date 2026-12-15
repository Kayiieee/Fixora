from datetime import timedelta
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory

from django.core.exceptions import ValidationError
from django.contrib.auth.models import AnonymousUser
from django.core.management import call_command
from django.db import IntegrityError, connection, transaction
from django.db.models import ProtectedError
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from accounts.models import Role, User
from facilities.models import Building, Category, Room
from notifications.models import Notification, NotificationKind
from notifications.access import visible_notifications

from .access import visible_request_children, visible_requests

from .models import (
    Assignment, Attachment, AttachmentPurpose, MaintenanceUpdate, ServiceRequest, Status,
    UpdateKind,
)


class DatabaseFoundationTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.requester = User.objects.create_user(username="requester")
        cls.technician = User.objects.create_user(username="technician", role=Role.TECHNICIAN)
        cls.operator = User.objects.create_superuser(username="operator")
        cls.building = Building.objects.create(code="A", name="Academic Building")
        cls.room = Room.objects.create(building=cls.building, code="101", name="Classroom")
        cls.category = Category.objects.create(code="IT", name="IT")
        cls.request = ServiceRequest.objects.create(
            requester=cls.requester, room=cls.room, category=cls.category, description="Demo issue"
        )

    def create_assignment(self):
        return Assignment.objects.create(
            request=self.request, technician=self.technician, assigned_by=self.operator
        )

    def test_custom_user_defaults_and_role_constraint(self):
        self.assertEqual(self.requester.role, Role.REQUESTER)
        self.assertEqual(self.operator.role, Role.ADMINISTRATOR)
        with self.assertRaises(IntegrityError), transaction.atomic():
            User.objects.filter(pk=self.requester.pk).update(role="guest")

    def test_room_code_is_unique_per_building(self):
        another = Building.objects.create(code="B", name="Annex")
        Room.objects.create(building=another, code=self.room.code, name="Annex classroom")
        with self.assertRaises(IntegrityError), transaction.atomic():
            Room.objects.create(building=self.building, code=self.room.code, name="Duplicate")

    def test_request_protects_referenced_records(self):
        for record in (self.room, self.category, self.requester):
            with self.subTest(record=record), self.assertRaises(ProtectedError):
                record.delete()

    def test_request_reference_unique_and_status_valid(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            ServiceRequest.objects.create(
                reference=self.request.reference, requester=self.requester, room=self.room,
                category=self.category, description="Duplicate reference",
            )
        with self.assertRaises(IntegrityError), transaction.atomic():
            ServiceRequest.objects.filter(pk=self.request.pk).update(status="invalid")
        self.assertEqual(self.request.status, Status.SUBMITTED)

    def test_request_timestamps_and_acknowledging_actor(self):
        requests = ServiceRequest.objects.filter(pk=self.request.pk)
        with self.assertRaises(IntegrityError), transaction.atomic():
            requests.update(completed_at=self.request.submitted_at - timedelta(seconds=1))
        now = timezone.now()
        requests.update(completed_at=now)
        with self.assertRaises(IntegrityError), transaction.atomic():
            requests.update(acknowledged_at=now, acknowledged_by=self.technician)
        self.assertEqual(requests.update(acknowledged_at=now, acknowledged_by=self.requester), 1)

    def test_one_active_assignment_per_request(self):
        first = self.create_assignment()
        with self.assertRaises(IntegrityError), transaction.atomic():
            self.create_assignment()
        first.ended_at = timezone.now()
        first.save(update_fields=["ended_at"])
        self.assertNotEqual(self.create_assignment().pk, first.pk)

    def test_record_scope_for_roles_and_inactive_users(self):
        outsider = User.objects.create_user(username="outsider")
        unassigned = User.objects.create_user(username="unassigned", role=Role.TECHNICIAN)
        assignment = self.create_assignment()
        other = ServiceRequest.objects.create(
            requester=outsider, room=self.room, category=self.category, description="Other issue"
        )
        evidence = Attachment.objects.create(
            request=self.request, uploader=self.requester, storage_key="test/owned.jpg",
            purpose=AttachmentPurpose.SUBMISSION, media_type="image/jpeg", byte_size=10,
        )
        notice = Notification.objects.create(
            request=self.request, recipient=self.requester,
            event_key="owned-1", kind=NotificationKind.STATUS,
        )
        cases = (
            (self.requester, [self.request]), (outsider, [other]),
            (self.technician, [self.request]), (unassigned, []),
            (self.operator, [self.request, other]), (AnonymousUser(), []),
        )
        for user, expected in cases:
            with self.subTest(user=user):
                self.assertCountEqual(visible_requests(user), expected)
                expected_evidence = [evidence] if self.request in expected else []
                self.assertCountEqual(visible_request_children(user, Attachment.objects.all()), expected_evidence)
        self.assertCountEqual(visible_notifications(self.requester, Notification.objects.all()), [notice])
        self.assertFalse(visible_notifications(self.operator, Notification.objects.all()).exists())
        self.technician.is_active = False
        self.assertFalse(visible_requests(self.technician).exists())
        self.technician.is_active = True
        assignment.ended_at = timezone.now()
        assignment.save(update_fields=["ended_at"])
        self.assertFalse(visible_requests(self.technician).exists())

    def test_child_records_validate_parent_scope(self):
        assignment = self.create_assignment()
        update = MaintenanceUpdate(
            assignment=assignment, author=self.requester, kind=UpdateKind.PROGRESS, note="Synthetic note",
        )
        with self.assertRaises(ValidationError) as invalid_update:
            update.full_clean()
        self.assertIn("author", invalid_update.exception.message_dict)
        update.author = self.technician
        update.full_clean()
        update.save()
        another = ServiceRequest.objects.create(
            requester=self.requester, room=self.room, category=self.category, description="Other issue"
        )
        with self.assertRaises(ValidationError) as invalid_attachment:
            Attachment(
                request=another, update=update, storage_key="test/after.jpg",
                purpose=AttachmentPurpose.AFTER, uploader=self.technician,
                media_type="image/jpeg", byte_size=10,
            ).full_clean()
        self.assertIn("update", invalid_attachment.exception.message_dict)

    def test_attachment_requires_positive_size(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            Attachment.objects.create(
                request=self.request, uploader=self.requester, storage_key="test/empty.jpg",
                purpose=AttachmentPurpose.SUBMISSION, media_type="image/jpeg", byte_size=0,
            )

    def test_notification_deduplicates_by_recipient_and_event(self):
        values = {"request": self.request, "event_key": "status-1", "kind": NotificationKind.STATUS}
        Notification.objects.create(recipient=self.requester, **values)
        Notification.objects.create(recipient=self.technician, **values)
        with self.assertRaises(IntegrityError), transaction.atomic():
            Notification.objects.create(recipient=self.requester, **values)

    def test_expected_postgresql_indexes_exist(self):
        tables = {
            ServiceRequest: {
                "request_owner_submitted_idx", "request_status_submitted_idx", "request_completed_idx",
            },
            Assignment: {"assignment_active_tech_idx", "assignment_one_active_per_request"},
            Notification: {"notification_inbox_idx"},
        }
        with connection.cursor() as cursor:
            for model, expected in tables.items():
                with self.subTest(table=model._meta.db_table):
                    constraints = connection.introspection.get_constraints(cursor, model._meta.db_table)
                    indexes = {name for name, item in constraints.items() if item["index"]}
                    self.assertEqual(expected - indexes, set())
            notification_constraints = connection.introspection.get_constraints(
                cursor, Notification._meta.db_table
            )
            self.assertTrue(notification_constraints["notification_unique_event"]["unique"])

    def test_admin_can_inspect_but_cannot_edit_workflow(self):
        self.client.force_login(self.operator)
        detail = reverse("admin:maintenance_servicerequest_change", args=[self.request.pk])
        self.assertEqual(self.client.get(detail).status_code, 200)
        self.assertEqual(self.client.post(detail, {"status": Status.CLOSED}).status_code, 403)
        self.assertEqual(self.client.get(reverse("admin:maintenance_servicerequest_add")).status_code, 403)
        self.request.refresh_from_db()
        self.assertEqual(self.request.status, Status.SUBMITTED)

    @override_settings(DEBUG=True)
    def test_demo_seed_is_idempotent_and_credentials_are_disabled(self):
        call_command("seed_demo_data", stdout=StringIO())
        call_command("seed_demo_data", stdout=StringIO())
        users = User.objects.filter(username__startswith="demo-")
        self.assertCountEqual(users.values_list("role", flat=True), Role.values)
        self.assertTrue(all(not user.has_usable_password() and not user.is_staff for user in users))
        self.assertEqual(Room.objects.filter(building__code="DEMO").count(), 2)
        self.assertEqual(Category.objects.filter(code__startswith="DEMO-").count(), 2)

    @override_settings(DEBUG=True)
    def test_demo_requests_cover_the_workflow_and_preserve_existing_edits(self):
        with TemporaryDirectory() as media_root, self.settings(PRIVATE_MEDIA_ROOT=Path(media_root)):
            call_command("seed_demo_requests", stdout=StringIO())
            requests = ServiceRequest.objects.filter(requester__username="demo-requester")
            self.assertEqual(requests.count(), 20)
            self.assertEqual(set(requests.values_list("status", flat=True)), set(Status.values))
            self.assertEqual(Attachment.objects.filter(
                request__in=requests, purpose=AttachmentPurpose.SUBMISSION,
            ).count(), 20)
            finished = requests.filter(status__in=[Status.COMPLETED, Status.CLOSED])
            self.assertEqual(Attachment.objects.filter(
                request__in=finished, purpose=AttachmentPurpose.AFTER,
            ).count(), finished.count())
            self.assertFalse(requests.filter(status=Status.CLOSED, acknowledged_at__isnull=True).exists())
            item = requests.filter(status=Status.SUBMITTED).first()
            item.description = "Updated for the demo"
            item.save(update_fields=["description"])
            call_command("seed_demo_requests", stdout=StringIO())
            self.assertEqual(requests.count(), 20)
            item.refresh_from_db()
            self.assertEqual(item.description, "Updated for the demo")
            self.assertEqual(len(list(Path(media_root).rglob("*.jpg"))), 20 + finished.count())
