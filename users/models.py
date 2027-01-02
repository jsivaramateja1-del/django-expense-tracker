from decimal import Decimal

from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):
    """Custom user model (Day 15).

    Inherits every default field (username, password, email, is_staff ...)
    and adds what a student expense app needs.
    """
    phone = models.CharField(max_length=15, blank=True)
    # Day 15 Level 2 — profile fields
    monthly_salary = models.DecimalField(
        max_digits=10, decimal_places=2, null=True, blank=True
    )
    currency = models.CharField(max_length=5, default="INR")
    # Day 26 Level 3 — the user's own timezone (a zoneinfo key)
    timezone = models.CharField(max_length=40, default="Asia/Kolkata")
