"""Day 19 — ModelForms with server-side validation."""
from datetime import date
from decimal import Decimal

from django import forms
from django.utils import timezone

from .models import Budget, Category, Expense, Friend, Income


class ExpenseForm(forms.ModelForm):
    class Meta:
        model = Expense
        fields = ["amount", "category", "date", "note", "tags"]
        widgets = {
            "date": forms.DateInput(attrs={"type": "date"}),
            "amount": forms.NumberInput(attrs={"min": "1", "step": "0.01"}),
        }

    def clean_amount(self):
        amount = self.cleaned_data["amount"]
        if amount <= 0:
            raise forms.ValidationError("Amount positive ga undali")
        return amount

    def clean(self):
        """Day 19 Level 3 — no future dates."""
        cleaned = super().clean()
        d = cleaned.get("date")
        if d and d > timezone.localdate():
            self.add_error("date", "Future date ki expense pettalem")
        return cleaned


class IncomeForm(forms.ModelForm):
    class Meta:
        model = Income
        fields = ["amount", "source", "date"]
        widgets = {
            "date": forms.DateInput(attrs={"type": "date"}),
            "amount": forms.NumberInput(attrs={"min": "1", "step": "0.01"}),
        }

    def clean_amount(self):
        amount = self.cleaned_data["amount"]
        if amount <= 0:
            raise forms.ValidationError("Amount positive ga undali")
        return amount

    def clean(self):
        cleaned = super().clean()
        d = cleaned.get("date")
        if d and d > timezone.localdate():
            self.add_error("date", "Future date ki income pettalem")
        return cleaned


class BudgetForm(forms.ModelForm):
    class Meta:
        model = Budget
        fields = ["category", "limit"]
        widgets = {"limit": forms.NumberInput(attrs={"min": "1", "step": "0.01"})}

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.user = user
        self.fields["category"].queryset = Category.objects.filter(is_active=True)

    def clean(self):
        """Day 19 Level 3 — one budget per category per user."""
        cleaned = super().clean()
        category = cleaned.get("category")
        if self.user and category:
            qs = Budget.objects.filter(user=self.user, category=category)
            if self.instance.pk:
                qs = qs.exclude(pk=self.instance.pk)
            if qs.exists():
                self.add_error("category", "Ee category ki budget already undi")
        return cleaned


class SplitBillForm(forms.Form):
    """Day 19 Level 3 — split a bill between friends (uses split_expense)."""
    amount = forms.DecimalField(max_digits=10, decimal_places=2, min_value=Decimal("0.01"))
    category = forms.CharField(max_length=50)
    date = forms.DateField(widget=forms.DateInput(attrs={"type": "date"}))
    friends = forms.ModelMultipleChoiceField(
        queryset=Friend.objects.none(),
        widget=forms.CheckboxSelectMultiple,
        required=True,
    )

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        if user is not None:
            self.fields["friends"].queryset = Friend.objects.filter(user=user)

    def clean_date(self):
        d = self.cleaned_data["date"]
        if d > timezone.localdate():
            raise forms.ValidationError("Future date ki split pettalem")
        return d


class FriendForm(forms.ModelForm):
    """Add or edit one of my friends."""

    class Meta:
        model = Friend
        fields = ["name", "phone"]
        widgets = {
            "name": forms.TextInput(attrs={"placeholder": "Friend's name", "maxlength": 50}),
            "phone": forms.TextInput(attrs={"placeholder": "Phone (optional)", "maxlength": 15}),
        }

    def clean_name(self):
        name = (self.cleaned_data.get("name") or "").strip()
        if not name:
            raise forms.ValidationError("Name kavali")
        return name
