from datetime import timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.test import TestCase
from django.utils import timezone

from .forms import BudgetForm, ExpenseForm, IncomeForm, SplitBillForm
from .models import Budget, Category, Expense, Friend, Income, Share
from .services import grant_owner_permissions, split_expense
from .views import inr, user_totals

User = get_user_model()


class AccessControlTests(TestCase):
    """One user must never see, edit or delete another user's records."""

    def setUp(self):
        self.alice = User.objects.create_user("alice", password="AlicePass@123")
        self.bob = User.objects.create_user("bob", password="BobPass@123")
        self.expense = Expense.objects.create(
            user=self.alice, amount=100, category="Food", date=timezone.localdate()
        )
        self.income = Income.objects.create(
            user=self.alice, amount=500, source="salary", date=timezone.localdate()
        )
        self.client.force_login(self.bob)

    def test_other_users_expense_pages_are_404(self):
        for url in (
            "/expenses/%d/" % self.expense.pk,
            "/expenses/%d/edit/" % self.expense.pk,
            "/expenses/income/%d/" % self.income.pk,
            "/expenses/income/%d/edit/" % self.income.pk,
        ):
            self.assertEqual(self.client.get(url).status_code, 404, url)

    def test_other_users_delete_is_blocked(self):
        self.assertEqual(self.client.get("/expenses/%d/delete/" % self.expense.pk).status_code, 403)
        self.assertEqual(self.client.post("/expenses/%d/delete/" % self.expense.pk).status_code, 403)
        self.assertTrue(Expense.objects.filter(pk=self.expense.pk).exists())

    def test_list_and_totals_only_show_own_data(self):
        response = self.client.get("/expenses/")
        self.assertNotContains(response, "₹100.00")
        self.assertEqual(user_totals(self.bob)["total_expense"], Decimal("0"))

    def test_api_only_returns_own_data(self):
        response = self.client.get("/expenses/api/summary/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["total_expense"], 0)
        self.assertEqual(response.json()["user"], "bob")

    def test_anonymous_is_redirected(self):
        self.client.logout()
        for url in ("/expenses/", "/expenses/add/", "/expenses/report/", "/expenses/api/summary/"):
            response = self.client.get(url)
            self.assertIn(response.status_code, (302, 401, 403), url)

    def test_anonymous_api_hello_needs_login(self):
        self.client.logout()
        self.assertEqual(self.client.get("/expenses/api/hello/").status_code, 302)

    def test_owner_can_delete_own_record_after_grant(self):
        alice = self.client
        alice.force_login(self.alice)
        grant_owner_permissions(self.alice)
        self.alice = User.objects.get(pk=self.alice.pk)
        alice.force_login(self.alice)
        self.assertEqual(alice.get("/expenses/%d/delete/" % self.expense.pk).status_code, 200)
        response = alice.post("/expenses/%d/delete/" % self.expense.pk)
        self.assertEqual(response.status_code, 302)
        self.assertFalse(Expense.objects.filter(pk=self.expense.pk).exists())

    def test_normal_user_without_permission_gets_403(self):
        """The permission gate is still there: it is granted, not removed."""
        self.assertFalse(self.bob.has_perm("expenses.delete_expense"))
        self.assertEqual(self.client.get("/expenses/%d/delete/" % self.expense.pk).status_code, 403)

    def test_edit_does_not_change_owner(self):
        alice = self.client
        alice.force_login(self.alice)
        alice.post("/expenses/%d/edit/" % self.expense.pk,
                   {"amount": "55", "category": "Food", "date": timezone.localdate().isoformat(),
                    "note": "x"})
        self.expense.refresh_from_db()
        self.assertEqual(self.expense.amount, Decimal("55"))
        self.assertEqual(self.expense.user_id, self.alice.pk)

    def test_export_needs_the_permission(self):
        self.client.force_login(self.alice)
        self.assertEqual(self.client.get("/expenses/report/export/").status_code, 403)


class CalculationTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user("calc", password="CalcPass@123")

    def test_inr_formatting(self):
        self.assertEqual(inr(Decimal("1234567.5")), "₹12,34,567.50")
        self.assertEqual(inr(Decimal("0")), "₹0.00")
        self.assertEqual(inr(Decimal("-250")), "-₹250.00")
        self.assertEqual(inr(Decimal("999.99"), 0), "₹999")

    def test_user_totals(self):
        Expense.objects.create(user=self.user, amount=100, category="Food", date=timezone.localdate())
        Expense.objects.create(user=self.user, amount=50, category="Travel", date=timezone.localdate())
        Income.objects.create(user=self.user, amount=1000, source="salary", date=timezone.localdate())
        totals = user_totals(self.user)
        self.assertEqual(totals["total_expense"], Decimal("150"))
        self.assertEqual(totals["total_income"], Decimal("1000"))
        self.assertEqual(totals["balance"], Decimal("850"))

    def test_split_shares_add_up(self):
        friends = [Friend.objects.create(user=self.user, name="F%d" % i) for i in range(2)]
        expense, shares = split_expense(self.user, Decimal("100"), "Food", timezone.localdate(), friends)
        self.assertEqual(expense.amount, Decimal("100.00"))
        self.assertEqual(len(shares), 2)
        total = sum(s.amount for s in shares) + (expense.amount - sum(s.amount for s in shares))
        self.assertEqual(total, Decimal("100.00"))
        self.assertEqual(shares[0].amount, Decimal("33.33"))
        self.assertEqual(shares[1].amount, Decimal("33.34"))

    def test_split_rejects_future_date(self):
        form = SplitBillForm({"amount": "10", "category": "Food",
                              "date": (timezone.localdate() + timedelta(days=1)).isoformat()},
                             user=self.user)
        self.assertFalse(form.is_valid())
        self.assertIn("date", form.errors)

    def test_report_numbers_for_the_month(self):
        Expense.objects.create(user=self.user, amount=200, category="Food", date=timezone.localdate())
        Income.objects.create(user=self.user, amount=800, source="salary", date=timezone.localdate())
        response = self.client.get("/expenses/report/") if self.client.login(username="calc", password="CalcPass@123") else None
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["expense_total_str"], "₹200.00")
        self.assertEqual(response.context["income_total_str"], "₹800.00")
        self.assertEqual(response.context["balance_str"], "₹600.00")


class ValidationTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user("val", password="ValPass@123")
        self.food, _ = Category.objects.get_or_create(name="Food", defaults={"icon": "F", "color": "#fff"})

    def test_expense_form_rejects_zero_negative_and_future(self):
        for amount in ("0", "-5"):
            form = ExpenseForm({"amount": amount, "category": "Food",
                                "date": timezone.localdate().isoformat()})
            self.assertFalse(form.is_valid(), amount)
        form = ExpenseForm({"amount": "5", "category": "Food",
                            "date": (timezone.localdate() + timedelta(days=1)).isoformat()})
        self.assertFalse(form.is_valid())

    def test_income_form_rejects_negative(self):
        form = IncomeForm({"amount": "-1", "source": "salary", "date": timezone.localdate().isoformat()})
        self.assertFalse(form.is_valid())

    def test_duplicate_budget_is_blocked_by_the_form(self):
        Budget.objects.create(user=self.user, category=self.food, limit=Decimal("100"))
        form = BudgetForm({"category": self.food.pk, "limit": "200"}, user=self.user)
        self.assertFalse(form.is_valid())

    def test_duplicate_budget_is_blocked_by_the_database(self):
        Budget.objects.create(user=self.user, category=self.food, limit=Decimal("100"))
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Budget.objects.create(user=self.user, category=self.food, limit=Decimal("200"))

    def test_model_validators(self):
        expense = Expense(user=self.user, amount=Decimal("-1"), category="Food", date=timezone.localdate())
        with self.assertRaises(ValidationError):
            expense.full_clean()
        budget = Budget(user=self.user, category=self.food, limit=Decimal("0"))
        with self.assertRaises(ValidationError):
            budget.full_clean()


class CsvExportTests(TestCase):
    def test_formula_cells_are_escaped(self):
        user = User.objects.create_user("csv", password="CsvPass@123")
        user.user_permissions.add(Permission.objects.get(codename="can_export_report"))
        Expense.objects.create(user=user, amount=10, category="Food",
                               date=timezone.localdate(), note="=cmd|calc")
        self.client.force_login(user)
        response = self.client.get("/expenses/report/export/")
        body = b"".join(response.streaming_content) if response.streaming else response.content
        self.assertIn("'=cmd|calc", body.decode())
        self.assertNotIn(",=cmd|calc", body.decode())


class SignupStarterTests(TestCase):
    def test_signup_creates_starter_pack_and_delete_permissions(self):
        response = self.client.post("/accounts/signup/", {
            "username": "newbie", "email": "n@example.com", "phone": "",
            "password1": "StrongPass@123", "password2": "StrongPass@123",
        })
        self.assertEqual(response.status_code, 302)
        user = User.objects.get(username="newbie")
        self.assertTrue(Income.objects.filter(user=user).exists())
        self.assertTrue(Expense.objects.filter(user=user).exists())
        self.assertTrue(user.has_perm("expenses.delete_expense"))
        self.assertTrue(user.has_perm("expenses.delete_income"))
