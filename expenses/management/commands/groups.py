"""python manage.py groups — create the Viewer / Manager / Premium groups (Day 17)."""
from django.contrib.auth.models import Group, Permission
from django.core.management.base import BaseCommand

MODELS = ("expense", "income")


class Command(BaseCommand):
    help = "Create Viewer (view only), Manager (all actions) and Premium (export report) groups."

    def handle(self, *args, **options):
        view_codes = [f"view_{m}" for m in MODELS]
        all_codes = [f"{a}_{m}" for m in MODELS for a in ("add", "change", "delete", "view")]

        def perms(codes):
            return Permission.objects.filter(content_type__app_label="expenses",
                                             codename__in=codes)

        viewer, _ = Group.objects.get_or_create(name="Viewer")
        viewer.permissions.set(perms(view_codes))

        manager, _ = Group.objects.get_or_create(name="Manager")
        manager.permissions.set(perms(all_codes))

        premium, _ = Group.objects.get_or_create(name="Premium")
        premium.permissions.set(perms(["can_export_report"]))

        self.stdout.write(self.style.SUCCESS(
            "Groups ready: Viewer (view), Manager (all), Premium (export report)"
        ))
