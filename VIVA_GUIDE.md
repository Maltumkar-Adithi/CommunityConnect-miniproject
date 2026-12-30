# CommunityConnect — Viva & Presentation Guide (Backend & Database)

Use this sheet to explain your exact code clearly and confidently in your project review and viva.

---

## 1. 30-Second Introduction

> "CommunityConnect is a centralized web platform built with **Python, Flask, and SQLite** that helps local residents discover trusted services, receive **TF-IDF + cosine similarity** recommendations, submit and track service requests, and leave verified ratings. I developed the **backend and database layer**, including authentication, role-based access control, service CRUD, request lifecycle, verified reviews, and the JSON analytics API powering our Chart.js admin dashboard."

---

## 2. How Our 4 Database Tables Connect (`schema.sql`)

| Table | Purpose | Key Rules / Constraints |
|---|---|---|
| `users` | Accounts for customers, providers, and admins | `email UNIQUE`, `CHECK(role IN ('customer','provider','admin'))`, hashed passwords (`scrypt`) |
| `services` | Local service listings | `FOREIGN KEY(provider_id) -> users(user_id)`, `is_active` (`1` active / `0` hidden soft-delete) |
| `requests` | Bookings/requests between customers and services | Two Foreign Keys (`user_id`, `service_id`), `CHECK(status IN ('pending','accepted','completed','rejected'))` |
| `reviews` | Verified 1–5 star ratings and comments | `CHECK(rating BETWEEN 1 AND 5)`, `UNIQUE(user_id, service_id)` so one user has one review per service |

**Smart design decisions worth mentioning:**
- **`PRAGMA foreign_keys = ON`** in `db.py` — SQLite turns Foreign Key enforcement *off* by default, so we turn it on for every connection.
- **Soft delete (`is_active`)** — Deactivating a service hides it from search without destroying old request history or reviews.
- **UPSERT (`ON CONFLICT ... DO UPDATE`)** — When a customer submits a review again, SQLite cleanly updates their existing review instead of crashing with a duplicate error.

---

## 3. Security Practices Built Into `app.py`

1. **Password hashing** (`generate_password_hash` / `check_password_hash` with `scrypt`) — plain passwords are never stored.
2. **SQL injection prevention** — every query uses `?` placeholders instead of string concatenation.
3. **Role-based decorators** (`@login_required`, `@role_required(...)`) — customers cannot open `/admin`, `/services/new`, or `/api/analytics` (returns HTTP `403`).
4. **Ownership checks** — `can_manage_service()` blocks Provider A from editing or deactivating Provider B's listing or updating Provider B's requests.
5. **No admin self-signup** — `/register` only allows `customer` or `provider` (`ALLOWED_SIGNUP_ROLES`).
6. **POST-only destructive/state-changing actions** — `/logout`, `/services/<id>/toggle`, `/services/<id>/request`, `/requests/<id>/status`, and `/reviews/<id>/delete` reject `GET`.
7. **Generic login error** — shows `"Invalid email or password."` for both unknown emails and wrong passwords.
8. **Safe redirects** — `safe_redirect_target()` checks an allow-list (`next == "admin"`), never redirecting to arbitrary URLs.

---

## 4. How the AI Recommender Works (`recommender.py`)

1. Combines each service's `service_name` (repeated once for extra weight), `category`, `description`, and `area` into one text document.
2. Uses **`TfidfVectorizer(stop_words="english", ngram_range=(1, 2))`** to ignore common words (`the`, `is`, `to`) and score both single words and 2-word phrases (`computer tutor`, `home repair`).
3. Computes **`cosine_similarity`** between the user's requirement vector and every service vector.
4. Returns services with score `> 0.0`, sorted highest first.

> **Important viva point:** Cosine similarity (`0.00` to `1.00`) is a **text-ranking score**, **NOT** a probability or accuracy percentage. A score of `0.65` does not mean "65% accurate."

---

## 5. Top 18 Viva Questions & Crisp Answers

1. **What is Flask?** — A lightweight Python web framework that maps URLs (routes) to Python functions and renders Jinja2 HTML templates.
2. **Why did you choose SQLite?** — It is serverless, built into Python (`sqlite3`), stores data in one portable file (`instance/community_connect.db`), and supports full SQL with Foreign Keys and constraints.
3. **What is a virtual environment (`venv`)?** — An isolated Python folder that keeps this project's packages (`Flask`, `scikit-learn`) separate from the rest of the PC.
4. **How do you prevent SQL injection?** — Using parameterized queries (`?` placeholders) so user input is treated as data, never executable SQL.
5. **How are passwords protected?** — Hashed with `scrypt` via `werkzeug.security.generate_password_hash()` before saving to SQLite.
6. **What is a Foreign Key and why use `PRAGMA foreign_keys = ON`?** — A Foreign Key links one table to another's Primary Key; SQLite ignores Foreign Keys unless `PRAGMA foreign_keys = ON` is run on each connection.
7. **What is `sqlite3.Row`?** — A row factory that lets you access columns by name (`user["email"]`) instead of numeric index (`user[2]`).
8. **What is a Flask `session`?** — A cryptographically signed browser cookie (signed with `SECRET_KEY`) that remembers `user_id`, `user_name`, `role`, and `area` across page loads.
9. **What is a decorator (`@login_required`)?** — A wrapper function placed above a route that runs a check before the route executes (redirecting logged-out users or returning `403`).
10. **What is the Post/Redirect/Get pattern?** — After a successful `POST` form submit, we redirect to a `GET` page so refreshing the browser doesn't submit the form twice.
11. **What is a soft delete?** — Setting `is_active = 0` instead of `DELETE FROM services`, preserving historical requests and reviews.
12. **How do you prevent fake reviews?** — Customers can submit a review only if they have a `completed` request for that exact service in the `requests` table.
13. **Why did you use `UNIQUE(user_id, service_id)` on `reviews`?** — So each customer can have only one review per service, updated cleanly with SQLite `ON CONFLICT ... DO UPDATE`.
14. **How does the admin chart dashboard get its data?** — JavaScript calls `GET /api/analytics` (protected by `@role_required("admin")`), receives JSON from `analytics.py`, and renders a bar chart and doughnut chart using **Chart.js**.
15. **What is TF-IDF?** — Term Frequency–Inverse Document Frequency: gives higher weight to important, distinctive words in a description and lower weight to words that appear everywhere.
16. **What is cosine similarity?** — Measures the cosine of the angle between two TF-IDF vectors (from `0` = no shared terms to `1` = identical term direction).
17. **What are the project's limitations?** — Relies on description text quality, no live GPS distance calculation, no real-time notifications or provider background verification yet.
18. **What are future enhancements?** — Location-based search, provider verification badges, email/SMS notifications, multilingual support (e.g., Telugu), and semantic embeddings for smarter matching.
