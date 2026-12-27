"""python manage.py seed — one command to fill the app with sample data.

Day 15 Level 3: custom management command, everything inside one transaction.
"""
from datetime import date, timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.db import transaction

from expenses.models import Budget, Category, Expense, Income

CATEGORIES = [
    ("Food", "🍔", "#ff6b4a", Decimal("3000")),
    ("Travel", "✈️", "#7ec8ff", Decimal("500")),
    ("Bills", "💡", "#ffb02e", Decimal("2500")),
]


class Command(BaseCommand):
    help = "Create a sample user, categories, budgets, expenses and incomes (atomic)."

    @transaction.atomic
    def handle(self, *args, **options):
        User = get_user_model()

        user, created = User.objects.get_or_create(
            username="teja",
            defaults={"email": "teja@example.com", "monthly_salary": Decimal("25000")},
        )
        if created:
            user.set_password("pass12345")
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

        today = date.today()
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
            "Seed done: user 'teja' (password pass12345) with categories, budgets, "
            "expenses and incomes."
        ))
