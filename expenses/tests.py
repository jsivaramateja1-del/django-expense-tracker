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
        # starter categories and permissions, but no ₹0 "Welcome" rows
        self.assertFalse(Income.objects.filter(user=user).exists())
        self.assertFalse(Expense.objects.filter(user=user).exists())
        self.assertTrue(Category.objects.filter(name="Food").exists())
        self.assertTrue(user.has_perm("expenses.delete_expense"))
        self.assertTrue(user.has_perm("expenses.delete_income"))


class RateLimitTests(TestCase):
    """Failed logins are limited per username+IP and per IP; signup allows a class on one Wi-Fi."""

    def setUp(self):
        from django.core.cache import cache
        cache.clear()
        self.user = User.objects.create_user("limuser", password="LimPass@123")

    def tearDown(self):
        from django.core.cache import cache
        cache.clear()

    def _fail(self, username, ip="10.0.0.1", password="wrong"):
        return self.client.post(
            "/accounts/login/", {"username": username, "password": password},
            REMOTE_ADDR=ip).status_code

    def _login(self, username, ip="10.0.0.1"):
        return self.client.post(
            "/accounts/login/", {"username": username, "password": "LimPass@123"},
            REMOTE_ADDR=ip).status_code

    def test_failed_logins_are_limited_per_username_and_ip(self):
        codes = [self._fail("victim") for _ in range(6)]
        self.assertEqual(codes[:5], [200] * 5)
        self.assertEqual(codes[5], 429)

    def test_another_username_from_the_same_ip_still_works(self):
        for _ in range(5):
            self._fail("victim")
        self.assertEqual(self._fail("other"), 200)

    def test_another_ip_for_the_same_username_still_works(self):
        for _ in range(5):
            self._fail("victim", ip="10.0.0.1")
        self.assertEqual(self._fail("victim", ip="10.0.0.2"), 200)

    def test_ip_wide_limit_is_higher_and_blocks_after_it(self):
        codes = [self._fail("user%d" % i) for i in range(26)]
        self.assertEqual(codes[:25], [200] * 25)
        self.assertEqual(codes[25], 429)

    def test_successful_login_clears_the_username_counter_only(self):
        from django.core.cache import cache
        for _ in range(4):
            self._fail("limuser")
        self.assertEqual(self._login("limuser"), 302)
        # the username+IP counter is cleared: four more failures are allowed
        self.assertEqual([self._fail("limuser") for _ in range(4)], [200] * 4)
        # the IP-wide counter was not reset by the good login
        self.assertEqual(cache.get("ratelimit:login:ip:10.0.0.1"), 8)

    def test_successful_login_does_not_reset_the_ip_wide_limit(self):
        for i in range(24):
            self._fail("user%d" % i)
        self.assertEqual(self._login("limuser"), 302)          # success
        self.assertEqual(self._fail("someone"), 200)           # 25th failure allowed
        self.assertEqual(self._fail("someone"), 429)           # 26th blocked

    def test_admin_login_uses_the_same_limits(self):
        codes = [self.client.post("/admin/login/",
                                  {"username": "admin", "password": "x"},
                                  REMOTE_ADDR="10.0.0.9").status_code for _ in range(6)]
        self.assertEqual(codes[5], 429)

    def test_signup_allows_a_class_on_one_wifi(self):
        codes = [self.client.post("/accounts/signup/",
                                  {"username": "", "password1": "x", "password2": "y"},
                                  REMOTE_ADDR="10.0.0.5").status_code for _ in range(10)]
        self.assertEqual(codes, [200] * 10)                    # 10 students, one IP

    def test_signup_is_limited_after_thirty_per_hour(self):
        codes = [self.client.post("/accounts/signup/",
                                  {"username": "", "password1": "x", "password2": "y"},
                                  REMOTE_ADDR="10.0.0.6").status_code for _ in range(31)]
        self.assertEqual(codes[:30], [200] * 30)
        self.assertEqual(codes[30], 429)

    def test_password_reset_is_limited(self):
        codes = [self.client.post("/accounts/password_reset/", {"email": "x@example.com"},
                                  REMOTE_ADDR="10.0.0.7").status_code for _ in range(11)]
        self.assertEqual(codes[:10], [302] * 10)
        self.assertEqual(codes[10], 429)

    def test_spoofed_forwarded_for_header_does_not_reset_the_counter(self):
        for i in range(5):
            self.client.post("/accounts/login/",
                             {"username": "victim", "password": "x"},
                             REMOTE_ADDR="10.0.0.1",
                             HTTP_X_FORWARDED_FOR="1.2.3.%d" % i)
        response = self.client.post("/accounts/login/",
                                    {"username": "victim", "password": "x"},
                                    REMOTE_ADDR="10.0.0.1",
                                    HTTP_X_FORWARDED_FOR="9.9.9.9")
        self.assertEqual(response.status_code, 429)

    def test_429_page_is_friendly(self):
        for _ in range(5):
            self._fail("victim")
        response = self.client.post("/accounts/login/",
                                    {"username": "victim", "password": "x"},
                                    REMOTE_ADDR="10.0.0.1")
        self.assertEqual(response.status_code, 429)
        self.assertContains(response, "too many attempts", status_code=429)
        self.assertEqual(response["Retry-After"], "900")


class PaginationTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user("pager", password="PagerPass@123")
        for i in range(15):
            Expense.objects.create(user=self.user, amount=10, category="Food",
                                   date=timezone.localdate(), note="p%02d" % i)
        self.client.force_login(self.user)

    def test_first_page_has_ten_and_second_page_five(self):
        r1 = self.client.get("/expenses/")
        r2 = self.client.get("/expenses/?page=2")
        self.assertEqual(len(r1.context["expenses"]), 10)
        self.assertEqual(len(r2.context["expenses"]), 5)
        self.assertEqual(r1.context["page_obj"].paginator.num_pages, 2)

    def test_totals_do_not_change_with_the_page(self):
        r1 = self.client.get("/expenses/")
        r2 = self.client.get("/expenses/?page=2")
        for key in ("total_str", "balance_str", "income_total_str", "spent_str"):
            self.assertEqual(r1.context[key], r2.context[key], key)
        self.assertEqual(r1.context["total_count"], 15)

    def test_filter_is_kept_in_the_page_links(self):
        response = self.client.get("/expenses/?category=Food&page=2")
        self.assertEqual(response.context["page_query"], "category=Food")
        self.assertContains(response, "category=Food&amp;page=1")

    def test_page_out_of_range_is_not_an_error(self):
        self.assertEqual(self.client.get("/expenses/?page=99").status_code, 200)
        self.assertEqual(self.client.get("/expenses/?page=abc").status_code, 200)


class MonthBoundaryTests(TestCase):
    """Month and year boundaries use Asia/Kolkata local dates."""

    def setUp(self):
        self.user = User.objects.create_user("boundary", password="BoundPass@123")
        self.client.force_login(self.user)
        self.dec31 = Expense.objects.create(user=self.user, amount=100, category="Food", date="2026-12-31")
        self.jan1 = Expense.objects.create(user=self.user, amount=40, category="Food", date="2027-01-01")

    def test_new_year_day_only_counts_january(self):
        from unittest import mock
        from datetime import date as _date
        with mock.patch("expenses.views.timezone.localdate", return_value=_date(2027, 1, 1)):
            response = self.client.get("/expenses/report/")
        self.assertEqual(response.context["expense_total_str"], "₹40.00")

    def test_last_day_of_the_year_counts_december(self):
        from unittest import mock
        from datetime import date as _date
        with mock.patch("expenses.views.timezone.localdate", return_value=_date(2026, 12, 31)):
            response = self.client.get("/expenses/report/")
        self.assertEqual(response.context["expense_total_str"], "₹100.00")

    def test_list_month_filter_follows_the_local_date(self):
        from unittest import mock
        from datetime import date as _date
        with mock.patch("expenses.views.timezone.localdate", return_value=_date(2027, 1, 1)):
            response = self.client.get("/expenses/?month=this")
        self.assertEqual(response.context["shown_count"], 1)

    def test_budget_alert_percentage(self):
        cat, _ = Category.objects.get_or_create(name="Food", defaults={"icon": "F", "color": "#fff"})
        Budget.objects.create(user=self.user, category=cat, limit=Decimal("50"))
        from unittest import mock
        from datetime import date as _date
        with mock.patch("expenses.views.timezone.localdate", return_value=_date(2027, 1, 1)):
            response = self.client.get("/expenses/report/")
        alert = response.context["alerts"][0]
        self.assertEqual(alert["pct"], 80)
        self.assertTrue(alert["warn"])
        self.assertFalse(alert["over"])


class IsolationExtraTests(TestCase):
    """Friends, shares, budgets and admin access stay inside the owner."""

    def setUp(self):
        self.alice = User.objects.create_user("alice2", password="AlicePass@123")
        self.bob = User.objects.create_user("bob2", password="BobPass@123")
        self.friend_a = Friend.objects.create(user=self.alice, name="Alice friend")
        self.cat, _ = Category.objects.get_or_create(name="Food", defaults={"icon": "F", "color": "#fff"})
        Budget.objects.create(user=self.alice, category=self.cat, limit=Decimal("100"))
        self.client.force_login(self.bob)

    def test_split_with_another_users_friend_is_rejected(self):
        form = SplitBillForm({"amount": "100", "category": "Food",
                              "date": timezone.localdate().isoformat(),
                              "friends": [self.friend_a.pk]}, user=self.bob)
        self.assertFalse(form.is_valid())
        self.assertIn("friends", form.errors)

    def test_split_post_with_another_users_friend_creates_nothing(self):
        Share.objects.all().delete()
        response = self.client.post("/expenses/split/", {
            "amount": "100", "category": "Food", "date": timezone.localdate().isoformat(),
            "friends": [self.friend_a.pk]})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(Share.objects.count(), 0)

    def test_budgets_page_only_lists_own_budgets(self):
        response = self.client.get("/expenses/budgets/")
        self.assertEqual(len(response.context["budgets"]), 0)

    def test_normal_user_cannot_open_admin(self):
        response = self.client.get("/admin/")
        self.assertEqual(response.status_code, 302)
        self.assertIn("/admin/login/", response["Location"])


class StaticAssetTests(TestCase):
    """No third-party CDN links: Bootstrap and the fonts are served locally."""

    def test_login_page_has_no_cdn_links(self):
        html = self.client.get("/accounts/login/").content.decode()
        self.assertNotIn("fonts.googleapis", html)
        self.assertNotIn("jsdelivr", html)
        self.assertIn("/static/fonts/fonts", html)
        self.assertIn("/static/vendor/bootstrap.min", html)

    def test_font_and_bootstrap_files_exist(self):
        from django.contrib.staticfiles import finders
        self.assertIsNotNone(finders.find("fonts/fonts.css"))
        self.assertIsNotNone(finders.find("vendor/bootstrap.min.css"))


class BudgetDrivenHomeTests(TestCase):
    """Home totals, mood, safe-to-spend and bars come from the user's Budget rows."""

    def setUp(self):
        self.user = User.objects.create_user("budgetuser", password="BudPass@123")
        self.client.force_login(self.user)
        self.food, _ = Category.objects.get_or_create(
            name="Food", defaults={"icon": "🍔", "color": "#ff6b4a"})
        self.travel, _ = Category.objects.get_or_create(
            name="Travel", defaults={"icon": "✈️", "color": "#7ec8ff"})

    def _home(self):
        return self.client.get("/expenses/").context

    def test_no_budgets_is_handled(self):
        Expense.objects.create(user=self.user, amount=100, category="Food", date=timezone.localdate())
        ctx = self._home()
        self.assertFalse(ctx["has_budget"])
        self.assertEqual(ctx["safe_str"], "—")
        self.assertEqual(ctx["left_str"], "—")
        self.assertEqual(ctx["rows"], [])
        self.assertEqual(ctx["month_pct"], 0)
        self.assertEqual(ctx["note_kind"], "none")
        # the "where it went" cards still show what was spent
        self.assertEqual(ctx["cats"][0]["name"], "Food")
        self.assertEqual(ctx["cats"][0]["amount"], "₹100.00")

    def test_totals_use_the_users_budget_rows_not_the_old_constants(self):
        Budget.objects.create(user=self.user, category=self.food, limit=Decimal("1000"))
        Expense.objects.create(user=self.user, amount=250, category="Food", date=timezone.localdate())
        ctx = self._home()
        self.assertTrue(ctx["has_budget"])
        self.assertEqual(ctx["budget_total_str"], "₹1,000.00")
        self.assertEqual(ctx["left_str"], "₹750.00")
        self.assertEqual(ctx["rows"][0]["limit_str"], "₹1,000.00")
        self.assertEqual(ctx["rows"][0]["spent_str"], "₹250.00")
        self.assertEqual(ctx["rows"][0]["pct"], 25)

    def test_mood_follows_the_users_budget(self):
        Budget.objects.create(user=self.user, category=self.food, limit=Decimal("1000"))
        Expense.objects.create(user=self.user, amount=900, category="Food", date=timezone.localdate())
        self.assertEqual(self._home()["mood"], "shocked")
        Expense.objects.create(user=self.user, amount=200, category="Food", date=timezone.localdate())
        self.assertEqual(self._home()["mood"], "over")

    def test_custom_category_and_case_insensitive_matching(self):
        custom, _ = Category.objects.get_or_create(
            name="Chai & snacks", defaults={"icon": "☕", "color": "#ffb02e"})
        Budget.objects.create(user=self.user, category=custom, limit=Decimal("200"))
        Expense.objects.create(user=self.user, amount=50, category="chai & SNACKS",
                               date=timezone.localdate())
        ctx = self._home()
        self.assertEqual(ctx["rows"][0]["name"], "Chai & snacks")
        self.assertEqual(ctx["rows"][0]["spent_str"], "₹50.00")
        self.assertEqual(ctx["rows"][0]["pct"], 25)
        self.assertEqual(ctx["cats"][0]["icon"], "☕")

    def test_home_and_report_agree(self):
        Budget.objects.create(user=self.user, category=self.food, limit=Decimal("300"))
        Budget.objects.create(user=self.user, category=self.travel, limit=Decimal("200"))
        Expense.objects.create(user=self.user, amount=250, category="Food", date=timezone.localdate())
        Expense.objects.create(user=self.user, amount=50, category="travel", date=timezone.localdate())
        home = self._home()
        rep = self.client.get("/expenses/report/").context
        self.assertEqual(home["spent_str"], rep["expense_total_str"])
        home_rows = [(r["name"], r["spent_str"], r["limit_str"], r["pct"]) for r in home["rows"]]
        rep_rows = [(a["name"], a["spent_str"], a["limit_str"], a["pct_clamped"]) for a in rep["alerts"]]
        self.assertEqual(home_rows, rep_rows)
        self.assertEqual(rep_rows[0][3], 83)     # 250 / 300
        self.assertEqual(rep_rows[1][3], 25)     # 50 / 200 (case-insensitive match)


class SplitShareTests(TestCase):
    """A split bill counts only my share as my spending; the bill and shares stay visible."""

    def setUp(self):
        from django.contrib.auth.models import Permission
        self.user = User.objects.create_user("splituser", password="SplitPass@123")
        self.f1 = Friend.objects.create(user=self.user, name="Ravi")
        self.f2 = Friend.objects.create(user=self.user, name="Sita")
        self.client.force_login(self.user)
        self.expense, self.shares = split_expense(
            self.user, Decimal("100"), "Food", timezone.localdate(), [self.f1, self.f2])

    def test_my_share_is_the_rest_of_the_bill(self):
        self.assertEqual(self.expense.amount, Decimal("100.00"))
        self.assertEqual(sum(s.amount for s in self.shares), Decimal("66.67"))
        row = Expense.objects.get(pk=self.expense.pk)
        from expenses.services import with_my_share
        row = with_my_share(Expense.objects.filter(pk=self.expense.pk)).get()
        self.assertEqual(row.friends_total, Decimal("66.67"))
        self.assertEqual(row.my_share, Decimal("33.33"))

    def test_home_totals_count_only_my_share(self):
        ctx = self.client.get("/expenses/").context
        self.assertEqual(ctx["spent_str"], "₹33.33")

    def test_report_and_api_count_only_my_share(self):
        self.assertEqual(self.client.get("/expenses/report/").context["expense_total_str"], "₹33.33")
        api = self.client.get("/expenses/api/summary/").json()
        self.assertEqual(Decimal(str(api["total_expense"])), Decimal("33.33"))
        self.assertEqual(api["count"], 1)

    def test_category_page_counts_only_my_share(self):
        response = self.client.get("/expenses/category/Food/")
        self.assertEqual(response.context["total_str"], "₹33.33")

    def test_non_split_expense_counts_in_full(self):
        Expense.objects.create(user=self.user, amount=Decimal("20"), category="Travel",
                               date=timezone.localdate())
        self.assertEqual(self.client.get("/expenses/").context["spent_str"], "₹53.33")

    def test_detail_shows_bill_my_share_and_friends(self):
        html = self.client.get("/expenses/%d/" % self.expense.pk).content.decode()
        self.assertIn("₹100.00", html)       # full bill
        self.assertIn("₹33.33", html)        # my share
        self.assertIn("Ravi", html)
        self.assertIn("Sita", html)
        self.assertIn("₹33.34", html)        # the second friend's share

    def test_list_row_marks_a_split_expense(self):
        html = self.client.get("/expenses/").content.decode()
        self.assertIn("my share ₹33.33", html)

    def test_export_has_my_share_and_the_bill(self):
        from django.contrib.auth.models import Permission
        self.user.user_permissions.add(Permission.objects.get(codename="can_export_report"))
        user = User.objects.get(pk=self.user.pk)
        self.client.force_login(user)
        response = self.client.get("/expenses/report/export/")
        body = b"".join(response.streaming_content) if response.streaming else response.content
        lines = body.decode().splitlines()
        self.assertEqual(lines[0], "date,category,note,amount,bill_total,friends_share")
        self.assertIn("33.33,100.00,66.67", lines[1])


class SeedCommandTests(TestCase):
    """seed: no fixed password, env var or generated, refuses when DEBUG is off."""

    def _run(self, **env):
        import os
        from io import StringIO
        from unittest import mock
        from django.core.management import call_command
        out = StringIO()
        with mock.patch.dict(os.environ, env, clear=False):
            call_command("seed", stdout=out)
        return out.getvalue()

    def test_seed_refuses_when_debug_is_off(self):
        from django.core.management.base import CommandError
        from django.test import override_settings
        with override_settings(DEBUG=False):
            with self.assertRaises(CommandError):
                self._run()
        self.assertFalse(User.objects.filter(username="teja").exists())

    def test_seed_generates_a_password_instead_of_the_old_fixed_one(self):
        from django.test import override_settings
        with override_settings(DEBUG=True):
            out = self._run(DJANGO_SEED_PASSWORD="")
        user = User.objects.get(username="teja")
        self.assertFalse(user.check_password("pass12345"))
        self.assertIn("Generated a local password", out)
        # the printed password is the one that works
        printed = out.split("(shown once): ")[1].strip().splitlines()[0]
        self.assertTrue(user.check_password(printed))

    def test_seed_takes_the_password_from_the_environment(self):
        from django.test import override_settings
        with override_settings(DEBUG=True):
            out = self._run(DJANGO_SEED_PASSWORD="SeedEnvPass@123")
        user = User.objects.get(username="teja")
        self.assertTrue(user.check_password("SeedEnvPass@123"))
        self.assertNotIn("SeedEnvPass@123", out)      # the value is never echoed
        self.assertIn("DJANGO_SEED_PASSWORD", out)

    def test_seed_creates_sample_data(self):
        from django.test import override_settings
        with override_settings(DEBUG=True):
            self._run(DJANGO_SEED_PASSWORD="SeedEnvPass@123")
        self.assertTrue(Expense.objects.filter(user__username="teja").exists())
        self.assertTrue(Income.objects.filter(user__username="teja").exists())
        self.assertTrue(Budget.objects.filter(user__username="teja").exists())


class StarterDataTests(TestCase):
    """New accounts start empty; existing ₹0 rows are left alone."""

    def test_give_starter_pack_creates_no_rows_for_the_new_user(self):
        from expenses.services import give_starter_pack
        user = User.objects.create_user("fresh", password="FreshPass@123")
        give_starter_pack(user)
        self.assertEqual(Expense.objects.filter(user=user).count(), 0)
        self.assertEqual(Income.objects.filter(user=user).count(), 0)
        self.assertTrue(Category.objects.filter(name__in=["Food", "Travel", "Bills"]).count() >= 1)

    def test_existing_welcome_rows_are_not_deleted(self):
        from expenses.services import give_starter_pack
        user = User.objects.create_user("old", password="OldPass@123")
        old_exp = Expense.objects.create(user=user, amount=0, category="Welcome",
                                         date="2026-01-01", note="First entry")
        old_inc = Income.objects.create(user=user, amount=0, source="other", date="2026-01-01")
        give_starter_pack(user)
        self.assertTrue(Expense.objects.filter(pk=old_exp.pk).exists())
        self.assertTrue(Income.objects.filter(pk=old_inc.pk).exists())

    def test_new_signup_sees_an_empty_home_page(self):
        response = self.client.post("/accounts/signup/", {
            "username": "emptyhome", "email": "e@example.com", "phone": "",
            "password1": "StrongPass@123", "password2": "StrongPass@123",
        })
        self.assertEqual(response.status_code, 302)
        page = self.client.get("/expenses/")
        self.assertEqual(page.context["spent_str"], "₹0.00")
        self.assertEqual(page.context["shown_count"], 0)
        self.assertContains(page, "Inka em karchu kaale")


class UndoDeleteTests(TestCase):
    """The delete toast offers Undo, which puts the expense back."""

    def setUp(self):
        from expenses.services import grant_owner_permissions
        self.user = User.objects.create_user("undouser", password="UndoPass@123")
        grant_owner_permissions(self.user)
        self.user = User.objects.get(pk=self.user.pk)
        self.client.force_login(self.user)
        self.expense = Expense.objects.create(
            user=self.user, amount=Decimal("42.50"), category="Food",
            date=timezone.localdate(), note="undo me")

    def test_ajax_delete_offers_undo_and_undo_restores_the_expense(self):
        res = self.client.post("/expenses/%d/delete/" % self.expense.pk,
                               HTTP_X_REQUESTED_WITH="XMLHttpRequest")
        self.assertEqual(res.status_code, 200)
        self.assertTrue(res.json()["ok"])
        self.assertEqual(res.json()["undo_url"], "/expenses/undo-delete/")
        self.assertFalse(Expense.objects.filter(pk=self.expense.pk).exists())

        self.client.post("/expenses/undo-delete/")
        back = Expense.objects.get(user=self.user, note="undo me")
        self.assertEqual(back.amount, Decimal("42.50"))
        self.assertEqual(back.category, "Food")
        self.assertEqual(back.date, timezone.localdate())

    def test_normal_delete_shows_the_undo_toast(self):
        res = self.client.post("/expenses/%d/delete/" % self.expense.pk)
        self.assertEqual(res.status_code, 302)
        self.assertEqual(res["Location"], "/expenses/?undo=1")
        page = self.client.get("/expenses/?undo=1")
        self.assertTrue(page.context["undo_toast"])
        self.assertContains(page, "undo-delete")
        # Bootstrap hides .toast without .show
        self.assertContains(page, 'class="toast show" id="undoToast"')

    def test_undo_restores_tags_and_shares(self):
        from expenses.models import Tag
        friend = Friend.objects.create(user=self.user, name="Ravi")
        tag = Tag.objects.create(name="chai")
        self.expense.tags.add(tag)
        Share.objects.create(expense=self.expense, friend=friend, amount=Decimal("20.00"))
        self.client.post("/expenses/%d/delete/" % self.expense.pk)
        self.client.post("/expenses/undo-delete/")
        back = Expense.objects.get(user=self.user, note="undo me")
        self.assertIn(tag, back.tags.all())
        self.assertEqual(back.share_set.count(), 1)
        self.assertEqual(back.share_set.first().friend, friend)

    def test_undo_without_a_deleted_expense_does_nothing(self):
        res = self.client.post("/expenses/undo-delete/")
        self.assertEqual(res.status_code, 302)
        self.assertEqual(Expense.objects.filter(user=self.user).count(), 1)

    def test_undo_only_restores_for_the_same_user(self):
        other = User.objects.create_user("otheruser", password="OtherPass@123")
        self.client.post("/expenses/%d/delete/" % self.expense.pk)
        self.client.force_login(other)
        self.client.post("/expenses/undo-delete/")
        self.assertFalse(Expense.objects.filter(user=other).exists())


class DeleteScriptPlacementTests(TestCase):
    """The fetch-delete script must be in the page body, not inside <title>."""

    def test_delete_script_is_not_inside_the_title_tag(self):
        from expenses.services import grant_owner_permissions
        user = User.objects.create_user("titletest", password="TitlePass@123")
        grant_owner_permissions(user)
        user = User.objects.get(pk=user.pk)
        Expense.objects.create(user=user, amount=Decimal("5"), category="Food",
                               date=timezone.localdate(), note="x")
        self.client.force_login(user)
        html = self.client.get("/expenses/").content.decode()
        title = html[html.index("<title>"):html.index("</title>")]
        self.assertNotIn("data-delete-url", title)
        self.assertNotIn("<script", title)
        self.assertIn("data-delete-url", html)
        self.assertIn("undo-delete", html)


class FriendsPageTests(TestCase):
    """Friends: list, add, edit, delete — and only my own friends."""

    def setUp(self):
        self.me = User.objects.create_user("friendme", password="FriendPass@123")
        self.other = User.objects.create_user("friendother", password="OtherPass@123")
        self.mine = Friend.objects.create(user=self.me, name="Ravi", phone="9999999999")
        self.theirs = Friend.objects.create(user=self.other, name="Sita")
        self.client.force_login(self.me)

    def test_list_shows_only_my_friends(self):
        response = self.client.get("/expenses/friends/")
        self.assertEqual(response.status_code, 200)
        names = [f["name"] for f in response.context["friends"]]
        self.assertEqual(names, ["Ravi"])
        self.assertNotContains(response, "Sita")

    def test_add_friend(self):
        response = self.client.post("/expenses/friends/add/", {"name": "Kiran", "phone": "12345"})
        self.assertEqual(response.status_code, 302)
        self.assertTrue(Friend.objects.filter(user=self.me, name="Kiran").exists())

    def test_edit_my_friend(self):
        self.client.post("/expenses/friends/%d/edit/" % self.mine.pk, {"name": "Ravi Kumar", "phone": ""})
        self.mine.refresh_from_db()
        self.assertEqual(self.mine.name, "Ravi Kumar")

    def test_cannot_open_another_users_friend(self):
        for url in ("/expenses/friends/%d/edit/" % self.theirs.pk,
                    "/expenses/friends/%d/delete/" % self.theirs.pk):
            self.assertEqual(self.client.get(url).status_code, 404, url)
        self.client.post("/expenses/friends/%d/delete/" % self.theirs.pk)
        self.assertTrue(Friend.objects.filter(pk=self.theirs.pk).exists())

    def test_delete_confirm_warns_about_shares(self):
        Expense.objects.create(user=self.me, amount=Decimal("90"), category="Food",
                               date=timezone.localdate(), note="dinner")
        expense = Expense.objects.filter(user=self.me).first()
        Share.objects.create(expense=expense, friend=self.mine, amount=Decimal("30"))
        response = self.client.get("/expenses/friends/%d/delete/" % self.mine.pk)
        self.assertEqual(response.context["share_count"], 1)
        self.assertContains(response, "has 1 share")
        self.assertContains(response, "₹30.00")

    def test_delete_friend_removes_their_shares_but_keeps_the_expense(self):
        expense = Expense.objects.create(user=self.me, amount=Decimal("90"), category="Food",
                                         date=timezone.localdate(), note="dinner")
        Share.objects.create(expense=expense, friend=self.mine, amount=Decimal("30"))
        response = self.client.post("/expenses/friends/%d/delete/" % self.mine.pk)
        self.assertEqual(response.status_code, 302)
        self.assertFalse(Friend.objects.filter(pk=self.mine.pk).exists())
        self.assertTrue(Expense.objects.filter(pk=expense.pk).exists())
        self.assertEqual(Share.objects.filter(expense=expense).count(), 0)

    def test_friends_page_needs_login(self):
        self.client.logout()
        response = self.client.get("/expenses/friends/")
        self.assertEqual(response.status_code, 302)
        self.assertIn("/accounts/login/", response["Location"])


class SplitAddFriendLinkTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user("splitlink", password="SplitPass@123")
        self.client.force_login(self.user)

    def test_split_page_points_to_add_friend_when_there_are_none(self):
        response = self.client.get("/expenses/split/")
        self.assertFalse(response.context["has_friends"])
        self.assertContains(response, "/expenses/friends/add/")
        self.assertContains(response, "Add friend")

    def test_split_page_hides_the_prompt_when_a_friend_exists(self):
        Friend.objects.create(user=self.user, name="Ravi")
        response = self.client.get("/expenses/split/")
        self.assertTrue(response.context["has_friends"])
        self.assertNotContains(response, 'href="/expenses/friends/add/"')


class NavigationTests(TestCase):
    """The ☰ Menu drawer, the current-page highlight and the mobile bottom nav."""

    def setUp(self):
        from expenses.services import grant_owner_permissions
        self.user = User.objects.create_user("navuser", password="NavPass@123")
        grant_owner_permissions(self.user)
        self.user = User.objects.get(pk=self.user.pk)
        self.client.force_login(self.user)

    def test_header_has_the_menu_button_and_drawer_groups(self):
        html = self.client.get("/expenses/").content.decode()
        self.assertIn('id="peMenuBtn"', html)
        self.assertIn('aria-controls="peDrawer"', html)
        self.assertIn('id="peDrawer"', html)
        for label in ("Expenses", "Money", "Account"):
            self.assertIn(label, html)
        for href in ("/expenses/", "/expenses/add/", "/expenses/split/", "/expenses/friends/",
                     "/expenses/income/", "/expenses/income/add/", "/expenses/budgets/",
                     "/expenses/budgets/add/", "/expenses/report/"):
            self.assertIn('href="%s"' % href, html)

    def test_export_csv_link_only_with_the_permission(self):
        self.assertNotIn("/expenses/report/export/", self.client.get("/expenses/").content.decode())
        from django.contrib.auth.models import Permission
        self.user.user_permissions.add(Permission.objects.get(codename="can_export_report"))
        user = User.objects.get(pk=self.user.pk)
        self.client.force_login(user)
        self.assertIn("/expenses/report/export/", self.client.get("/expenses/").content.decode())

    def test_admin_link_only_for_staff(self):
        self.assertNotIn('href="/admin/"', self.client.get("/expenses/").content.decode())
        self.user.is_staff = True
        self.user.save()
        self.client.force_login(User.objects.get(pk=self.user.pk))
        self.assertIn('href="/admin/"', self.client.get("/expenses/").content.decode())

    def test_current_page_is_highlighted(self):
        html = self.client.get("/expenses/friends/").content.decode()
        self.assertIn('class="pe-row on" href="/expenses/friends/"', html)
        html = self.client.get("/expenses/income/").content.decode()
        self.assertIn('class="pe-row on" href="/expenses/income/"', html)
        html = self.client.get("/expenses/report/").content.decode()
        self.assertIn('class="pe-link on" href="/expenses/report/"', html)

    def test_bottom_nav_is_home_income_add_report(self):
        html = self.client.get("/expenses/").content.decode()
        start = html.index('<nav class="pe-bottom"')
        bottom = html[start:html.index("</nav>", start)]
        self.assertIn(">Home<", bottom)
        self.assertIn(">Income<", bottom)
        self.assertIn(">Add<", bottom)
        self.assertIn(">Report<", bottom)

    def test_brand_name_is_in_the_header_at_every_width(self):
        html = self.client.get("/expenses/").content.decode()
        self.assertIn('<span class="pe-bn">Paisal Eda?', html)
        # the old rule that hid the name on phones is gone
        self.assertNotIn(".pe-bn{display:none;}", html)

    def test_drawer_has_close_button_and_escape_handling(self):
        html = self.client.get("/expenses/").content.decode()
        self.assertIn('id="peDrawerClose"', html)
        self.assertIn('aria-modal="true"', html)
        self.assertIn('e.key === "Escape"', html)


class HeaderThemeToggleTests(TestCase):
    """Logo, 'Paisal Eda?', theme toggle and Menu in the header on every page."""

    def setUp(self):
        from expenses.services import grant_owner_permissions
        self.user = User.objects.create_user("hdruser", password="HdrPass@123")
        grant_owner_permissions(self.user)
        self.user = User.objects.get(pk=self.user.pk)

    def _header(self, url, login=True):
        if login:
            self.client.force_login(self.user)
        else:
            self.client.logout()
        return self.client.get(url).content.decode()

    def test_theme_toggle_is_in_the_header_before_menu(self):
        html = self._header("/expenses/")
        header = html[html.index('<header class="pe-hdr"'):html.index("</header>")]
        self.assertIn('id="peThemeBtn"', header)
        self.assertIn('id="peMenuBtn"', header)
        self.assertLess(header.index('id="peThemeBtn"'), header.index('id="peMenuBtn"'))
        self.assertIn('class="pe-mark"', header)
        self.assertIn("Paisal Eda?", header)
        self.assertIn('aria-label="Switch light or dark theme"', header)

    def test_only_one_theme_toggle_and_no_theme_row_in_the_drawer(self):
        html = self._header("/expenses/")
        self.assertEqual(html.count('id="peThemeBtn"'), 1)
        drawer = html[html.index('id="peDrawer"'):html.index("</aside>")]
        self.assertNotIn('id="peThemeBtn"', drawer)
        self.assertNotIn('data-i18n="navTheme"', drawer)

    def test_theme_toggle_on_login_signup_password_error_and_api_pages(self):
        for url in ("/accounts/login/", "/accounts/signup/"):
            html = self._header(url, login=False)
            self.assertIn('id="peThemeBtn"', html, url)
            self.assertEqual(html.count('id="peThemeBtn"'), 1, url)
        self.client.force_login(self.user)
        html = self.client.get("/expenses/api/summary/", HTTP_ACCEPT="text/html").content.decode()
        self.assertIn('id="peThemeBtn"', html)
        self.assertEqual(html.count('id="peThemeBtn"'), 1)

    def test_theme_toggle_on_admin_pages(self):
        staff = User.objects.create_user("hdrstaff", password="HdrPass@123", is_staff=True)
        self.client.force_login(staff)
        html = self.client.get("/admin/").content.decode()
        self.assertEqual(html.count('id="peThemeBtn"'), 1)
        self.assertIn('id="peMenuBtn"', html)

    def test_icon_button_is_at_least_40px(self):
        html = self._header("/expenses/")
        self.assertIn(".pe-icon{width:40px;height:40px;min-width:40px;min-height:40px;", html)


class BudgetEditDeleteTests(TestCase):
    """Users can edit and delete their own budgets; another user gets 404."""

    def setUp(self):
        self.user = User.objects.create_user("buduser", password="BudPass@123")
        self.other = User.objects.create_user("budother", password="BudPass@123")
        self.food, _ = Category.objects.get_or_create(
            name="Food", defaults={"icon": "🍔", "color": "#ff6b4a"})
        self.travel, _ = Category.objects.get_or_create(
            name="Travel", defaults={"icon": "✈️", "color": "#7ec8ff"})
        self.budget = Budget.objects.create(user=self.user, category=self.food, limit=Decimal("500"))
        self.client.force_login(self.user)

    def test_budgets_page_has_edit_and_delete_links(self):
        html = self.client.get("/expenses/budgets/").content.decode()
        self.assertIn("/expenses/budgets/%d/edit/" % self.budget.pk, html)
        self.assertIn("/expenses/budgets/%d/delete/" % self.budget.pk, html)

    def test_edit_changes_the_limit(self):
        response = self.client.post("/expenses/budgets/%d/edit/" % self.budget.pk,
                                    {"category": self.food.pk, "limit": "750"})
        self.assertEqual(response.status_code, 302)
        self.budget.refresh_from_db()
        self.assertEqual(self.budget.limit, Decimal("750"))

    def test_edit_keeps_one_budget_per_category(self):
        Budget.objects.create(user=self.user, category=self.travel, limit=Decimal("200"))
        response = self.client.post("/expenses/budgets/%d/edit/" % self.budget.pk,
                                    {"category": self.travel.pk, "limit": "750"})
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Ee category ki budget already undi")
        self.budget.refresh_from_db()
        self.assertEqual(self.budget.category, self.food)

    def test_edit_another_users_budget_is_404(self):
        theirs = Budget.objects.create(user=self.other, category=self.food, limit=Decimal("100"))
        self.assertEqual(self.client.get("/expenses/budgets/%d/edit/" % theirs.pk).status_code, 404)
        self.assertEqual(self.client.post("/expenses/budgets/%d/edit/" % theirs.pk,
                                          {"category": self.food.pk, "limit": "1"}).status_code, 404)
        theirs.refresh_from_db()
        self.assertEqual(theirs.limit, Decimal("100"))

    def test_delete_shows_a_confirmation_and_only_deletes_on_post(self):
        page = self.client.get("/expenses/budgets/%d/delete/" % self.budget.pk)
        self.assertEqual(page.status_code, 200)
        self.assertContains(page, "Delete the Food budget?")
        self.assertContains(page, "₹500.00")
        self.assertTrue(Budget.objects.filter(pk=self.budget.pk).exists())
        response = self.client.post("/expenses/budgets/%d/delete/" % self.budget.pk)
        self.assertEqual(response.status_code, 302)
        self.assertFalse(Budget.objects.filter(pk=self.budget.pk).exists())

    def test_delete_keeps_the_expenses(self):
        Expense.objects.create(user=self.user, amount=Decimal("120"), category="Food",
                               date=timezone.localdate(), note="kept")
        self.client.post("/expenses/budgets/%d/delete/" % self.budget.pk)
        self.assertTrue(Expense.objects.filter(user=self.user, note="kept").exists())

    def test_delete_another_users_budget_is_404(self):
        theirs = Budget.objects.create(user=self.other, category=self.food, limit=Decimal("100"))
        self.assertEqual(self.client.get("/expenses/budgets/%d/delete/" % theirs.pk).status_code, 404)
        self.assertEqual(self.client.post("/expenses/budgets/%d/delete/" % theirs.pk).status_code, 404)
        self.assertTrue(Budget.objects.filter(pk=theirs.pk).exists())

    def test_budget_pages_need_login(self):
        self.client.logout()
        for url in ("/expenses/budgets/%d/edit/" % self.budget.pk,
                    "/expenses/budgets/%d/delete/" % self.budget.pk):
            response = self.client.get(url)
            self.assertEqual(response.status_code, 302)
            self.assertIn("/accounts/login/", response["Location"])


class RootAndFaviconTests(TestCase):
    """'/' goes to the expense list and every page links the favicon."""

    def test_root_redirects_to_expenses(self):
        response = self.client.get("/")
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response["Location"], "/expenses/")

    def test_favicon_ico_redirects_to_the_icon(self):
        response = self.client.get("/favicon.ico")
        self.assertEqual(response.status_code, 302)
        self.assertIn("favicon.svg", response["Location"])

    def test_pages_link_the_favicon(self):
        html = self.client.get("/accounts/login/").content.decode()
        self.assertIn('rel="icon"', html)
        self.assertIn("favicon.svg", html)

    def test_favicon_file_exists_in_static(self):
        from django.contrib.staticfiles import finders
        self.assertIsNotNone(finders.find("favicon.svg"))


class PasswordChangeTemplateTests(TestCase):
    """The password change pages use the app's own template, not Django admin's."""

    def setUp(self):
        self.user = User.objects.create_user("pwuser", password="PwPass@123")
        self.client.force_login(self.user)

    def test_password_change_form_is_the_app_template(self):
        response = self.client.get("/accounts/password_change/")
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "registration/password_change_form.html")
        self.assertEqual(response.templates[0].name, "registration/password_change_form.html")
        self.assertContains(response, 'class="panel auth-card"')
        self.assertNotContains(response, 'id="content"')

    def test_password_change_done_is_the_app_template(self):
        response = self.client.post("/accounts/password_change/", {
            "old_password": "PwPass@123",
            "new_password1": "NewPwPass@456",
            "new_password2": "NewPwPass@456",
        })
        self.assertEqual(response.status_code, 302)
        page = self.client.get(response["Location"])
        self.assertContains(page, "Your password is updated.")
        self.assertContains(page, 'class="panel auth-card"')
        self.assertNotContains(page, 'id="content"')


class I18nTextTests(TestCase):
    """One text pack (expenses/i18n.py): both languages, plurals, memes, every template key."""

    def _keys_in_templates(self):
        import glob
        import os
        from django.conf import settings
        keys = set()
        paths = glob.glob(os.path.join(str(settings.BASE_DIR), "expenses/templates/**/*.html"), recursive=True)
        paths += glob.glob(os.path.join(str(settings.BASE_DIR), "templates/**/*.html"), recursive=True)
        for p in paths:
            s = open(p, encoding="utf-8").read()
            for attr in ("data-i18n=", "data-i18n-html=", "data-i18n-plural=", "data-i18n-tpl=", "data-i18n-aria="):
                for part in s.split(attr)[1:]:
                    key = part.split('"')[1]
                    if key and "{" not in key:
                        keys.add(key)
        return keys

    def test_every_template_key_exists_in_both_languages(self):
        from expenses.i18n import TEXT
        keys = self._keys_in_templates()
        self.assertTrue(keys)
        missing_en = [k for k in keys if k not in TEXT["en"]]
        missing_te = [k for k in keys if k not in TEXT["te"]]
        self.assertEqual(missing_en, [])
        self.assertEqual(missing_te, [])

    def test_both_packs_have_the_same_keys(self):
        from expenses.i18n import TEXT
        self.assertEqual(set(TEXT["en"]) - set(TEXT["te"]), set())
        self.assertEqual(set(TEXT["te"]) - set(TEXT["en"]), set())

    def test_plurals_have_one_and_other(self):
        from expenses.i18n import TEXT
        for lang in ("en", "te"):
            for key, value in TEXT[lang].items():
                if isinstance(value, dict) and key != "moods" and key != "formErrors":
                    self.assertIn("one", value, (lang, key))
                    self.assertIn("other", value, (lang, key))

    def test_tenglish_plural_uses_roju_and_rojulu(self):
        from expenses.i18n import TEXT
        self.assertEqual(TEXT["te"]["streakVal"]["one"], "1 roju")
        self.assertEqual(TEXT["te"]["streakVal"]["other"], "{n} rojulu")
        self.assertEqual(TEXT["en"]["streakVal"]["one"], "1 day")
        self.assertEqual(TEXT["en"]["streakVal"]["other"], "{n} days")

    def test_every_meme_moment_has_up_to_four_lines(self):
        from expenses.i18n import MEMES
        expected = {"added", "fine", "low", "over", "monthEnd", "streak", "split", "undo",
                    "empty", "notFound", "tooMany"}
        self.assertTrue(expected.issubset(set(MEMES)))
        for moment, lines in MEMES.items():
            self.assertGreaterEqual(len(lines), 1, moment)
            self.assertLessEqual(len(lines), 4, moment)
            self.assertTrue(all(isinstance(x, str) and x.strip() for x in lines), moment)

    def test_text_pack_is_embedded_once_per_page(self):
        html = self.client.get("/accounts/login/").content.decode()
        self.assertEqual(html.count('id="i18n-data"'), 1)
        self.assertIn('"Tenglish"', html)
        self.assertIn("Raasukunna, super!", html)

    def test_tenglish_pack_is_not_the_english_pack(self):
        from expenses.i18n import TEXT
        differ = [k for k in TEXT["en"] if TEXT["en"][k] != TEXT["te"][k]]
        self.assertGreater(len(differ), 60)

    def test_memes_switch_is_in_the_menu(self):
        user = User.objects.create_user("memu", password="MemPass@123")
        self.client.force_login(user)
        html = self.client.get("/expenses/").content.decode()
        self.assertIn('id="peMemesBtn"', html)

    def test_home_meme_moments(self):
        from expenses.views import _home_meme

        class Req:
            GET = {}

        ctx = {"over": True}
        self.assertEqual(_home_meme(Req(), ctx, 3), "over")
        self.assertEqual(_home_meme(Req(), {"mood": "worried"}, 3), "low")
        self.assertEqual(_home_meme(Req(), {"mood": "happy", "has_budget": True, "days_left": 2}, 3), "monthEnd")
        self.assertEqual(_home_meme(Req(), {"mood": "happy", "streak": 7}, 3), "streak")
        self.assertEqual(_home_meme(Req(), {"mood": "happy"}, 3), "fine")
        self.assertEqual(_home_meme(Req(), {}, 0), "empty")

        class Added:
            GET = {"added": "1"}

        self.assertEqual(_home_meme(Added(), {}, 3), "added")

        class Restored:
            GET = {"restored": "1"}

        self.assertEqual(_home_meme(Restored(), {}, 3), "undo")


class ToneTests(TestCase):
    """Polite Tenglish: no 'ra', no money teasing, memes still there with the switch."""

    def test_no_ra_in_the_tenglish_pack(self):
        from expenses.i18n import TEXT
        import re
        bad = []
        for k, v in TEXT["te"].items():
            if k in ("formErrors", "moods"):
                continue
            if isinstance(v, dict):
                v = " ".join(str(x) for x in v.values())
            for word in re.findall(r"[A-Za-z]+", str(v)):
                if word.lower() == "ra":
                    bad.append((k, v))
        self.assertEqual(bad, [])

    def test_no_ra_in_memes_or_moods(self):
        from expenses.i18n import MEMES, TEXT
        import re
        for moment, lines in MEMES.items():
            for line in lines:
                self.assertNotIn(" ra ", " %s " % line.lower(), (moment, line))
        for mood, lines in TEXT["te"]["moods"].items():
            for line in lines:
                self.assertNotIn(" ra ", " %s " % line.lower(), (mood, line))

    def test_no_teasing_meme_lines_left(self):
        from expenses.i18n import MEMES
        banned = ["khatam", "nammala", "mama!", "climax", "Pailam mama"]
        for moment, lines in MEMES.items():
            for line in lines:
                for word in banned:
                    self.assertNotIn(word.lower(), line.lower(), (moment, line))

    def test_memes_still_have_up_to_four_lines(self):
        from expenses.i18n import MEMES
        self.assertGreaterEqual(len(MEMES), 11)
        for moment, lines in MEMES.items():
            self.assertTrue(1 <= len(lines) <= 4, moment)


class HomeCardTests(TestCase):
    """Home card: Spent and Saved this month, daily average left, bar = spent / budget."""

    def setUp(self):
        self.user = User.objects.create_user("carduser", password="CardPass@123")
        self.client.force_login(self.user)
        self.food, _ = Category.objects.get_or_create(name="Food", defaults={"icon": "🍔", "color": "#ff6b4a"})
        Budget.objects.create(user=self.user, category=self.food, limit=Decimal("3000"))
        today = timezone.localdate()
        Expense.objects.create(user=self.user, amount=Decimal("500"), category="Food", date=today, note="x")

    def test_shows_spent_and_saved_when_income_is_entered(self):
        Income.objects.create(user=self.user, amount=Decimal("2000"), source="salary", date=timezone.localdate())
        r = self.client.get("/expenses/")
        self.assertTrue(r.context["has_income"])
        self.assertEqual(r.context["saved_str"], "₹1,500.00")
        self.assertEqual(r.context["spent_str"], "₹500.00")
        self.assertContains(r, "Spent this month")
        self.assertContains(r, "Saved this month")
        self.assertContains(r, "₹1,500.00")

    def test_asks_for_income_instead_of_negative_saving(self):
        r = self.client.get("/expenses/")
        self.assertFalse(r.context["has_income"])
        self.assertEqual(r.context["saved_str"], "—")
        self.assertContains(r, "Add income to see your savings")
        self.assertContains(r, "/expenses/income/add/")
        self.assertNotContains(r, "Saved this month</span>\n            <span class=\"v\">₹-")

    def test_daily_average_left_is_budget_left_over_days_left(self):
        r = self.client.get("/expenses/")
        self.assertEqual(r.context["safe_str"], inr(Decimal("2500") / r.context["days_left"], 0))
        self.assertContains(r, "Daily average left")
        self.assertNotContains(r, "Safe to spend today")

    def test_bar_fill_is_spent_over_budget(self):
        r = self.client.get("/expenses/")
        self.assertEqual(r.context["month_pct"], 17)   # 500 / 3000
        self.assertFalse(r.context["over"])
        self.assertNotContains(r, 'class="track is-over"')

    def test_over_budget_has_a_clear_state(self):
        Budget.objects.filter(user=self.user).update(limit=Decimal("100"))
        r = self.client.get("/expenses/")
        self.assertTrue(r.context["over"])
        self.assertEqual(r.context["month_pct"], 100)
        self.assertContains(r, 'class="track is-over"')
        self.assertContains(r, "Over budget")


class ViewsPageTests(TestCase):
    """Weekly / monthly views with a category breakdown and the previous period."""

    def setUp(self):
        self.user = User.objects.create_user("viewuser", password="ViewPass@123")
        self.other = User.objects.create_user("viewother", password="ViewPass@123")
        self.client.force_login(self.user)
        self.today = timezone.localdate()
        Expense.objects.create(user=self.user, amount=Decimal("100"), category="Food", date=self.today)
        Expense.objects.create(user=self.user, amount=Decimal("50"), category="Travel",
                               date=self.today - timedelta(days=2))
        Expense.objects.create(user=self.user, amount=Decimal("80"), category="Food",
                               date=self.today - timedelta(days=10))
        Expense.objects.create(user=self.other, amount=Decimal("9999"), category="Food", date=self.today)

    def test_week_view_compares_with_the_previous_week(self):
        r = self.client.get("/expenses/views/?period=week")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.context["period"], "week")
        self.assertEqual(r.context["cur_total_str"], "₹150.00")
        self.assertEqual(r.context["prev_total_str"], "₹80.00")
        names = [x["name"] for x in r.context["rows"]]
        self.assertEqual(names, ["Food", "Travel"])
        food = [x for x in r.context["rows"] if x["name"] == "Food"][0]
        self.assertEqual(food["now_str"], "₹100.00")
        self.assertEqual(food["before_str"], "₹80.00")
        self.assertTrue(food["up"])

    def test_month_view_uses_the_month_window(self):
        r = self.client.get("/expenses/views/?period=month")
        self.assertEqual(r.context["period"], "month")
        self.assertEqual(r.context["start"], self.today.replace(day=1))

    def test_other_users_expenses_are_not_counted(self):
        r = self.client.get("/expenses/views/?period=week")
        self.assertNotIn("₹9,999.00", r.content.decode())

    def test_views_page_needs_login(self):
        self.client.logout()
        r = self.client.get("/expenses/views/")
        self.assertEqual(r.status_code, 302)
        self.assertIn("/accounts/login/", r["Location"])

    def test_views_link_is_in_the_menu(self):
        html = self.client.get("/expenses/").content.decode()
        self.assertIn('href="/expenses/views/"', html)


class InsightsTests(TestCase):
    """Up to three rule-based tips from the user's own numbers."""

    def setUp(self):
        self.user = User.objects.create_user("tipuser", password="TipPass@123")
        self.client.force_login(self.user)
        self.food, _ = Category.objects.get_or_create(name="Food", defaults={"icon": "🍔", "color": "#ff6b4a"})

    def test_at_most_three_tips(self):
        Budget.objects.create(user=self.user, category=self.food, limit=Decimal("100"))
        Expense.objects.create(user=self.user, amount=Decimal("500"), category="Food", date=timezone.localdate())
        r = self.client.get("/expenses/")
        self.assertLessEqual(len(r.context["tips"]), 3)
        self.assertGreaterEqual(len(r.context["tips"]), 1)

    def test_no_budget_tip_asks_for_a_budget(self):
        r = self.client.get("/expenses/")
        keys = [t["key"] for t in r.context["tips"]]
        self.assertIn("tipNoBudget", keys)

    def test_over_budget_tip(self):
        Budget.objects.create(user=self.user, category=self.food, limit=Decimal("100"))
        Expense.objects.create(user=self.user, amount=Decimal("500"), category="Food", date=timezone.localdate())
        r = self.client.get("/expenses/")
        keys = [t["key"] for t in r.context["tips"]]
        self.assertIn("tipOverBudget", keys)

    def test_tips_use_only_the_users_own_data(self):
        other = User.objects.create_user("tipother", password="TipPass@123")
        Budget.objects.create(user=other, category=self.food, limit=Decimal("999999"))
        Expense.objects.create(user=other, amount=Decimal("888888"), category="Food", date=timezone.localdate())
        r = self.client.get("/expenses/")
        blob = " ".join(t["text"] for t in r.context["tips"])
        self.assertNotIn("888888", blob)
        self.assertNotIn("8,88,888", blob)

    def test_no_external_service_in_the_insights_code(self):
        import inspect
        from expenses import views
        src = inspect.getsource(views._insights)
        for word in ("requests", "urllib", "httpx", "openai", "http://", "https://"):
            self.assertNotIn(word, src)


class PrivacyPageTests(TestCase):
    def test_privacy_page_is_public_and_states_the_facts(self):
        r = self.client.get("/expenses/privacy/")
        self.assertEqual(r.status_code, 200)
        html = r.content.decode()
        self.assertIn("What is stored", html)
        self.assertIn("Who can see it", html)
        self.assertIn("Django admin lists every user", html)
        self.assertIn("How to get it deleted", html)
        self.assertIn("no delete-my-account button yet", html)
        self.assertIn("No analytics", html)
        self.assertIn("No external AI service", html)
        self.assertIn("no encryption at rest", html)

    def test_privacy_link_is_in_the_menu(self):
        user = User.objects.create_user("privuser", password="PrivPass@123")
        self.client.force_login(user)
        html = self.client.get("/expenses/").content.decode()
        self.assertIn('href="/expenses/privacy/"', html)
