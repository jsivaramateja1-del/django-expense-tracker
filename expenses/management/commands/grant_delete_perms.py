"""Backfill: give every existing user the permission to delete their own records."""
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.core.management.base import BaseCommand

from expenses.services import OWNER_DELETE_PERMS


class Command(BaseCommand):
    help = "Grant delete_expense and delete_income to every existing user."

    def handle(self, *args, **options):
        User = get_user_model()
        perms = Permission.objects.filter(
            content_type__app_label="expenses", codename__in=OWNER_DELETE_PERMS
        )
        count = 0
        for user in User.objects.all():
            user.user_permissions.add(*perms)
            count += 1
        self.stdout.write(self.style.SUCCESS("Permissions granted to %d users" % count))
