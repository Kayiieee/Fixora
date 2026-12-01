from django.conf import settings
from django.contrib.auth.hashers import make_password
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from accounts.models import Role, User
from facilities.models import Building, Category, Room


class Command(BaseCommand):
    help = "Create synthetic users and reference data in a development database."

    @transaction.atomic
    def handle(self, *args, **options):
        if not settings.DEBUG:
            raise CommandError("Demo data requires DJANGO_DEBUG=True.")

        for role in Role:
            User.objects.get_or_create(
                username=f"demo-{role.value}",
                defaults={
                    "display_name": f"Demo {role.label}",
                    "role": role,
                    "password": make_password(None),
                },
            )

        building, _ = Building.objects.get_or_create(
            code="DEMO", defaults={"name": "Demo Academic Building"}
        )
        for code, name in (("101", "Demo Classroom"), ("COMMON", "Demo Common Area")):
            Room.objects.get_or_create(building=building, code=code, defaults={"name": name})

        for code, name in (("DEMO-ELECTRICAL", "Demo Electrical"), ("DEMO-IT", "Demo IT")):
            Category.objects.get_or_create(code=code, defaults={"name": name})

        self.stdout.write(self.style.SUCCESS("Demo users and reference data are ready."))
