from django.conf import settings
from django.contrib.auth.hashers import make_password
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from accounts.models import Role, User
from facilities.models import Building, Category, Room


def seed_named_reference(model, name, **lookup):
    item, created = model.objects.get_or_create(**lookup, defaults={"name": name})
    if not created and item.name == f"Demo {name}":
        item.name = name
        item.save(update_fields=["name"])
    return item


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

        building = seed_named_reference(Building, "Academic Building", code="DEMO")
        for code, name in (("101", "Classroom"), ("COMMON", "Common Area")):
            seed_named_reference(Room, name, building=building, code=code)

        for code, name in (("DEMO-ELECTRICAL", "Electrical"), ("DEMO-IT", "IT")):
            seed_named_reference(Category, name, code=code)

        self.stdout.write(self.style.SUCCESS("Demo users and reference data are ready."))
