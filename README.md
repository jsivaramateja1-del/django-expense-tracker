# Paisal Eda? — PaisalEda

A student expense tracker built with Django 6.1 (following the Eknal 30 Days Django series).

**Tagline:** Nee paisal ekkadiki poyinayo chudu

## What is inside

- `expenses/models.py` — Expense, Income, Category, Budget, Tag, Friend
- `expenses/admin.py` — admin registration for all models
- `expenses/views.py`, `expenses/urls.py` — function views and class-based views
- `expenses/templates/` — `base.html`, `expense_list.html`, `expense_detail.html`, `expense_category.html`
- `ui/expense-tracker-ui-demo.html` — self-contained interactive UI prototype
  (light/dark theme, Tenglish/English toggle, money buddy, badges, savings goal jar, split a bill)

## Run locally

```bash
python -m venv venv
venv\Scripts\activate
pip install django
python manage.py migrate
python manage.py runserver
```

Open http://127.0.0.1:8000/expenses/ and http://127.0.0.1:8000/admin/

## UI demo

Open `ui/expense-tracker-ui-demo.html` in a browser — no server needed.
