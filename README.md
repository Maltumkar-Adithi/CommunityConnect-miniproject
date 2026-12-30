# CommunityConnect

**Smart Community Help and Service Recommendation Platform** built with **Python, Flask, SQLite, scikit-learn (TF-IDF + Cosine Similarity), Bootstrap 5, and Chart.js**.

## Features Completed

- **Authentication & Role-Based Access** — Registration, login, logout, `scrypt` password hashing, Flask session guards (`@login_required`, `@role_required`), three roles (`customer`, `provider`, `admin`).
- **Service Management (CRUD)** — Create, edit, and soft-delete (`is_active`) services with strict ownership checks.
- **Search & Filtering** — Keyword search (`LIKE` with `?` placeholders) plus category and area dropdown filters.
- **AI Recommendation Engine (`recommender.py`)** — Real **TF-IDF + Cosine Similarity** (`scikit-learn`, unigrams + bigrams, English stopword removal) ranking the closest active services.
- **Service Requests & Dashboards** — Customers submit requests (duplicate pending guard) and track statuses; providers manage listings and update statuses (`pending` → `accepted` → `completed` / `rejected`).
- **Verified Ratings & Reviews** — Customers who have a `completed` request for a service can submit/update a 1–5 star review (SQLite `UPSERT` with `UNIQUE(user_id, service_id)`). Admins can moderate/delete reviews.
- **Admin Analytics Dashboard** — Bootstrap 5 UI with **Chart.js** bar and doughnut charts powered by the admin-only JSON endpoint `GET /api/analytics`.
- **Custom Error Pages** — Friendly `403`, `404`, and `500` views.

## Quick Start (Windows PowerShell)

```powershell
cd "D:\Mini Project sem 7th\community_connect"
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
python init_db.py
python app.py
```

Open `http://127.0.0.1:5000` in your browser.

## Sample Login Accounts

| Role | Email | Password |
|---|---|---|
| Admin | `admin@communityconnect.local` | `admin123` |
| Provider | `ravi@provider.local` | `provider123` |
| Provider | `ananya@provider.local` | `provider123` |
| Provider | `meera@provider.local` | `provider123` |
| Customer | `arjun@user.local` | `user123` |
| Customer | `lakshmi@user.local` | `user123` |

## Push to GitHub (Team Collaboration)

1. Create an empty repository named `community-connect` on GitHub (do **not** initialize with README).
2. Run these commands inside `D:\Mini Project sem 7th\community_connect`:

```powershell
git add .
git commit -m "Complete CommunityConnect MVP with Flask, SQLite, TF-IDF, Reviews & Charts"
git branch -M main
git remote add origin https://github.com/<YOUR-USERNAME>/community-connect.git
git push -u origin main
```

`.gitignore` automatically skips `venv/`, `__pycache__/`, `.env`, and `instance/*.db` so each teammate creates their own clean local database using `python init_db.py`.

## Project Files

- `app.py` — Main Flask routes, authentication decorators, validation, and error handlers
- `db.py` — SQLite connection helper (`PRAGMA foreign_keys = ON`, `sqlite3.Row`, `get_active_services()`)
- `schema.sql` — Normalized 4-table SQLite schema (`users`, `services`, `requests`, `reviews`)
- `init_db.py` — Idempotent setup & sample data script
- `recommender.py` — TF-IDF + cosine similarity recommendation engine
- `analytics.py` — SQL aggregation summary for `/admin` and `/api/analytics`
- `templates/` — Bootstrap 5 + Jinja2 HTML pages (and Chart.js on `admin.html`)
- `VIVA_GUIDE.md` — Beginner-friendly explanation & Q&A for project review and viva
