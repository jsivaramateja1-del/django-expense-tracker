"""python manage.py seed — fill the app with sample data for local development.

Day 15 Level 3: custom management command, everything inside one transaction.

Refuses to run when DEBUG is off. The sample user's password comes from the
DJANGO_SEED_PASSWORD environment variable, or is generated and printed once.
"""
import os
import secrets

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from datetime import timedelta
from decimal import Decimal

from expenses.models import Budget, Category, Expense, Income

CATEGORIES = [
    ("Food", "🍔", "#ff6b4a", Decimal("3000")),
    ("Travel", "✈️", "#7ec8ff", Decimal("500")),
    ("Bills", "💡", "#ffb02e", Decimal("2500")),
]


class Command(BaseCommand):
    help = "Create a sample user, categories, budgets, expenses and incomes (atomic)."

    def handle(self, *args, **options):
        if not settings.DEBUG:
            raise CommandError(
                "seed only runs in development: set DJANGO_DEBUG=1 first."
            )
        self._seed()

    @transaction.atomic
    def _seed(self):
        User = get_user_model()

        password = os.environ.get("DJANGO_SEED_PASSWORD", "").strip()
        generated = False
        if not password:
            password = secrets.token_urlsafe(12)
            generated = True

        user, created = User.objects.get_or_create(
            username="teja",
            defaults={"email": "teja@example.com", "monthly_salary": Decimal("25000")},
        )
        if created:
            user.set_password(password)
            user.save()

        cats = {}
        for name, icon, color, limit in CATEGORIES:
            cat, _ = Category.objects.get_or_create(
                name=name, defaults={"icon": icon, "color": color}
            )
            cats[name] = cat
            Budget.objects.get_or_create(
                user=user, category=cat, defaults={"limit": limit}
            )

        today = timezone.localdate()
        if not Expense.objects.filter(user=user).exists():
            sample = [
                (0, 250, "Food", "Lunch at canteen"),
                (1, 120, "Travel", "Auto to station"),
                (2, 850, "Bills", "Electricity bill"),
                (3, 1240, "Food", "Groceries"),
            ]
            for offset, amount, category, note in sample:
                Expense.objects.create(
                    user=user, amount=amount, category=category,
                    date=today - timedelta(days=offset), note=note,
                )
            Income.objects.create(user=user, amount=25000, source="salary", date=today)
            Income.objects.create(user=user, amount=1000, source="gift", date=today)

        self.stdout.write(self.style.SUCCESS(
            "Seed done: user 'teja' with categories, budgets, expenses and incomes."
        ))
        if created:
            if generated:
                self.stdout.write(
                    "Generated a local password for 'teja' (shown once): %s" % password
                )
            else:
                self.stdout.write("Password for 'teja' taken from DJANGO_SEED_PASSWORD.")
