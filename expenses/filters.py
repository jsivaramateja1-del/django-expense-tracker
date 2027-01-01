"""Day 24 — django-filter FilterSet for the expense API.

filterset_fields covers the simple lookups; this class adds the two custom
range filters (date_from / date_to) on top of them.
"""

import django_filters

from .models import Expense


class ExpenseFilter(django_filters.FilterSet):
    date_from = django_filters.DateFilter(field_name="date", lookup_expr="gte")
    date_to = django_filters.DateFilter(field_name="date", lookup_expr="lte")

    class Meta:
        model = Expense
        fields = {
            "category": ["exact"],
            "date": ["exact", "month", "year"],
            "amount": ["gte", "lte"],
        }
