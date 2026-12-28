# Paisal Eda? — PaisalEda

A student expense tracker built with Django 6.1 (following the Eknal 30 Days Django series).

**Tagline:** Nee paisal ekkadiki poyinayo chudu

## What is inside

- `expenses/models.py` — Expense, Income, Category, Budget, Tag, Friend
- `expenses/admin.py` — admin registration for all models
- `expenses/views.py`, `expenses/urls.py` — function views and class-based views
- `expenses/templates/` — `base.html`, `expense_list.html`, `expense_detail.html`,
  `expense_category.html`, `income_list.html`, `income_detail.html`, `budgets.html`
- `ui/expense-tracker-ui-demo.html` — self-contained interactive UI prototype
  (light/dark theme, Tenglish/English toggle, money buddy, badges, savings goal jar, split a bill)

## Pages

| URL | What it shows |
|---|---|
| `/expenses/` | Month summary, category split, budget bars, expense list |
| `/expenses/?category=Food` | Filtered by category |
| `/expenses/?month=this` | Only this month's expenses |
| `/expenses/<pk>/` | One expense (404 if missing) |
| `/expenses/income/` | Income list |
| `/expenses/income/<pk>/` | One income |
| `/expenses/budgets/` | Budgets with category icon + limit |
| `/expenses/category/<name>/` | Category page |

## Environment variables

| Variable | Default | Meaning |
|---|---|---|
| `DJANGO_DEBUG` | `0` | `1` = local development (debug toolbar, DEBUG on) |
| `DJANGO_SECRET_KEY` | – | required when DEBUG is off; set a long random value |
| `DJANGO_ALLOWED_HOSTS` | `localhost,127.0.0.1` | comma separated host names |
| `DJANGO_HTTPS` | `0` | `1` = site is served over HTTPS: SSL redirect, secure cookies, 1-hour HSTS |

## Run locally

```bash
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
python manage.py migrate
set DJANGO_DEBUG=1
python manage.py runserver
```

Open http://127.0.0.1:8000/expenses/ and http://127.0.0.1:8000/admin/

The Django Debug Toolbar shows on every page (DEBUG + `127.0.0.1` only) — use its SQL panel
to check query counts.

## UI demo

Open `ui/expense-tracker-ui-demo.html` in a browser — no server needed.
