"""python manage.py demo_user — a demo account that looks like an old, daily user.

Unlike `seed` (development only), this command is allowed with DEBUG off, so it
can be run on the live site. It only ever touches the demo user's own rows.

    python manage.py demo_user --password "Demo@2026"
    python manage.py demo_user --reset --password "Demo@2026"
"""
import os
import random
import secrets
from datetime import timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from expenses.models import Budget, Category, Expense, Friend, Income, Share
from expenses.services import grant_owner_permissions

CATEGORIES = [
    ("Food", "🍔", "#ff6b4a", "4500"),
    ("Travel", "✈️", "#7ec8ff", "1200"),
    ("Bills", "💡", "#ffb02e", "3000"),
    ("Chai", "☕", "#c2e85a", "700"),
    ("Other", "💸", "#d9c7ff", "900"),
]

NOTES = {
    "Food": ["canteen lunch", "mess bill", "swiggy dinner", "samosa", "groceries", "hostel mess"],
    "Travel": ["bus pass", "auto to college", "train ticket", "petrol", "bike service"],
    "Bills": ["mobile recharge", "wifi bill", "electricity bill", "hostel rent"],
    "Chai": ["chai", "filter coffee", "cool drink"],
    "Other": ["stationery", "xerox", "book", "movie ticket"],
}

AMOUNTS = {
    "Food": (60, 260),
    "Travel": (20, 180),
    "Bills": (150, 900),
    "Chai": (10, 40),
    "Other": (20, 300),
}

# chance a day gets an expense in each category (a busy student day)
CHANCE = {"Food": 0.35, "Travel": 0.18, "Bills": 0.04, "Chai": 0.25, "Other": 0.08}

FRIENDS = ["Ravi", "Sita"]

SPLIT_BILLS = [
    (2, 600, "Food", "dinner with friends"),
    (6, 450, "Food", "swiggy group order"),
    (11, 300, "Travel", "cab to movie"),
]


class Command(BaseCommand):
    help = "Create a demo user with ~2 months of daily data (works with DEBUG off)."

    def add_arguments(self, parser):
        parser.add_argument("--username", default="demo")
        parser.add_argument("--password", default="")
        parser.add_argument("--reset", action="store_true",
                            help="delete this demo user's rows and build them again")
        parser.add_argument("--days", type=int, default=60)

    @transaction.atomic
    def handle(self, *args, **opts):
        User = get_user_model()
        username = opts["username"].strip() or "demo"
        password = (opts["password"] or os.environ.get("DJANGO_DEMO_PASSWORD", "")).strip()
        generated = False
        if not password:
            password = secrets.token_urlsafe(9)
            generated = True

        user, created = User.objects.get_or_create(
            username=username,
            defaults={"email": "demo@example.com", "monthly_salary": Decimal("25000")},
        )
        user.set_password(password)
        user.save()

        if not created and not opts["reset"]:
            self.stdout.write(self.style.WARNING(
                "User '%s' already exists — use --reset to rebuild its data." % username
            ))
            return

        if opts["reset"]:
            Expense.objects.filter(user=user).delete()      # cascades to shares
            Income.objects.filter(user=user).delete()
            Budget.objects.filter(user=user).delete()
            Friend.objects.filter(user=user).delete()

        grant_owner_permissions(user)

        cats = {}
        for name, icon, color, limit in CATEGORIES:
            cat, _ = Category.objects.get_or_create(
                name=name, defaults={"icon": icon, "color": color}
            )
            cats[name] = cat
            Budget.objects.update_or_create(
                user=user, category=cat, defaults={"limit": Decimal(limit)}
            )

        friends = [Friend.objects.create(user=user, name=n) for n in FRIENDS]

        rnd = random.Random(42)
        today = timezone.localdate()
        days = max(1, opts["days"])

        for offset in range(days):
            day = today - timedelta(days=offset)
            for name in ("Food", "Travel", "Bills", "Chai", "Other"):
                if rnd.random() > CHANCE[name]:
                    continue
                lo, hi = AMOUNTS[name]
                amount = Decimal(rnd.randrange(lo, hi + 1))
                Expense.objects.create(
                    user=user,
                    amount=amount,
                    category=name,
                    date=day,
                    note=rnd.choice(NOTES[name]),
                )

        # make sure the last 12 days each have at least one expense (a real streak)
        for offset in range(min(12, days)):
            day = today - timedelta(days=offset)
            if not Expense.objects.filter(user=user, date=day).exists():
                Expense.objects.create(
                    user=user, amount=Decimal(rnd.randrange(60, 200)),
                    category="Food", date=day, note=rnd.choice(NOTES["Food"]),
                )

        # a few split bills in the last two weeks (shares are what friends owe)
        for offset, total, category, note in SPLIT_BILLS:
            day = today - timedelta(days=offset)
            e = Expense.objects.create(
                user=user, amount=Decimal(total), category=category, date=day, note=note
            )
            each = (Decimal(total) / Decimal(len(friends) + 1)).quantize(Decimal("0.01"))
            for f in friends:
                Share.objects.create(expense=e, friend=f, amount=each)

        # income: salary on the 1st of this and last month + a little freelance
        this_month = today.replace(day=1)
        last_month = (this_month - timedelta(days=1)).replace(day=1)
        Income.objects.create(user=user, amount=Decimal("25000"), source="salary", date=this_month)
        Income.objects.create(user=user, amount=Decimal("25000"), source="salary", date=last_month)
        Income.objects.create(user=user, amount=Decimal("1500"), source="freelance",
                              date=this_month + timedelta(days=4))

        n_exp = Expense.objects.filter(user=user).count()
        n_inc = Income.objects.filter(user=user).count()
        self.stdout.write(self.style.SUCCESS(
            "Demo user '%s' ready: %d expenses, %d incomes, %d budgets, %d friends."
            % (username, n_exp, n_inc, len(CATEGORIES), len(friends))
        ))
        if generated:
            self.stdout.write("Generated password (shown once): %s" % password)
        else:
            self.stdout.write("Password: %s" % password)
