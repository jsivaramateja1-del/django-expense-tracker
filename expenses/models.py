from decimal import Decimal

from django.conf import settings
from django.db import models
from django.utils import timezone
from django.core.validators import MinValueValidator


class Tag(models.Model):
    name = models.CharField(max_length=30)

    def __str__(self):
        return self.name

class Friend(models.Model):
    # CASCADE: a friend belongs to one user — delete the user, their friends go too
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    name = models.CharField(max_length=50)
    phone = models.CharField(max_length=15, blank=True)

    def __str__(self):
        return self.name


class Expense(models.Model):
    # CASCADE: expenses are personal — deleting the user should delete their data
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    amount = models.DecimalField(
        max_digits=10, decimal_places=2, validators=[MinValueValidator(Decimal("0"))]
    )
    category = models.CharField(max_length=50)
    # Day 26 — default=timezone.localdate (no brackets!): Django calls it per new row,
    # so a new expense is dated "today" in TIME_ZONE (IST), not in UTC.
    date = models.DateField(default=timezone.localdate)
    note = models.CharField(max_length=200, blank=True)
    tags = models.ManyToManyField(Tag, blank=True)
    split_with = models.ManyToManyField(Friend, blank=True)
    # Day 25 — the client's own id (UUID). unique=True = a database UNIQUE constraint,
    # so a retried POST on a slow network cannot save the same expense twice.
    # null=True keeps the old rows valid (NULLs are not compared by UNIQUE).
    client_id = models.UUIDField(unique=True, null=True, blank=True)
    # Day 26 Level 2 — when the row was really created (UTC aware), for "2 hours ago"
    created_at = models.DateTimeField(auto_now_add=True, null=True)

    class Meta:
        # Day 17 Level 3 — custom permission
        permissions = [("can_export_report", "Can export the monthly report")]

    def __str__(self):
        return f"{self.category} · ₹{self.amount}"


SOURCE_CHOICES = [
    ("salary", "Salary"),
    ("freelance", "Freelance"),
    ("gift", "Gift"),
    ("other", "Other"),
]

class Income(models.Model):
    # CASCADE: income is personal, same rule as Expense
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    amount = models.DecimalField(
        max_digits=10, decimal_places=2, validators=[MinValueValidator(0)]
    )
    source = models.CharField(max_length=20, choices=SOURCE_CHOICES)
    date = models.DateField(default=timezone.localdate)   # Day 26 Level 1
    # Day 25 Level 1 — the same guard for income
    client_id = models.UUIDField(unique=True, null=True, blank=True)

    def __str__(self):
        return f"{self.source} · ₹{self.amount}"

class Category(models.Model):
    name = models.CharField(max_length=30)
    icon = models.CharField(max_length=10)
    color = models.CharField(max_length=7)
    # soft delete (Day 13 Level 2): archive instead of deleting the row
    is_active = models.BooleanField(default=True)

    class Meta:
        verbose_name_plural = "Categories"

    def __str__(self):
        return f"{self.icon} {self.name}"

class Budget(models.Model):
    # CASCADE: a budget belongs to one user
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    # PROTECT: a category that has a budget must not vanish by accident
    category = models.ForeignKey(Category, on_delete=models.PROTECT)
    limit = models.DecimalField(
        max_digits=10, decimal_places=2, validators=[MinValueValidator(Decimal("0.01"))]
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["user", "category"], name="uniq_budget_user_category"
            )
        ]

    def __str__(self):
        return f"{self.category.name} · ₹{self.limit}"


class Share(models.Model):
    """One friend's part of a split expense (Day 14 Level 2)."""
    expense = models.ForeignKey(Expense, on_delete=models.CASCADE)
    friend = models.ForeignKey(Friend, on_delete=models.CASCADE)
    amount = models.DecimalField(
        max_digits=10, decimal_places=2, validators=[MinValueValidator(Decimal("0"))]
    )

    def __str__(self):
        return f"{self.friend.name} · ₹{self.amount}"
