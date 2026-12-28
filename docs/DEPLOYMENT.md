# Deployment checklist

Written for a typical Python host (Render, Railway, PythonAnywhere, a VPS with gunicorn).
The app is plain Django 6.1 + SQLite; there is no paid service in this list.

## 1. Environment variables

Set these in the host's dashboard (never in the repo):

| Variable | Value on the server |
|---|---|
| `DJANGO_DEBUG` | `0` (or leave it unset — the default is off) |
| `DJANGO_SECRET_KEY` | a new long random value: `python -c "import secrets; print(secrets.token_urlsafe(64))"` |
| `DJANGO_ALLOWED_HOSTS` | your domain(s), comma separated, e.g. `myapp.example.com` |
| `DJANGO_HTTPS` | `1` when the host terminates HTTPS for you (most do) |

The old secret key was in the Git history — do not reuse it.

## 2. Install and build

```bash
pip install -r requirements.txt
python manage.py migrate
python manage.py collectstatic --noinput
python manage.py check --deploy
```

`collectstatic` writes to `staticfiles/` and WhiteNoise serves it; no extra web server config.
`check --deploy` should show only `mail.E001` (console email on purpose) and
`security.W021` (HSTS preload off on purpose).

## 3. Permissions for existing users (only if the database already has users)

```bash
python manage.py grant_delete_perms
```

New signups get the two delete permissions automatically.

## 4. Start the app

```bash
gunicorn tracker.wsgi:application --bind 0.0.0.0:$PORT
```

(Any WSGI server works. SQLite needs one worker with a persistent disk; for more than a
handful of users move to Postgres — that is a database change, so do it as its own step.)

## 5. After the first deploy — check by hand

- `/accounts/login/` loads, the fonts and Bootstrap come from `/static/` (no CDN requests).
- Sign up → `/expenses/` shows the starter data.
- Add, edit, delete an expense.
- 11 wrong logins in a row → 429 page.
- `/admin/` login works for a superuser.

## 6. Rollback

1. Redeploy the previous release from the host's "deployments" list (or check out the previous tag/commit).
2. Migrations: `0004` only adds validators and a unique constraint on `Budget(user, category)`.
   To undo it: `python manage.py migrate expenses 0003`.
3. Static files: `python manage.py collectstatic --noinput` after the rollback (the manifest is hashed).
4. Environment variables are unchanged by a rollback.

## 7. What is not set up

- Real email: `MAILERS` uses the console backend, so password reset links are printed to the server log.
  Swap in SMTP when you are ready.
- A shared cache: the rate limiter uses LocMemCache (per worker process). With several workers each
  counts on its own — point `CACHES` at Redis/Memcached if that matters.
