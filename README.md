# Job Application Tracker

Track every job you apply for: the company, where each application stands, and your interviews. Search and filter your list, see a dashboard, and keep your data private to your own account.

**Stack (and nothing else):** Python · Django · REST API (plain Django JSON views) · MySQL · JavaScript · HTML/CSS

- No React, no Django REST Framework, no npm packages, no CSS framework.
- The pages are Django templates. Vanilla JavaScript (ES modules) loads the data from the JSON API.
- Login is a normal Django session (HttpOnly cookie) with CSRF protection.

## What it does

- **Accounts** – register, log in by email, log out, edit your name, change your password (other devices are signed out).
- **Private data** – every query starts from the logged-in user's own rows. Someone else's record is a 404 (never 403), so ids can't be probed.
- **Applications** – create, edit, delete. Eight statuses (Wishlist → Applied → Screening → Interviewing → Offer → Accepted / Rejected / Withdrawn), work mode, salary range, source, link, notes.
- **Status timeline** – every status change is recorded with its time.
- **Companies** – created automatically when you type a new name, or managed on their own page. One name per user, case-insensitive. A company that still has applications can't be deleted.
- **Interviews** – type, status, date and time, interviewer, location, notes.
- **Search and filters** – search title, company, location, source and notes (all words must match); filter by status and work mode; sort; paginate. All of it lives in the URL, so refresh, the Back button and shared links work.
- **Dashboard** – totals, active count, offers, upcoming interviews, applications by status, applications per month, recent applications.

## Layout

```
job-application-tracker/
├── manage.py
├── requirements.txt        Django, mysqlclient, python-dotenv, gunicorn
├── .env.example            copy to .env
├── docker-compose.yml      MySQL only (optional)
├── config/                 settings, root urls, wsgi/asgi
├── core/                   JSON helpers (@api, pagination, validation), login throttle
├── accounts/               email User model, auth API (register/login/logout/me/change-password)
├── tracker/                models, forms (validation), queries (search/filter/order), JSON API, seed command
├── web/
│   ├── views.py, urls.py   the pages (guarded by login)
│   ├── templates/web/      HTML
│   └── static/
│       ├── css/styles.css
│       └── js/
│           ├── lib/        api.js, dom.js, ui.js, format.js, validate.js, util.js
│           └── pages/      one small module per page
├── jstests/                front-end unit tests (Node's built-in test runner)
├── scripts/smoke_test.py   end-to-end check against a running server
└── package.json            only so `npm test` works; no dependencies
```

## Running it

You need **Python 3.11+**, **MySQL 8** (or MariaDB 10.5+) and, for the JavaScript tests only, **Node 22+**.

### 1. Database

With Docker:

```bash
docker compose up -d db
```

Or in your own MySQL (as an admin user):

```sql
CREATE DATABASE jobtracker CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE USER 'jobtracker'@'localhost' IDENTIFIED BY 'jobtracker';
GRANT ALL PRIVILEGES ON *.* TO 'jobtracker'@'localhost';
```

(Django's test runner creates a temporary database, so the user needs rights beyond `jobtracker`. For a stricter setup grant `ALL ON jobtracker.*` and `ALL ON test_jobtracker.*`.)

The `utf8mb4_unicode_ci` collation matters: it makes name comparisons case-insensitive, which the "one company name per user" rule relies on.

### 2. Backend and pages

```bash
python -m venv .venv
source .venv/bin/activate            # Windows: .venv\Scripts\activate
pip install -r requirements.txt

cp .env.example .env                 # Windows: copy .env.example .env
python manage.py migrate
python manage.py seed_demo           # optional: demo@example.com / Demo-pass-2026!
python manage.py runserver
```

Open http://127.0.0.1:8000. `mysqlclient` needs the MySQL client headers to install: on Debian/Ubuntu `sudo apt install default-libmysqlclient-dev build-essential pkg-config`; on macOS `brew install mysql-client pkg-config`; on Windows a prebuilt wheel is normally used.

With `DJANGO_DEBUG=False` the app refuses to start unless `DJANGO_SECRET_KEY` is set. That is intentional.

## Tests

```bash
python manage.py test                         # 167 tests, run against MySQL
npm test                                      # 33 front-end unit tests (Node 22+, nothing to install)
python scripts/smoke_test.py http://127.0.0.1:8000   # 27 end-to-end checks against a running server
```

Backend tests cover: registration rules, login (identical error for wrong email and wrong password), sessions, logout, password change (revokes other sessions), the login throttle, CSRF, open-redirect protection, ownership isolation on every endpoint, validation, search / filters / ordering / pagination (including stable paging when values tie), status history, company reuse, interview rules, every dashboard number, and a check that the JavaScript choice lists match the models.

Front-end unit tests cover the API client (CSRF header, errors, 401 redirect, network failure, aborts), date and number formatting, URL state, debounce, and the browser-side validation rules.

## API

All endpoints are under `/api/`, send and return JSON, and need a logged-in session (and the `X-CSRFToken` header on writes) unless noted. Errors look like `{"detail": "...", "errors": {"field": ["..."]}}`.

| Method | Path | Notes |
|---|---|---|
| POST | `/auth/register/` | public; body `first_name, last_name, email, password, password_confirm`; signs you in |
| POST | `/auth/login/` | public; body `email, password, next?`; returns `user` and a safe `next` |
| POST | `/auth/logout/` | 204 |
| GET / PATCH | `/auth/me/` | profile (names only are editable) |
| POST | `/auth/change-password/` | body `current_password, new_password, new_password_confirm` |
| GET / POST | `/applications/` | `?search=` `?status=` (repeatable) `?work_mode=` `?company=` `?source=` `?applied_after=` `?applied_before=` `?active=true/false` `?ordering=` `?page=` `?page_size=` |
| GET / PATCH / PUT / DELETE | `/applications/{id}/` | send `company` (an id) or `company_name` (text) |
| GET | `/applications/{id}/history/` | status timeline |
| GET / POST | `/companies/` | `?search=` `?industry=` `?ordering=name,created_at,application_count` |
| GET / PATCH / PUT / DELETE | `/companies/{id}/` | 409 if it still has applications |
| GET / POST | `/interviews/` | `?application=` `?status=` `?kind=` `?upcoming=true/false` `?search=` |
| GET / PATCH / PUT / DELETE | `/interviews/{id}/` | |
| GET | `/stats/` | dashboard numbers |

Lists return `{count, page, page_size, total_pages, next, previous, results}`. `page_size` defaults to 10 (max 100); a page past the end is a 404. Orderings accept an optional `-` prefix; empty values always sort last, and `id` is the final tie-breaker. `PUT` behaves like `PATCH`: send only what changes.

Status codes: 200, 201, 204, 400 (validation), 401 (not logged in), 403 (missing CSRF token), 404, 405, 409 (company has applications), 429 (too many login attempts).

## Design notes

- **Auth:** Django sessions. The session cookie is HttpOnly and SameSite=Lax, so page scripts can't read it. Changing the password invalidates every other session automatically. Login and register share a limit of 20 requests per minute per client (`AUTH_THROTTLE_LIMIT`).
- **Access control:** each list/detail view builds its queryset from `request.user`. Foreign keys sent by a client (company, application) are checked against the user's own rows.
- **Validation:** plain Django forms. Updates merge the stored values with what was sent and validate the result, so rules like "salary max ≥ min" always see the whole record.
- **XSS:** the JavaScript builds the page with `createElement` and `textContent` and never uses `innerHTML`, so a job title like `<img onerror=…>` is shown as text.
- **Dates:** everything is stored in UTC (`TIME_ZONE = "UTC"`, so MySQL needs no time-zone tables) and shown in the visitor's own zone. A date picked in the form is the visitor's local date; an application created through the API without an applied date gets the server's (UTC) date.
- **Pagination stability:** ordering always ends with `id` and puts empty values last (MySQL otherwise puts NULLs first on ascending order).
- **Login throttle:** counts live in Django's cache, which is per process by default. Behind several gunicorn workers, point `CACHES` at Memcached or Redis for a strict shared limit.

## Production notes

- Set `DJANGO_DEBUG=False`, a real `DJANGO_SECRET_KEY`, `DJANGO_ALLOWED_HOSTS`, and `DJANGO_HTTPS=True` behind TLS. Add `CSRF_TRUSTED_ORIGINS=https://your.domain` if a proxy is in front.
- Run `python manage.py collectstatic` and serve `staticfiles/` at `/static/` from Nginx (Django does not serve static files when `DEBUG` is off). Run the app with `gunicorn config.wsgi`.
- `python manage.py check --deploy` reports two optional HSTS settings (`SECURE_HSTS_INCLUDE_SUBDOMAINS`, `SECURE_HSTS_PRELOAD`). They are left off on purpose because they affect every subdomain of your domain; turn them on if that is what you want.
- `python manage.py createsuperuser` gives access to `/admin/`.
