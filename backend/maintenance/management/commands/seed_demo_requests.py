from contextlib import suppress
from io import BytesIO
from textwrap import fill
from uuid import NAMESPACE_URL, uuid4, uuid5

from django.conf import settings
from django.core.files.base import ContentFile
from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from PIL import Image, ImageDraw

from accounts.models import User
from facilities.models import Building, Category, Room
from maintenance.evidence import evidence_storage
from maintenance.models import AttachmentPurpose, Priority, ServiceRequest, Status, StatusHistory
from maintenance.workflow import (
    acknowledge_request,
    add_update,
    assign_request,
    close_request,
    complete_request,
    review_request,
    set_priority,
    start_request,
)


LOCATIONS = {
    "library": ("DEMO-LIB", "Demo Library", "READ", "Reading Room"),
    "class": ("DEMO", "Demo Academic Building", "101", "Demo Classroom"),
    "lab": ("DEMO-SCI", "Demo Science Building", "LAB", "Teaching Laboratory"),
    "restroom": ("DEMO", "Demo Academic Building", "WC", "Ground-Floor Restroom"),
    "hall": ("DEMO", "Demo Academic Building", "COMMON", "Demo Common Area"),
    "grounds": ("DEMO-GYM", "Demo Recreation Center", "ENTRY", "Main Entrance Walkway"),
}

CATEGORIES = {
    "electrical": "Demo Electrical",
    "it": "Demo IT",
    "plumbing": "Demo Plumbing",
    "building": "Demo Building Repairs",
    "grounds": "Demo Grounds",
    "ventilation": "Demo Ventilation",
}

# Each slug stays stable so reseeding preserves changes made by demo users.
# Notes describe the work already recorded at the selected status.
SCENARIOS = (
    ("reading-light", "library", "electrical", "Flickering light above the library study tables", Status.SUBMITTED, Priority.NORMAL, ""),
    ("loose-hinge", "class", "building", "Loose cabinet hinge in Classroom 101", Status.SUBMITTED, Priority.LOW, ""),
    ("slow-drain", "restroom", "plumbing", "Slow drain at the first handwashing sink", Status.SUBMITTED, Priority.NORMAL, ""),
    ("speaker", "class", "it", "Classroom speaker cuts out during presentations", Status.SUBMITTED, Priority.NORMAL, ""),
    ("walkway-tile", "grounds", "grounds", "Raised paving tile at the recreation center entrance", Status.UNDER_REVIEW, Priority.HIGH, ""),
    ("bench-slat", "hall", "building", "Splintered slat on the bench outside Classroom 101", Status.UNDER_REVIEW, Priority.LOW, ""),
    ("projector-input", "class", "it", "Projector loses signal when the HDMI cable moves", Status.UNDER_REVIEW, Priority.NORMAL, ""),
    ("airflow", "library", "ventilation", "Weak airflow at the rear study area vents", Status.UNDER_REVIEW, Priority.NORMAL, ""),
    ("leaking-tap", "lab", "plumbing", "Dripping tap at the teaching laboratory rinse sink", Status.ASSIGNED, Priority.NORMAL, ""),
    ("door-closer", "library", "building", "Reading room door closer allows the door to slam", Status.ASSIGNED, Priority.HIGH, ""),
    ("walkway-light", "grounds", "electrical", "Exterior light above the entrance walkway is out", Status.ASSIGNED, Priority.HIGH, ""),
    ("toilet-valve", "restroom", "plumbing", "Toilet keeps running after each flush", Status.ASSIGNED, Priority.NORMAL, ""),
    ("ceiling-stain", "hall", "building", "Water stain expanding on the common area ceiling tile", Status.IN_PROGRESS, Priority.HIGH, "Marked the affected area and traced the moisture to the pipe above the tile."),
    ("exhaust-fan", "restroom", "ventilation", "Restroom exhaust fan rattles when switched on", Status.IN_PROGRESS, Priority.NORMAL, "Isolated the fan and found a loose mounting bracket."),
    ("lab-outlet", "lab", "electrical", "Damaged faceplate on a laboratory bench outlet", Status.IN_PROGRESS, Priority.HIGH, "Took the outlet out of service and inspected the enclosure."),
    ("dispenser", "restroom", "building", "Soap dispenser mounting plate is loose", Status.COMPLETED, Priority.NORMAL, "Replaced the mounting anchors and checked the dispenser under normal use."),
    ("door-stop", "class", "building", "Missing doorstop behind the Classroom 101 entrance", Status.COMPLETED, Priority.LOW, "Installed a new rubber doorstop and checked clearance."),
    ("network-jack", "lab", "it", "Network jack has no connection at the instructor bench", Status.COMPLETED, Priority.NORMAL, "Re-terminated the jack and confirmed a stable wired connection."),
    ("rain-drain", "grounds", "grounds", "Leaves block the entrance drain after rain", Status.CLOSED, Priority.NORMAL, "Cleared the drain grille and verified water flows away from the entrance."),
    ("faucet-handle", "restroom", "plumbing", "Loose faucet handle on the accessible sink", Status.CLOSED, Priority.NORMAL, "Secured the handle and confirmed the faucet opens and shuts normally."),
)


def demo_image(stage, description):
    image = Image.new("RGB", (640, 360), "#e7f5f1")
    draw = ImageDraw.Draw(image)
    draw.rectangle((20, 20, 620, 340), outline="#12796f", width=4)
    draw.text((44, 70), "FIXORA DEMO  /  SYNTHETIC EVIDENCE", fill="#125a51", font_size=22)
    draw.text((44, 135), stage, fill="#092d4a", font_size=36)
    draw.multiline_text((44, 211), fill(description, width=52), fill="#092d4a", font_size=19, spacing=6)
    output = BytesIO()
    image.save(output, format="JPEG", quality=84)
    return ContentFile(output.getvalue(), name=f"demo-{uuid4().hex}.jpg")


class Command(BaseCommand):
    help = "Seed 20 fictional campus maintenance requests across the Fixora workflow."

    def handle(self, *args, **options):
        if not settings.DEBUG:
            raise CommandError("Demo requests require DJANGO_DEBUG=True.")

        call_command("seed_demo_data", stdout=self.stdout)
        requester = User.objects.get(username="demo-requester")
        admin = User.objects.get(username="demo-administrator")
        technician = User.objects.get(username="demo-technician")
        rooms = {}
        for key, (building_code, building_name, room_code, room_name) in LOCATIONS.items():
            building, _ = Building.objects.get_or_create(code=building_code, defaults={"name": building_name})
            rooms[key], _ = Room.objects.get_or_create(building=building, code=room_code, defaults={"name": room_name})
        categories = {
            key: Category.objects.get_or_create(code=f"DEMO-{key.upper()}", defaults={"name": name})[0]
            for key, name in CATEGORIES.items()
        }

        created = sum(
            self._seed(scenario, rooms, categories, requester, admin, technician)
            for scenario in SCENARIOS
        )
        self.stdout.write(self.style.SUCCESS(f"Added {created} demo requests. Skipped {len(SCENARIOS) - created} existing requests."))

    def _seed(self, scenario, rooms, categories, requester, admin, technician):
        slug, location, category, description, target, priority, note = scenario
        reference = uuid5(NAMESPACE_URL, f"fixora.demo.request/{slug}")
        storage = evidence_storage()
        paths = []
        try:
            with transaction.atomic():
                request, created = ServiceRequest.objects.get_or_create(
                    reference=reference,
                    defaults={
                        "requester": requester, "room": rooms[location],
                        "category": categories[category], "description": description,
                    },
                )
                if not created:
                    return False
                submission = demo_image("Issue reported", description)
                paths.append(storage.save(f"requests/{reference}/{submission.name}", submission))
                request.attachments.create(
                    uploader=requester, storage_key=paths[-1], purpose=AttachmentPurpose.SUBMISSION,
                    media_type="image/jpeg", byte_size=submission.size,
                )
                StatusHistory.objects.create(request=request, actor=requester, to_status=Status.SUBMITTED)
                self._advance(request, target, priority, note, admin, technician, paths)
        except Exception:
            for path in paths:
                with suppress(OSError):
                    storage.delete(path)
            raise
        return True

    def _advance(self, request, target, priority, note, admin, technician, paths):
        if priority != Priority.NORMAL:
            set_priority(request_id=request.pk, actor=admin, priority=priority)
        if target == Status.SUBMITTED:
            return
        review_request(request_id=request.pk, actor=admin)
        if target == Status.UNDER_REVIEW:
            return
        assign_request(request_id=request.pk, actor=admin, technician_id=technician.pk)
        if target == Status.ASSIGNED:
            return
        start_request(request_id=request.pk, actor=technician)
        if target == Status.IN_PROGRESS:
            add_update(request_id=request.pk, actor=technician, note=note)
            return
        photo = demo_image("Work completed", note)
        paths.append(f"requests/{request.reference}/after/{photo.name}")
        complete_request(request_id=request.pk, actor=technician, note=note, photo=photo)
        if target == Status.CLOSED:
            acknowledge_request(request_id=request.pk, actor=request.requester)
            close_request(request_id=request.pk, actor=admin)
