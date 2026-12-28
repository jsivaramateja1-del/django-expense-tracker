import calendar
import csv
from datetime import timedelta
from decimal import Decimal

from django.contrib.auth.decorators import login_required, permission_required
from django.core.paginator import Paginator
from django.db.models import Count, Max, Sum
from django.http import HttpResponse, JsonResponse
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from .forms import BudgetForm, ExpenseForm, IncomeForm, SplitBillForm
from .models import Budget, Expense, Income
from .services import split_expense

EXPENSES_PER_PAGE = 10

MONTH_BUDGET = Decimal("6000")
BUDGETS = {"Food": Decimal("3000"), "Travel": Decimal("500"), "Bills": Decimal("2500")}
ICON = {"Food": "🍔", "Travel": "✈️", "Bills": "💡"}
BG = {"Food": "var(--coral)", "Travel": "var(--sky)", "Bills": "var(--amber)"}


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


def _summary(user):
    today = timezone.localdate()
    month = Expense.objects.filter(user=user, date__year=today.year, date__month=today.month)
    spent = month.aggregate(t=Sum("amount"))["t"] or Decimal("0")
    by = {c: Decimal("0") for c in BUDGETS}
    for row in month.values("category").annotate(t=Sum("amount")):
        if row["category"] in by:
            by[row["category"]] = row["t"] or Decimal("0")

    days_in_month = calendar.monthrange(today.year, today.month)[1]
    days_left = days_in_month - today.day + 1
    left = max(MONTH_BUDGET - spent, Decimal("0"))
    safe = left / days_left if days_left else left
    pct_left = float((MONTH_BUDGET - spent) / MONTH_BUDGET * 100)

    over = spent > MONTH_BUDGET
    if over:
        mood = "over"
    elif pct_left > 50:
        mood = "happy"
    elif pct_left >= 20:
        mood = "worried"
    else:
        mood = "shocked"

    streak = _streak(user)

    cats = []
    rows = []
    for c in BUDGETS:
        pct = int(round(float(by[c]) / float(spent) * 100)) if spent else 0
        cats.append({
            "name": c, "icon": ICON[c], "bg": BG[c],
            "amount": inr(by[c]), "pct": pct,
        })
        limit = BUDGETS[c]
        is_over = by[c] > limit
        rows.append({
            "name": c, "icon": ICON[c], "bg": BG[c],
            "spent_str": inr(by[c]), "limit_str": inr(limit),
            "pct": min(100, int(float(by[c]) / float(limit) * 100)),
            "over": is_over,
            "over_str": inr(by[c] - limit) if is_over else "",
        })

    return {
        "today": today,
        "month_label": today.strftime("%B %Y"),
        "spent": spent, "by": by,
        "spent_str": inr(spent),
        "left_str": inr(left),
        "safe_str": inr(safe, 0),
        "food_left_str": inr(max(BUDGETS["Food"] - by["Food"], Decimal("0"))),
        "days_left": days_left,
        "month_pct": min(100, int(float(spent) / float(MONTH_BUDGET) * 100)),
        "mood": mood,
        "over": over,
        "over_str": inr(spent - MONTH_BUDGET) if over else "",
        "streak": streak,
        "streak_line": "Keka! %d rojulu" % streak,
        "cats": cats,
        "rows": rows,
    }


def user_totals(user):
    """Total income, total expense and balance for one user (reused by the list page and the API)."""
    expense_total = Expense.objects.filter(user=user).aggregate(t=Sum("amount"))["t"] or Decimal("0")
    income_total = Income.objects.filter(user=user).aggregate(t=Sum("amount"))["t"] or Decimal("0")
    return {
        "total_income": income_total,
        "total_expense": expense_total,
        "balance": income_total - expense_total,
    }


@login_required
def expense_list(request):
    qs = (Expense.objects.filter(user=request.user)
          .select_related("user").prefetch_related("tags").order_by("-date"))
    category = request.GET.get("category")
    if category:
        qs = qs.filter(category__iexact=category)
    if request.GET.get("month") == "this":
        today = timezone.localdate()
        qs = qs.filter(date__year=today.year, date__month=today.month)

    expenses = []
    for e in qs:
        expenses.append({
            "pk": e.pk,
            "category": e.category,
            "note": e.note,
            "date": e.date,
            "amount": inr(e.amount),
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
    by_category = (mine.values("category")
                   .annotate(total=Sum("amount"), n=Count("id"))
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
        "note_kind": "over" if ctx["over"] else "left",
        "note": ("Budget daatindi — over by %s" % ctx["over_str"]) if ctx["over"]
                else ("Ee nela inka %s undi ÷ %d rojulu" % (ctx["left_str"], ctx["days_left"])),
        "buddy_line": "Mastu paisal unnai",
    })
    return render(request, "expenses/expense_list.html", ctx)


@login_required
def expense_detail(request, pk):
    expense = get_object_or_404(Expense, pk=pk, user=request.user)
    return render(request, "expenses/expense_detail.html", {
        "expense": expense,
        "amount_str": inr(expense.amount),
        "icon": ICON.get(expense.category, "💸"),
        "bg": BG.get(expense.category, "var(--lime)"),
    })


@login_required
def expense_category(request, name):
    """All of this user's expenses in one category, with the total."""
    qs = (Expense.objects.filter(user=request.user, category__iexact=name)
          .order_by("-date"))
    expenses = []
    for e in qs:
        expenses.append({
            "pk": e.pk,
            "category": e.category,
            "note": e.note,
            "date": e.date,
            "amount": inr(e.amount),
            "icon": ICON.get(e.category, "💸"),
            "bg": BG.get(e.category, "var(--lime)"),
        })
    total = qs.aggregate(t=Sum("amount"))["t"] or Decimal("0")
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
    month_exp = Expense.objects.filter(user=request.user,
                                       date__year=today.year, date__month=today.month)
    month_inc = Income.objects.filter(user=request.user,
                                      date__year=today.year, date__month=today.month)

    income_total = month_inc.aggregate(t=Sum("amount"))["t"] or Decimal("0")
    expense_total = month_exp.aggregate(t=Sum("amount"))["t"] or Decimal("0")
    balance = income_total - expense_total

    by_category = (month_exp.values("category")
                   .annotate(total=Sum("amount"), n=Count("id"))
                   .order_by("-total"))

    spent_by_category = {
        row["category"]: row["t"] or Decimal("0")
        for row in month_exp.values("category").annotate(t=Sum("amount"))
    }

    alerts = []
    for b in (Budget.objects.filter(user=request.user).select_related("category")
              .filter(category__is_active=True)):
        spent = spent_by_category.get(b.category.name, Decimal("0"))
        pct = int(round(float(spent) / float(b.limit) * 100)) if b.limit else 0
        alerts.append({
            "name": b.category.name,
            "icon": b.category.icon,
            "color": b.category.color,
            "spent_str": inr(spent),
            "limit_str": inr(b.limit),
            "pct": pct,
            "pct_clamped": min(100, pct),
            "warn": pct >= 80 and pct < 100,
            "over": pct >= 100,
        })

    biggest = month_exp.aggregate(m=Max("amount"))["m"] or Decimal("0")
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
    """Confirm on GET, delete only on POST (Day 17)."""
    expense = get_object_or_404(Expense, pk=pk, user=request.user)
    if request.method == "POST":
        expense.delete()
        if request.headers.get("x-requested-with") == "XMLHttpRequest":
            return JsonResponse({"ok": True})
        return redirect("/expenses/")
    return render(request, "expenses/expense_confirm_delete.html", {
        "expense": expense,
        "amount_str": inr(expense.amount),
        "icon": ICON.get(expense.category, "💸"),
        "bg": BG.get(expense.category, "var(--lime)"),
    })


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
    qs = (Expense.objects.filter(user=request.user,
                                 date__year=today.year, date__month=today.month)
          .order_by("date"))
    response = HttpResponse(content_type="text/csv")
    response["Content-Disposition"] = 'attachment; filename="report.csv"'
    writer = csv.writer(response)
    writer.writerow(["date", "category", "note", "amount"])
    for e in qs:
        writer.writerow([e.date, _csv_safe(e.category), _csv_safe(e.note), e.amount])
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
            return redirect("/expenses/")
    else:
        form = ExpenseForm()
    return render(request, "expenses/expense_form.html", {"form": form, "title": "Add Expense"})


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
        "form": form, "title": "Edit expense", "expense": expense,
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
    return render(request, "expenses/income_form.html", {"form": form, "title": "Add income"})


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
        "form": form, "title": "Edit income", "income": income,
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
    return render(request, "expenses/budget_form.html", {"form": form, "title": "Add budget"})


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
            return redirect(f"/expenses/{expense.pk}/")
    else:
        form = SplitBillForm(user=request.user)
    return render(request, "expenses/split_form.html", {"form": form, "title": "Split a bill"})


# ---------------- Day 20: API (DRF) ----------------

@login_required
def api_hello(request):
    """Plain Django JSON — no DRF."""
    return JsonResponse({"app": "Expense Tracker", "day": 20})


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def api_summary(request):
    """Summary of your expenses, income and balance."""
    qs = Expense.objects.filter(user=request.user)
    data = qs.aggregate(total=Sum("amount"), count=Count("id"))
    totals = user_totals(request.user)
    return Response({
        "user": request.user.username,
        "total": data["total"] or 0,
        "count": data["count"],
        "total_income": totals["total_income"],
        "total_expense": totals["total_expense"],
        "balance": totals["balance"],
    })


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

    exp = Expense.objects.filter(user=request.user, date__year=year, date__month=mon)
    inc = Income.objects.filter(user=request.user, date__year=year, date__month=mon)
    income_total = inc.aggregate(t=Sum("amount"))["t"] or Decimal("0")
    expense_total = exp.aggregate(t=Sum("amount"))["t"] or Decimal("0")
    by_category = list(
        exp.values("category").annotate(total=Sum("amount"), n=Count("id")).order_by("-total")
    )
    return Response({
        "month": "%04d-%02d" % (year, mon),
        "total_income": income_total,
        "total_expense": expense_total,
        "balance": income_total - expense_total,
        "by_category": by_category,
    })

