"""Business logic that must happen all-or-nothing (Day 14).

Every function here wraps its saves in `transaction.atomic()`:
if anything inside raises, everything is rolled back.
"""
from decimal import Decimal, ROUND_DOWN

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.db import transaction
from django.db.models import DecimalField, F, OuterRef, Subquery, Sum, Value
from django.db.models.functions import Coalesce

from .models import Category, Expense, Friend, Income, Share

User = get_user_model()

STARTER_CATEGORIES = [
    ("Food", "🍔", "#ff6b4a"),
    ("Travel", "✈️", "#7ec8ff"),
    ("Bills", "💡", "#ffb02e"),
]


OWNER_DELETE_PERMS = ("delete_expense", "delete_income")


def grant_owner_permissions(user):
    """Let a user delete their own expenses and income (Day 17 permission gate).

    The delete views keep @permission_required("expenses.delete_expense" /
    "expenses.delete_income") and the owner filter. Without this grant a normal
    user got 403 on their own records.
    """
    perms = Permission.objects.filter(
        content_type__app_label="expenses", codename__in=OWNER_DELETE_PERMS
    )
    user.user_permissions.add(*perms)


def give_starter_pack(user):
    """Starter categories + welcome income + welcome expense for an existing user."""
    grant_owner_permissions(user)
    with transaction.atomic():
        for name, icon, color in STARTER_CATEGORIES:
            Category.objects.get_or_create(
                name=name,
                defaults={"icon": icon, "color": color},
            )
        Income.objects.create(user=user, amount=0, source="other", date="2026-01-01")
        Expense.objects.create(
            user=user, amount=0, category="Welcome", date="2026-01-01", note="First entry"
        )


def create_user_with_starter(username, password):
    """Create a user + starter pack in ONE transaction (all or nothing).

    Starter pack (Day 14 Level 1):
      - 3 categories (Food, Travel, Bills) — get_or_create, never duplicated
      - a welcome Income with amount 0
      - a welcome Expense with amount 0
    After the commit (only then) an "Email sent" message is printed
    using transaction.on_commit (Level 3).
    """
    with transaction.atomic():
        user = User.objects.create_user(username, password=password)
        give_starter_pack(user)

        # runs only if the transaction commits — not on rollback
        transaction.on_commit(lambda: print("Email sent to", username))

    return user


def split_expense(user, amount, category, date, friends):
    """Create one Expense + one Share per friend, all in one transaction.

    The bill is split between the friends and the user.
    Decimal.quantize keeps paise exact: the leftover 0.01 goes to the last friend
    so the shares always add up to the full amount.
    """
    total = Decimal(str(amount)).quantize(Decimal("0.01"))
    people = len(friends) + 1          # friends + you
    share = (total / people).quantize(Decimal("0.01"), rounding=ROUND_DOWN)
    remainder = total - share * people

    shares = []
    with transaction.atomic():
        expense = Expense.objects.create(
            user=user, amount=total, category=category, date=date
        )
        for i, friend in enumerate(friends):
            amt = share + remainder if i == len(friends) - 1 else share
            shares.append(Share.objects.create(expense=expense, friend=friend, amount=amt))

    return expense, shares


def with_my_share(qs):
    """Annotate expenses with the friends' total and my own share.

    friends_total = sum of this expense's Share rows (0 when it is not a split)
    my_share      = amount - friends_total  -> what I actually spent

    No model change and no data change: the shares already stored are enough.
    """
    friends = (
        Share.objects.filter(expense=OuterRef("pk"))
        .values("expense")
        .annotate(s=Sum("amount"))
        .values("s")[:1]
    )
    zero = Value(Decimal("0"), output_field=DecimalField(max_digits=12, decimal_places=2))
    return qs.annotate(
        friends_total=Coalesce(
            Subquery(friends, output_field=DecimalField(max_digits=12, decimal_places=2)),
            zero,
        ),
    ).annotate(
        my_share=F("amount") - F("friends_total"),
    )
