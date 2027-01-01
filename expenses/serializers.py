"""Day 21 — DRF serializers: Python objects <-> JSON, with validation.

ModelSerializer builds the fields, types and validation from the model
(the same idea as Day 19's ModelForm, but for JSON instead of HTML forms).
Fields are always listed explicitly — never ``fields = "__all__"``, because
that would expose every model field (see Day 21 Step 3: password hashes).
"""

from django.utils import timezone
from rest_framework import serializers

from .models import Budget, Category, Expense, Income


def _check_not_future(attrs, instance):
    """Object-level rule (Day 21 Level 3): the date cannot be in the future."""
    day = attrs.get("date") or getattr(instance, "date", None)
    if day and day > timezone.localdate():
        raise serializers.ValidationError("Future date pettakudadu")
    return attrs


class ExpenseSerializer(serializers.ModelSerializer):
    # declared so OUR validate_amount message is the one the client sees
    amount = serializers.DecimalField(max_digits=10, decimal_places=2)
    # Level 2 — readable output: tag names instead of ids, plus the username
    tags = serializers.SlugRelatedField(slug_field="name", many=True, read_only=True)
    username = serializers.CharField(source="user.username", read_only=True)
    # Level 3 — a computed field, not a column
    is_big = serializers.SerializerMethodField()

    class Meta:
        model = Expense
        fields = ["id", "amount", "category", "date", "note", "tags", "username", "is_big", "client_id"]
        read_only_fields = ["id"]

    def validate_amount(self, value):
        """Field-level rule — the API twin of Day 19's clean_amount."""
        if value <= 0:
            raise serializers.ValidationError("Amount positive ga undali")
        return value

    def validate(self, attrs):
        """Object-level rule — future dates are rejected (400)."""
        return _check_not_future(attrs, self.instance)

    def get_is_big(self, obj):
        """Level 3 — true when the amount is 1000 or more."""
        return obj.amount >= 1000


class IncomeSerializer(serializers.ModelSerializer):
    """Level 1 — the income API, same rules as expenses."""

    amount = serializers.DecimalField(max_digits=10, decimal_places=2)
    username = serializers.CharField(source="user.username", read_only=True)

    class Meta:
        model = Income
        fields = ["id", "amount", "source", "date", "username", "client_id"]
        read_only_fields = ["id"]

    def validate_amount(self, value):
        if value <= 0:
            raise serializers.ValidationError("Amount positive ga undali")
        return value

    def validate(self, attrs):
        return _check_not_future(attrs, self.instance)


class CategorySerializer(serializers.ModelSerializer):
    """Day 22 Level 2 — categories are shared by everyone, so they are read only."""

    class Meta:
        model = Category
        fields = ["id", "name", "icon", "color"]


class BudgetSerializer(serializers.ModelSerializer):
    """Day 22 Level 2 — my budgets, full CRUD. The category is sent by name."""

    category = serializers.SlugRelatedField(
        slug_field="name", queryset=Category.objects.filter(is_active=True)
    )
    limit = serializers.DecimalField(max_digits=10, decimal_places=2)

    class Meta:
        model = Budget
        fields = ["id", "category", "limit"]
        read_only_fields = ["id"]

    def validate_limit(self, value):
        if value <= 0:
            raise serializers.ValidationError("Limit positive ga undali")
        return value
