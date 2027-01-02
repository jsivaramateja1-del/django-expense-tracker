import calendar
import csv
from datetime import date, timedelta
from decimal import Decimal, InvalidOperation

from django.contrib.auth.decorators import login_required, permission_required
from django.core.paginator import Paginator
from django.db.models import Count, Max, Sum
from django.http import HttpResponse, JsonResponse
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework import status, viewsets
from rest_framework.decorators import action, api_view, permission_classes
from rest_framework.filters import OrderingFilter, SearchFilter
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from .forms import BudgetForm, ExpenseForm, FriendForm, IncomeForm, SplitBillForm
from .models import Budget, Category, Expense, Friend, Income, Share
from .filters import ExpenseFilter
from .pagination import IncomeCursorPagination, IncomeLimitOffsetPagination
from .serializers import (
    BudgetSerializer,
    CategorySerializer,
    ExpenseSerializer,
    IncomeSerializer,
)
from .services import split_expense, with_my_share

EXPENSES_PER_PAGE = 10

ICON = {"Food": "🍔", "Travel": "✈️", "Bills": "💡"}
BG = {"Food": "var(--coral)", "Travel": "var(--sky)", "Bills": "var(--amber)"}
DEFAULT_ICON = "💸"
DEFAULT_BG = "var(--lime)"


def _money(value):
    """Round a computed Decimal to paise (the my_share annotation can carry float noise)."""
    return Decimal(str(value if value is not None else 0)).quantize(Decimal("0.01"))


def _csv_safe(value):
    """Stop a spreadsheet from treating a cell as a formula (=, +, -, @, tab, CR)."""
    text = "" if value is None else str(value)
    if text[:1] in ("=", "+", "-", "@", "\t", "\r"):
        return "'" + text
    return text


def inr(value, dec=2):
    """Format a number as Indian rupees: 1234567.5 -> ₹12,34,567.50"""
    v = Decimal(str(value or 0))
    sign = "-" if v < 0 else ""
    v = abs(v)
    text = f"{v:.2f}"
    whole, _, frac = text.partition(".")
    if len(whole) > 3:
        head, tail = whole[:-3], whole[-3:]
        parts = []
        while len(head) > 2:
            parts.insert(0, head[-2:])
            head = head[:-2]
        if head:
            parts.insert(0, head)
        whole = ",".join(parts + [tail])
    if dec == 0:
        return sign + "₹" + whole
    return sign + "₹" + whole + "." + frac


def _streak(user):
    dates = set(Expense.objects.filter(user=user).values_list("date", flat=True))
    d = timezone.localdate()
    if d not in dates:
        d -= timedelta(days=1)
    n = 0
    while d in dates:
        n += 1
        d -= timedelta(days=1)
    return n


def _month_spend_by_category(month_qs):
    """Spend per category this month, keyed by the lowercased name.

    Category names are matched without regard to case ("food" and "Food" are one row).
    """
    out = {}
    for row in month_qs.values("category").annotate(t=Sum("my_share")):
        name = (row["category"] or "").strip() or "Other"
        entry = out.setdefault(name.lower(), {"name": name, "amount": Decimal("0")})
        entry["amount"] += row["t"] or Decimal("0")
    return out


def _user_budgets(user):
    """The logged-in user's budget rows on active categories."""
    return list(
        Budget.objects.filter(user=user, category__is_active=True).select_related("category")
    )


def _budget_bars(budgets, spend_by_amount):
    """One bar per Budget row; the spent amount matches the category name ignoring case."""
    bars = []
    for b in budgets:
        spent = spend_by_amount.get(b.category.name.strip().lower(), Decimal("0"))
        pct = int(round(float(spent) / float(b.limit) * 100)) if b.limit else 0
        bars.append({
            "name": b.category.name,
            "icon": b.category.icon,
            "bg": b.category.color,
            "spent": spent,
            "limit": b.limit,
            "spent_str": inr(spent),
            "limit_str": inr(b.limit),
            "pct": min(100, pct),
            "pct_raw": pct,
            "warn": 80 <= pct < 100,
            "over": spent > b.limit,
            "over_str": inr(spent - b.limit) if spent > b.limit else "",
        })
    return bars


def _category_cards(spend_by, spent, budgets):
    """'Where it went' cards from what was actually spent this month."""
    meta = {b.category.name.strip().lower(): b.category for b in budgets}
    cards = []
    for key, entry in sorted(spend_by.items(), key=lambda kv: kv[1]["amount"], reverse=True):
        cat = meta.get(key)
        pct = int(round(float(entry["amount"]) / float(spent) * 100)) if spent else 0
        cards.append({
            "name": entry["name"],
            "icon": cat.icon if cat else DEFAULT_ICON,
            "bg": cat.color if cat else DEFAULT_BG,
            "amount": inr(entry["amount"]),
            "pct": pct,
        })
    return cards


def _summary(user):
    """Home page numbers, all driven by the user's own Budget rows."""
    today = timezone.localdate()
    month = with_my_share(
        Expense.objects.filter(user=user, date__year=today.year, date__month=today.month)
    )
    spent = month.aggregate(t=Sum("my_share"))["t"] or Decimal("0")
    spend_by = _month_spend_by_category(month)
    spend_amount = {k: v["amount"] for k, v in spend_by.items()}

    budgets = _user_budgets(user)
    total_budget = sum((b.limit for b in budgets), Decimal("0"))
    has_budget = total_budget > 0
    bars = _budget_bars(budgets, spend_amount)

    days_in_month = calendar.monthrange(today.year, today.month)[1]
    days_left = days_in_month - today.day + 1
    left = max(total_budget - spent, Decimal("0")) if has_budget else Decimal("0")
    safe = (left / days_left) if (has_budget and days_left) else left
    pct_left = float((total_budget - spent) / total_budget * 100) if has_budget else 0.0

    over = has_budget and spent > total_budget
    if not has_budget:
        mood = "none"          # no budget yet -> ask for one, do not say "plenty of money"
    elif over:
        mood = "over"
    elif pct_left > 50:
        mood = "happy"
    elif pct_left >= 20:
        mood = "worried"
    else:
        mood = "shocked"

    top = max(budgets, key=lambda b: b.limit) if budgets else None
    if top is not None:
        top_spent = spend_amount.get(top.category.name.strip().lower(), Decimal("0"))
        top_ctx = {
            "top_name": top.category.name,
            "top_icon": top.category.icon,
            "top_bg": top.category.color,
            "top_left_str": inr(max(top.limit - top_spent, Decimal("0"))),
            "top_limit_str": inr(top.limit),
        }
    else:
        top_ctx = {
            "top_name": "", "top_icon": DEFAULT_ICON, "top_bg": DEFAULT_BG,
            "top_left_str": "—", "top_limit_str": "—",
        }

    streak = _streak(user)

    ctx = {
        "today": today,
        "month_label": today.strftime("%B %Y"),
        "spent": spent,
        "spent_str": inr(spent),
        "has_budget": has_budget,
        "budget_total_str": inr(total_budget) if has_budget else "—",
        "left_str": inr(left) if has_budget else "—",
        "safe_str": inr(safe, 0) if has_budget else "—",
        "days_left": days_left,
        "month_pct": (
            min(100, int(round(float(spent) / float(total_budget) * 100))) if has_budget else 0
        ),
        "mood": mood,
        "over": over,
        "over_str": inr(spent - total_budget) if over else "",
        "streak": streak,
        "streak_line": ("Keka! 1 roju" if streak == 1 else "Keka! %d rojulu" % streak),
        "cats": _category_cards(spend_by, spent, budgets),
        "rows": bars,
    }
    ctx.update(top_ctx)
    return ctx


def user_totals(user):
    """Total income, total expense and balance for one user (reused by the list page and the API)."""
    expense_total = _money(with_my_share(Expense.objects.filter(user=user)).aggregate(
        t=Sum("my_share")
    )["t"])
    income_total = Income.objects.filter(user=user).aggregate(t=Sum("amount"))["t"] or Decimal("0")
    return {
        "total_income": income_total,
        "total_expense": expense_total,
        "balance": income_total - expense_total,
    }


def _home_meme(request, ctx, count):
    """Which meme moment this page load is (the page script shows it in Tenglish only)."""
    if request.GET.get("added"):
        return "added"
    if request.GET.get("restored"):
        return "undo"
    if count == 0:
        return "empty"
    if ctx.get("over"):
        return "over"
    if ctx.get("mood") in ("shocked", "worried"):
        return "low"
    if ctx.get("has_budget") and ctx.get("days_left", 99) <= 3:
        return "monthEnd"
    if (ctx.get("streak") or 0) >= 7:
        return "streak"
    if ctx.get("mood") == "happy":
        return "fine"
    return ""


@login_required
def expense_list(request):
    qs = with_my_share(
        Expense.objects.filter(user=request.user)
        .select_related("user").prefetch_related("tags").order_by("-date")
    )
    category = request.GET.get("category")
    if category:
        qs = qs.filter(category__iexact=category)
    month = request.GET.get("month")
    if month == "this":
        today = timezone.localdate()
        qs = qs.filter(date__year=today.year, date__month=today.month)
    elif month:
        try:                                   # YYYY-MM from <input type="month">
            year, mon = month.split("-")
            qs = qs.filter(date__year=int(year), date__month=int(mon))
        except (ValueError, TypeError):
            month = ""
    min_amt = request.GET.get("min", "").strip()
    max_amt = request.GET.get("max", "").strip()
    try:
        if min_amt:
            qs = qs.filter(amount__gte=Decimal(min_amt))
    except InvalidOperation:
        min_amt = ""
    try:
        if max_amt:
            qs = qs.filter(amount__lte=Decimal(max_amt))
    except InvalidOperation:
        max_amt = ""

    expenses = []
    for e in qs:
        expenses.append({
            "pk": e.pk,
            "category": e.category,
            "note": e.note,
            "date": e.date,
            "created_at": e.created_at,
            "amount": inr(e.amount),
            "my_share": inr(e.my_share),
            "is_split": e.friends_total > 0,
            "icon": ICON.get(e.category, "💸"),
            "bg": BG.get(e.category, "var(--lime)"),
            "user": e.user.username,
            "tags": [t.name for t in e.tags.all()],
        })

    # pagination only — the totals below still come from aggregates over every row
    page_obj = Paginator(expenses, EXPENSES_PER_PAGE).get_page(request.GET.get("page"))
    expenses = list(page_obj.object_list)
    params = request.GET.copy()
    params.pop("page", None)

    mine = Expense.objects.filter(user=request.user)
    totals = user_totals(request.user)
    expense_total = totals["total_expense"]
    income_total = totals["total_income"]
    balance = totals["balance"]
    by_category = (with_my_share(mine).values("category")
                   .annotate(total=Sum("my_share"), n=Count("id"))
                   .order_by("-total"))

    ctx = _summary(request.user)
    ctx.update({
        "total_str": inr(expense_total),
        "by_category": by_category,
        "income_total_str": inr(income_total),
        "expense_total_str": inr(expense_total),
        "balance_str": inr(balance),
        "balance_negative": balance < 0,
        "expenses": expenses,
        "page_obj": page_obj,
        "page_query": params.urlencode(),
        "shown_count": len(expenses),
        "total_count": mine.count(),
        "category": category or "",
        "month_this": request.GET.get("month") == "this",
        "month_value": month if month != "this" else "",
        "min_value": min_amt,
        "max_value": max_amt,
        "all_categories": Category.objects.filter(is_active=True).order_by("name"),
        "note_kind": "none" if not ctx["has_budget"] else ("over" if ctx["over"] else "left"),
        "note": ("Inka budget ledu — okati add cheyyi") if not ctx["has_budget"]
                else (("Budget daatindi — over by %s" % ctx["over_str"]) if ctx["over"]
                      else ("Ee nela inka %s undi ÷ %s" % (ctx["left_str"], "1 roju" if ctx["days_left"] == 1 else "%d rojulu" % ctx["days_left"]))),
        "buddy_line": "Inka budget ledu — okati add cheyandi" if not ctx["has_budget"] else "Mastu paisal unnai",
        "undo_toast": request.GET.get("undo") == "1" and "undo_expense" in request.session,
        "meme": _home_meme(request, ctx, mine.count()),
    })
    return render(request, "expenses/expense_list.html", ctx)


@login_required
def expense_detail(request, pk):
    expense = get_object_or_404(Expense, pk=pk, user=request.user)
    shares = list(expense.share_set.select_related("friend").all())
    friends_total = sum((s.amount for s in shares), Decimal("0"))
    return render(request, "expenses/expense_detail.html", {
        "meme": "split" if request.GET.get("split") else "",
        "expense": expense,
        "amount_str": inr(expense.amount),
        "my_share_str": inr(expense.amount - friends_total),
        "friends_total_str": inr(friends_total),
        "shares": [{"name": s.friend.name, "amount_str": inr(s.amount)} for s in shares],
        "is_split": bool(shares),
        "icon": ICON.get(expense.category, "💸"),
        "bg": BG.get(expense.category, "var(--lime)"),
    })


@login_required
def expense_category(request, name):
    """All of this user's expenses in one category, with the total."""
    qs = with_my_share(
        Expense.objects.filter(user=request.user, category__iexact=name).order_by("-date")
    )
    expenses = []
    for e in qs:
        expenses.append({
            "pk": e.pk,
            "category": e.category,
            "note": e.note,
            "date": e.date,
            "amount": inr(e.amount),
            "my_share": inr(e.my_share),
            "is_split": e.friends_total > 0,
            "icon": ICON.get(e.category, "💸"),
            "bg": BG.get(e.category, "var(--lime)"),
        })
    total = qs.aggregate(t=Sum("my_share"))["t"] or Decimal("0")
    return render(request, "expenses/expense_category.html", {
        "name": name,
        "expenses": expenses,
        "count": len(expenses),
        "total_str": inr(total),
    })


@login_required
def income_list(request):
    incomes = []
    for i in Income.objects.filter(user=request.user).select_related("user").order_by("-date"):
        incomes.append({"pk": i.pk, "source": i.source, "date": i.date,
                        "amount_str": inr(i.amount), "user": i.user.username})
    return render(request, "expenses/income_list.html", {
        "incomes": incomes,
        "month_label": timezone.localdate().strftime("%B %Y"),
    })


@login_required
def income_detail(request, pk):
    income = get_object_or_404(Income, pk=pk, user=request.user)
    return render(request, "expenses/income_detail.html", {
        "income": income,
        "amount_str": inr(income.amount),
    })


@login_required
def budgets(request):
    rows = []
    for b in (Budget.objects.filter(user=request.user)
              .select_related("category", "user")
              .filter(category__is_active=True)):
        rows.append({
            "pk": b.pk,
            "name": b.category.name,
            "icon": b.category.icon,
            "color": b.category.color,
            "limit": inr(b.limit),
            "user": b.user.username,
        })
    return render(request, "expenses/budgets.html", {"budgets": rows})


@login_required
def report(request):
    today = timezone.localdate()
    month_exp = with_my_share(
        Expense.objects.filter(user=request.user,
                               date__year=today.year, date__month=today.month)
    )
    month_inc = Income.objects.filter(user=request.user,
                                      date__year=today.year, date__month=today.month)

    income_total = month_inc.aggregate(t=Sum("amount"))["t"] or Decimal("0")
    expense_total = month_exp.aggregate(t=Sum("my_share"))["t"] or Decimal("0")
    balance = income_total - expense_total

    by_category = (month_exp.values("category")
                   .annotate(total=Sum("my_share"), n=Count("id"))
                   .order_by("-total"))

    spend_by = _month_spend_by_category(month_exp)
    spend_amount = {k: v["amount"] for k, v in spend_by.items()}

    # the same rows the home page shows, so the two pages always agree
    alerts = [
        {
            "name": r["name"],
            "icon": r["icon"],
            "color": r["bg"],
            "spent_str": r["spent_str"],
            "limit_str": r["limit_str"],
            "pct": r["pct_raw"],
            "pct_clamped": r["pct"],
            "warn": r["warn"],
            "over": r["over"],
        }
        for r in _budget_bars(_user_budgets(request.user), spend_amount)
    ]

    biggest = month_exp.aggregate(m=Max("my_share"))["m"] or Decimal("0")
    days_passed = today.day
    avg_daily = (expense_total / days_passed) if days_passed else Decimal("0")

    # Day 15 Level 2 — share of salary spent this month
    salary = getattr(request.user, "monthly_salary", None)
    salary_pct = int(round(float(expense_total) / float(salary) * 100)) if salary else None

    return render(request, "expenses/report.html", {
        "month_label": today.strftime("%B %Y"),
        "income_total_str": inr(income_total),
        "expense_total_str": inr(expense_total),
        "balance_str": inr(balance),
        "balance_negative": balance < 0,
        "by_category": by_category,
        "alerts": alerts,
        "biggest_str": inr(biggest),
        "avg_daily_str": inr(avg_daily),
        "salary_pct": salary_pct,
        "salary_str": inr(salary) if salary else "",
        "can_export": request.user.has_perm("expenses.can_export_report"),
    })


@login_required
@permission_required("expenses.delete_expense", raise_exception=True)
def expense_delete(request, pk):
    """Confirm on GET, delete only on POST (Day 17).

    The deleted row is remembered in the session so the list can offer Undo.
    """
    expense = get_object_or_404(Expense, pk=pk, user=request.user)
    if request.method == "POST":
        request.session["undo_expense"] = {
            "amount": str(expense.amount),
            "category": expense.category,
            "date": expense.date.isoformat(),
            "note": expense.note,
            "tag_ids": list(expense.tags.values_list("id", flat=True)),
            "shares": [
                {"friend_id": s.friend_id, "amount": str(s.amount)}
                for s in expense.share_set.all()
            ],
        }
        expense.delete()
        if request.headers.get("x-requested-with") == "XMLHttpRequest":
            return JsonResponse({"ok": True, "undo_url": "/expenses/undo-delete/"})
        return redirect("/expenses/?undo=1")
    return render(request, "expenses/expense_confirm_delete.html", {
        "expense": expense,
        "amount_str": inr(expense.amount),
        "icon": ICON.get(expense.category, "💸"),
        "bg": BG.get(expense.category, "var(--lime)"),
    })


@login_required
def expense_undo_delete(request):
    """Put back the expense that was just deleted (Undo on the toast)."""
    data = request.session.get("undo_expense")
    if request.method != "POST" or not data:
        return redirect("/expenses/")
    request.session.pop("undo_expense", None)
    expense = Expense.objects.create(
        user=request.user,
        amount=Decimal(data["amount"]),
        category=data["category"],
        date=date.fromisoformat(data["date"]),
        note=data.get("note", ""),
    )
    tag_ids = data.get("tag_ids") or []
    if tag_ids:
        expense.tags.set(tag_ids)
    for s in data.get("shares", []):
        if Friend.objects.filter(pk=s["friend_id"], user=request.user).exists():
            Share.objects.create(
                expense=expense, friend_id=s["friend_id"], amount=Decimal(s["amount"])
            )
    return redirect("/expenses/?restored=1")


@login_required
@permission_required("expenses.delete_income", raise_exception=True)
def income_delete(request, pk):
    """Day 17 Level 1 — same flow for Income."""
    income = get_object_or_404(Income, pk=pk, user=request.user)
    if request.method == "POST":
        income.delete()
        return redirect("/expenses/income/")
    return render(request, "expenses/income_confirm_delete.html", {
        "income": income,
        "amount_str": inr(income.amount),
    })


@login_required
@permission_required("expenses.can_export_report", raise_exception=True)
def report_export(request):
    """Day 17 Level 3 — CSV export, only for users with can_export_report."""
    today = timezone.localdate()
    qs = with_my_share(
        Expense.objects.filter(user=request.user,
                               date__year=today.year, date__month=today.month)
        .order_by("date")
    )
    response = HttpResponse(content_type="text/csv")
    response["Content-Disposition"] = 'attachment; filename="report.csv"'
    writer = csv.writer(response)
    writer.writerow(["date", "category", "note", "amount", "bill_total", "friends_share"])
    for e in qs:
        writer.writerow([e.date, _csv_safe(e.category), _csv_safe(e.note), _money(e.my_share),
                         e.amount, _money(e.friends_total)])
    return response


@login_required
def expense_create(request):
    """Day 19 — Add Expense with ModelForm + server-side validation."""
    if request.method == "POST":
        form = ExpenseForm(request.POST)
        if form.is_valid():
            expense = form.save(commit=False)
            expense.user = request.user
            expense.save()
            form.save_m2m()
            return redirect("/expenses/?added=1")
    else:
        form = ExpenseForm()
    return render(request, "expenses/expense_form.html", {"form": form, "title": "Add expense", "title_key": "addExpenseTitle"})


@login_required
def expense_edit(request, pk):
    """Day 19 Level 2 — edit an existing expense (same form, instance=)."""
    expense = get_object_or_404(Expense, pk=pk, user=request.user)
    if request.method == "POST":
        form = ExpenseForm(request.POST, instance=expense)
        if form.is_valid():
            form.save()
            return redirect(f"/expenses/{expense.pk}/")
    else:
        form = ExpenseForm(instance=expense)
    return render(request, "expenses/expense_form.html", {
        "form": form, "title": "Edit expense", "title_key": "editExpenseTitle", "expense": expense,
    })


@login_required
def income_create(request):
    """Day 19 Level 1 — Add Income."""
    if request.method == "POST":
        form = IncomeForm(request.POST)
        if form.is_valid():
            income = form.save(commit=False)
            income.user = request.user
            income.save()
            return redirect("/expenses/income/")
    else:
        form = IncomeForm()
    return render(request, "expenses/income_form.html", {"form": form, "title": "Add income", "title_key": "addIncomeTitle"})


@login_required
def income_edit(request, pk):
    income = get_object_or_404(Income, pk=pk, user=request.user)
    if request.method == "POST":
        form = IncomeForm(request.POST, instance=income)
        if form.is_valid():
            form.save()
            return redirect(f"/expenses/income/{income.pk}/")
    else:
        form = IncomeForm(instance=income)
    return render(request, "expenses/income_form.html", {
        "form": form, "title": "Edit income", "title_key": "editIncomeTitle", "income": income,
    })


@login_required
def budget_create(request):
    """Day 19 Level 3 — one budget per category per user."""
    if request.method == "POST":
        form = BudgetForm(request.POST, user=request.user)
        if form.is_valid():
            budget = form.save(commit=False)
            budget.user = request.user
            budget.save()
            return redirect("/expenses/budgets/")
    else:
        form = BudgetForm(user=request.user)
    return render(request, "expenses/budget_form.html", {"form": form, "title": "Add budget", "title_key": "addBudgetTitle"})


@login_required
def budget_edit(request, pk):
    """Edit one of my own budgets. A duplicate category is still blocked by the form."""
    budget = get_object_or_404(Budget, pk=pk, user=request.user)
    if request.method == "POST":
        form = BudgetForm(request.POST, user=request.user, instance=budget)
        if form.is_valid():
            form.save()
            return redirect("/expenses/budgets/")
    else:
        form = BudgetForm(user=request.user, instance=budget)
    return render(request, "expenses/budget_form.html", {
        "form": form,
        "title": "Edit budget",
        "title_key": "editBudgetTitle",
        "budget": budget,
    })


@login_required
def budget_delete(request, pk):
    """Confirm on GET, delete only on POST — my own budget only."""
    budget = get_object_or_404(Budget, pk=pk, user=request.user)
    if request.method == "POST":
        budget.delete()
        return redirect("/expenses/budgets/")
    return render(request, "expenses/budget_confirm_delete.html", {
        "budget": budget,
        "name": budget.category.name,
        "icon": budget.category.icon,
        "color": budget.category.color,
        "limit_str": inr(budget.limit),
    })


@login_required
def split_bill(request):
    """Day 19 Level 3 — split a bill between friends (Day 14 split_expense)."""
    if request.method == "POST":
        form = SplitBillForm(request.POST, user=request.user)
        if form.is_valid():
            data = form.cleaned_data
            expense, _shares = split_expense(
                request.user, data["amount"], data["category"], data["date"],
                list(data["friends"]),
            )
            return redirect(f"/expenses/{expense.pk}/?split=1")
    else:
        form = SplitBillForm(user=request.user)
    return render(request, "expenses/split_form.html", {
        "form": form,
        "title": "Split a bill",
        "title_key": "splitTitle",
        "has_friends": Friend.objects.filter(user=request.user).exists(),
    })


@login_required
def friends_list(request):
    """My friends, with how much of my money is riding on each one."""
    rows = []
    for f in (Friend.objects.filter(user=request.user)
              .annotate(n=Count("share"), total=Sum("share__amount"))
              .order_by("name")):
        rows.append({
            "pk": f.pk,
            "name": f.name,
            "phone": f.phone,
            "share_count": f.n,
            "share_total_str": inr(f.total or Decimal("0")),
        })
    return render(request, "expenses/friends.html", {"friends": rows, "count": len(rows)})


@login_required
def friend_create(request):
    if request.method == "POST":
        form = FriendForm(request.POST)
        if form.is_valid():
            friend = form.save(commit=False)
            friend.user = request.user
            friend.save()
            return redirect("/expenses/friends/")
    else:
        form = FriendForm()
    return render(request, "expenses/friend_form.html", {"form": form, "title": "Add friend", "title_key": "addFriendTitle"})


@login_required
def friend_edit(request, pk):
    friend = get_object_or_404(Friend, pk=pk, user=request.user)
    if request.method == "POST":
        form = FriendForm(request.POST, instance=friend)
        if form.is_valid():
            form.save()
            return redirect("/expenses/friends/")
    else:
        form = FriendForm(instance=friend)
    return render(request, "expenses/friend_form.html", {
        "form": form, "title": "Edit friend", "title_key": "editFriendTitle", "friend": friend,
    })


@login_required
def friend_delete(request, pk):
    """Confirm on GET, delete on POST. Warns when the friend has shares."""
    friend = get_object_or_404(Friend, pk=pk, user=request.user)
    shares = list(friend.share_set.select_related("expense").all())
    share_total = sum((s.amount for s in shares), Decimal("0"))
    if request.method == "POST":
        friend.delete()
        return redirect("/expenses/friends/")
    return render(request, "expenses/friend_confirm_delete.html", {
        "friend": friend,
        "share_count": len(shares),
        "share_total_str": inr(share_total),
        "shares": [
            {"expense_pk": s.expense_id, "amount_str": inr(s.amount),
             "category": s.expense.category, "date": s.expense.date}
            for s in shares
        ],
    })


# ---------------- Day 20: API (DRF) ----------------

@login_required
def api_hello(request):
    """Plain Django JSON — no DRF."""
    return JsonResponse({"app": "Expense Tracker", "day": 20})


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def api_report(request):
    """Monthly report: /expenses/api/report/?month=2026-12 (default: this month)."""
    month = request.query_params.get("month")
    today = timezone.localdate()
    if month:
        try:
            year, mon = [int(x) for x in month.split("-")]
            if not (1 <= mon <= 12):
                raise ValueError
        except ValueError:
            return Response(
                {"error": "month format YYYY-MM avvali (ex: 2026-12)"}, status=400
            )
    else:
        year, mon = today.year, today.month

    exp = with_my_share(
        Expense.objects.filter(user=request.user, date__year=year, date__month=mon)
    )
    inc = Income.objects.filter(user=request.user, date__year=year, date__month=mon)
    income_total = inc.aggregate(t=Sum("amount"))["t"] or Decimal("0")
    expense_total = exp.aggregate(t=Sum("my_share"))["t"] or Decimal("0")
    by_category = list(
        exp.values("category").annotate(total=Sum("my_share"), n=Count("id")).order_by("-total")
    )
    return Response({
        "month": "%04d-%02d" % (year, mon),
        "total_income": _money(income_total),
        "total_expense": _money(expense_total),
        "balance": _money(income_total - expense_total),
        "by_category": [
            {"category": r["category"], "total": _money(r["total"]), "n": r["n"]}
            for r in by_category
        ],
    })


# ---------------- Day 22: ViewSets + router (full CRUD) ----------------

class IdempotentCreateMixin:
    """Day 25 Level 3 — a retried POST is safe.

    POST /api/expenses/?idempotent=1 with a client_id that already exists does
    not create a second row: it updates the existing one and answers 200.
    """

    def create(self, request, *args, **kwargs):
        cid = request.data.get("client_id")
        if cid and request.query_params.get("idempotent") == "1":
            existing = self.get_queryset().filter(client_id=cid).first()
            if existing:
                serializer = self.get_serializer(existing, data=request.data, partial=True)
                serializer.is_valid(raise_exception=True)
                serializer.save()
                return Response(serializer.data, status=status.HTTP_200_OK)
        return super().create(request, *args, **kwargs)


class ExpenseViewSet(IdempotentCreateMixin, viewsets.ModelViewSet):
    """list, create, retrieve, update, partial_update, destroy — all in one class.

    get_queryset filters by the logged-in user, so another user's pk is a 404.
    """

    serializer_class = ExpenseSerializer
    permission_classes = [IsAuthenticated]
    # Day 24 — filtering, search and ordering all happen in the database (WHERE / ORDER BY)
    filter_backends = [DjangoFilterBackend, SearchFilter, OrderingFilter]
    filterset_class = ExpenseFilter          # + date_from / date_to (Level 3)
    search_fields = ["note", "category", "tags__name"]   # tags too (Level 3)
    ordering_fields = ["date", "amount"]

    def get_queryset(self):
        qs = Expense.objects.filter(user=self.request.user).order_by("-date")
        if self.request.query_params.get("search"):
            qs = qs.distinct()          # tags__name is a join -> no duplicate rows
        return qs

    def perform_create(self, serializer):
        serializer.save(user=self.request.user)

    @action(detail=False, methods=["get"])
    def summary(self, request):
        """Day 22 Level 3 — Day 20's api_summary moved into the ViewSet."""
        qs = with_my_share(Expense.objects.filter(user=request.user))
        data = qs.aggregate(total=Sum("my_share"), count=Count("id"))
        totals = user_totals(request.user)
        return Response({
            "user": request.user.username,
            "total": _money(data["total"]),
            "count": data["count"],
            "total_income": _money(totals["total_income"]),
            "total_expense": _money(totals["total_expense"]),
            "balance": _money(totals["balance"]),
        })


class IncomeViewSet(IdempotentCreateMixin, viewsets.ModelViewSet):
    """Day 22 Level 1 — the same full CRUD for income.

    Day 23: paginated like every list (global PAGE_SIZE 5). Add ?paginate=offset
    or ?paginate=cursor to try the other two pagination styles (Level 3).
    """

    serializer_class = IncomeSerializer
    permission_classes = [IsAuthenticated]
    # Day 24 Level 1 — the same three tools on income
    filter_backends = [DjangoFilterBackend, SearchFilter, OrderingFilter]
    filterset_fields = {
        "source": ["exact"],
        "date": ["exact", "month", "year"],
        "amount": ["gte", "lte"],
    }
    search_fields = ["source"]
    ordering_fields = ["date", "amount"]

    @property
    def paginator(self):
        """DRF has no get_paginator hook — the paginator is built here instead."""
        if not hasattr(self, "_paginator"):
            style = self.request.query_params.get("paginate") if self.request else None
            if style == "offset":
                self._paginator = IncomeLimitOffsetPagination()
            elif style == "cursor":
                self._paginator = IncomeCursorPagination()
            else:
                self._paginator = self.pagination_class()
        return self._paginator

    def get_queryset(self):
        return Income.objects.filter(user=self.request.user).order_by("-date")

    def perform_create(self, serializer):
        serializer.save(user=self.request.user)


class CategoryViewSet(viewsets.ReadOnlyModelViewSet):
    """Day 22 Level 2 — categories are the same for everyone: read only."""

    serializer_class = CategorySerializer
    permission_classes = [IsAuthenticated]
    queryset = Category.objects.filter(is_active=True).order_by("name")


class BudgetViewSet(viewsets.ModelViewSet):
    """Day 22 Level 2 — my budgets, full CRUD, filtered to my own rows."""

    serializer_class = BudgetSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return Budget.objects.filter(user=self.request.user).select_related("category")

    def perform_create(self, serializer):
        serializer.save(user=self.request.user)
