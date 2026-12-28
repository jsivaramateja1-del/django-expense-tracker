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
| `/expenses/friends/` | Friends: list, add, edit, delete (warns about shares) |
| `/expenses/category/<name>/` | Category page |

## Environment variables

| Variable | Default | Meaning |
|---|---|---|
| `DJANGO_DEBUG` | `0` | `1` = local development (debug toolbar, DEBUG on) |
| `DJANGO_SECRET_KEY` | – | required when DEBUG is off; set a long random value |
| `DJANGO_ALLOWED_HOSTS` | `localhost,127.0.0.1` | comma separated host names |
| `DJANGO_HTTPS` | `0` | `1` = site is served over HTTPS: SSL redirect, secure cookies, 1-hour HSTS |
| `DJANGO_SEED_PASSWORD` | – | password for the sample user of `manage.py seed`; empty = generated and printed once |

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

## Security notes

- **Rate limiting** — `users/ratelimit.py` counts POST attempts per path + IP in Django's cache:

  | Path | Limit |
  |---|---|
  | `/accounts/login/` | 10 attempts / 5 min |
  | `/admin/login/` | 10 attempts / 5 min |
  | `/accounts/signup/` | 10 attempts / 5 min |
  | `/accounts/password_reset/` | 5 attempts / 10 min |

  Over the limit the app returns `429` with a `Retry-After` header. A successful login or signup
  clears the counter.
  The default cache is **LocMemCache**: the counter lives inside each worker process, so with
  several gunicorn workers every worker counts on its own, and a restart wipes the counters.
  For a real limit across workers/servers point `CACHES` at Redis or Memcached. The IP is
  `REMOTE_ADDR` (no `X-Forwarded-For`, which a client can fake).
- **Secrets** come from the environment (see the table above); `.env` is ignored by Git.
- **Static files** — Bootstrap CSS and the three web fonts are served from `expenses/static/`
  (`vendor/`, `fonts/`); the pages load no third-party CDN.
- **CSV export** escapes cells that start with `=`, `+`, `-`, `@`, tab or CR.

## Tests

```bash
set DJANGO_DEBUG=1
python manage.py test
```

42 tests: access control (cross-user 404/403, own delete, API), calculations (inr, totals,
split shares, month boundaries in Asia/Kolkata), validation, CSV escaping, rate limiting,
pagination, isolation for friends/shares/budgets, local static assets.

## Deploy

See [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md) — environment variables, `migrate`,
`grant_delete_perms`, `collectstatic`, `check --deploy` and rollback.

## Seed data

```bash
set DJANGO_DEBUG=1
python manage.py seed
```

`seed` refuses to run when DEBUG is off. It takes the sample user's password from
`DJANGO_SEED_PASSWORD`; if that is empty it generates one and prints it once.

## Navigation

The header has the ₹ logo + "Paisal Eda?" at every width and a ☰ **Menu** button that opens a side
drawer with every page, grouped:

- **Expenses** — Home, Add expense, Split a bill, Friends
- **Money** — Income, Add income, Budgets, Add budget, Report, Export CSV (only with the permission)
- **Account** — Password, language, theme, Admin (staff only), Logout

On desktop the main links (Home, Income, Report) also sit in the header. On phones the bottom nav
shows Home, Income, Add, Report. The drawer closes with ✕, Escape or an outside tap; focus stays
inside it while open and returns to the Menu button on close.
