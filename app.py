import os
import sqlite3
from functools import wraps
from flask import (
    Flask,
    abort,
    flash,
    jsonify,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from werkzeug.security import check_password_hash, generate_password_hash
import analytics
import db
import recommender

# Create the main Flask application object.
# __name__ tells Flask where to find templates and static files.
app = Flask(__name__)

# SECRET_KEY is used by Flask to safely sign login sessions and flash messages.
# In real projects, set SECRET_KEY as an environment variable.
app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "dev-secret-change-in-production")

# Connect our SQLite helper so connections close cleanly after every request.
db.init_app(app)

# Safety allow-lists used across validation checks.
ALLOWED_SIGNUP_ROLES = {"customer", "provider"}
SERVICE_CATEGORIES = [
    "Home Repair",
    "Education",
    "Tech Help",
    "Cleaning",
    "Care & Support",
    "Errands",
    "Other",
]
VALID_REQUEST_STATUSES = ("pending", "accepted", "completed", "rejected")


# ---------------------------------------------------------------------------
# Reusable Helpers & Security Decorators
# ---------------------------------------------------------------------------

def login_required(view):
    """Decorator that redirects logged-out users to the login page."""
    @wraps(view)
    def wrapped_view(*args, **kwargs):
        if "user_id" not in session:
            flash("Please log in to continue.", "info")
            return redirect(url_for("login"))
        return view(*args, **kwargs)
    return wrapped_view


def role_required(*allowed_roles):
    """Decorator that allows only logged-in users with a matching role."""
    def decorator(view):
        @wraps(view)
        def wrapped_view(*args, **kwargs):
            if "user_id" not in session:
                flash("Please log in to continue.", "info")
                return redirect(url_for("login"))
            if session.get("role") not in allowed_roles:
                abort(403)
            return view(*args, **kwargs)
        return wrapped_view
    return decorator


def get_service_or_404(service_id):
    """Fetch one service with its provider's name, or return HTTP 404."""
    conn = db.get_db()
    service = conn.execute(
        """
        SELECT s.*, u.name AS provider_name
        FROM services s
        JOIN users u ON u.user_id = s.provider_id
        WHERE s.service_id = ?
        """,
        (service_id,),
    ).fetchone()
    if service is None:
        abort(404)
    return service


def can_manage_service(service):
    """Return True if the logged-in user is the service owner or an admin."""
    return (
        session.get("role") == "admin"
        or service["provider_id"] == session.get("user_id")
    )


def safe_redirect_target():
    """Choose a safe redirect after POST actions (never trust arbitrary URLs)."""
    if request.form.get("next") == "admin" and session.get("role") == "admin":
        return url_for("admin_panel")
    return url_for("dashboard")


# ---------------------------------------------------------------------------
# Public Pages & Service Discovery
# ---------------------------------------------------------------------------

@app.route("/")
def home():
    """Render the home page with up to 6 featured active services."""
    conn = db.get_db()
    featured_services = conn.execute(
        """
        SELECT s.service_id, s.service_name, s.category, s.description, s.area,
               u.name AS provider_name,
               ROUND(AVG(rv.rating), 1) AS avg_rating,
               COUNT(rv.review_id) AS review_count
        FROM services s
        JOIN users u ON u.user_id = s.provider_id
        LEFT JOIN reviews rv ON rv.service_id = s.service_id
        WHERE s.is_active = 1
        GROUP BY s.service_id
        ORDER BY s.service_id DESC
        LIMIT 6
        """
    ).fetchall()
    return render_template("index.html", featured_services=featured_services)


@app.route("/services")
def list_services():
    """Browse, search by keyword, and filter active services by category/area."""
    query = request.args.get("q", "").strip()
    category = request.args.get("category", "").strip()
    area = request.args.get("area", "").strip()

    # Build the WHERE clause safely using ? placeholders (prevents SQL injection).
    conditions = ["s.is_active = 1"]
    params = []

    if query:
        like_term = f"%{query}%"
        conditions.append(
            "(s.service_name LIKE ? OR s.description LIKE ? OR s.category LIKE ?)"
        )
        params.extend([like_term, like_term, like_term])

    if category:
        conditions.append("s.category = ?")
        params.append(category)

    if area:
        conditions.append("s.area = ?")
        params.append(area)

    where_sql = " AND ".join(conditions)
    conn = db.get_db()

    services = conn.execute(
        f"""
        SELECT s.service_id, s.service_name, s.category, s.description, s.area,
               u.name AS provider_name,
               ROUND(AVG(rv.rating), 1) AS avg_rating,
               COUNT(rv.review_id) AS review_count
        FROM services s
        JOIN users u ON u.user_id = s.provider_id
        LEFT JOIN reviews rv ON rv.service_id = s.service_id
        WHERE {where_sql}
        GROUP BY s.service_id
        ORDER BY s.service_name ASC
        """,
        params,
    ).fetchall()

    # Load dropdown choices from existing active services.
    categories = [
        row["category"]
        for row in conn.execute(
            "SELECT DISTINCT category FROM services WHERE is_active = 1 ORDER BY category"
        ).fetchall()
    ]
    areas = [
        row["area"]
        for row in conn.execute(
            "SELECT DISTINCT area FROM services WHERE is_active = 1 ORDER BY area"
        ).fetchall()
    ]

    return render_template(
        "services.html",
        services=services,
        categories=categories,
        areas=areas,
        q=query,
        selected_category=category,
        selected_area=area,
    )


@app.route("/services/<int:service_id>")
def service_detail(service_id):
    """Display one service's details, request form, and customer reviews."""
    service = get_service_or_404(service_id)

    # Hide deactivated services from everyone except the owner and admins.
    if service["is_active"] == 0 and not can_manage_service(service):
        abort(404)

    conn = db.get_db()
    has_pending_request = False
    can_review = False
    user_review = None

    if session.get("role") == "customer":
        existing = conn.execute(
            """
            SELECT 1 FROM requests
            WHERE user_id = ? AND service_id = ? AND status = 'pending'
            """,
            (session["user_id"], service_id),
        ).fetchone()
        has_pending_request = existing is not None

        # Only allow reviews from customers who completed a request (prevents fake reviews!).
        completed = conn.execute(
            """
            SELECT 1 FROM requests
            WHERE user_id = ? AND service_id = ? AND status = 'completed'
            """,
            (session["user_id"], service_id),
        ).fetchone()
        can_review = completed is not None

        user_review = conn.execute(
            """
            SELECT review_id, rating, comment, created_at
            FROM reviews
            WHERE user_id = ? AND service_id = ?
            """,
            (session["user_id"], service_id),
        ).fetchone()

    reviews = conn.execute(
        """
        SELECT rv.review_id, rv.rating, rv.comment, rv.created_at,
               u.name AS customer_name
        FROM reviews rv
        JOIN users u ON u.user_id = rv.user_id
        WHERE rv.service_id = ?
        ORDER BY rv.review_id DESC
        """,
        (service_id,),
    ).fetchall()

    rating_summary = conn.execute(
        """
        SELECT ROUND(AVG(rating), 1) AS avg_rating, COUNT(*) AS review_count
        FROM reviews
        WHERE service_id = ?
        """,
        (service_id,),
    ).fetchone()

    return render_template(
        "service_detail.html",
        service=service,
        can_manage=can_manage_service(service),
        has_pending_request=has_pending_request,
        can_review=can_review,
        user_review=user_review,
        reviews=reviews,
        avg_rating=rating_summary["avg_rating"],
        review_count=rating_summary["review_count"],
    )


@app.route("/recommend", methods=["GET", "POST"])
def recommend():
    """Accept a user requirement and show ranked service recommendations."""
    query = ""
    results = []

    if request.method == "POST":
        query = request.form.get("requirement", "").strip()
    else:
        query = request.args.get("q", "").strip()

    if query:
        active_services = db.get_active_services(app.config["DATABASE"])
        results = recommender.recommend_services(query, active_services, top_k=5)

    return render_template("recommend.html", query=query, results=results)


# ---------------------------------------------------------------------------
# Authentication (Register, Login, Logout)
# ---------------------------------------------------------------------------

@app.route("/register", methods=["GET", "POST"])
def register():
    """Show the registration form (GET) and create a new user account (POST)."""
    if request.method == "POST":
        # Read form values and remove extra spaces at the start/end.
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        area = request.form.get("area", "").strip()
        role = request.form.get("role", "customer").strip().lower()
        password = request.form.get("password", "")
        confirm_password = request.form.get("confirm_password", "")

        # Keep non-password fields so the user does not have to retype everything on error.
        form_data = {"name": name, "email": email, "area": area, "role": role}

        # Validate user input before touching the database.
        if not name or not email or not area or not password:
            flash("Please fill in all required fields.", "danger")
            return render_template("register.html", form=form_data), 400

        if "@" not in email or "." not in email.split("@")[-1]:
            flash("Please enter a valid email address.", "danger")
            return render_template("register.html", form=form_data), 400

        if role not in ALLOWED_SIGNUP_ROLES:
            flash("Invalid account type selected.", "danger")
            return render_template("register.html", form=form_data), 400

        if len(password) < 6:
            flash("Password must be at least 6 characters long.", "danger")
            return render_template("register.html", form=form_data), 400

        if password != confirm_password:
            flash("Passwords do not match.", "danger")
            return render_template("register.html", form=form_data), 400

        # Never store the plain password — hash it first!
        password_hash = generate_password_hash(password)

        conn = db.get_db()
        try:
            conn.execute(
                """
                INSERT INTO users (name, email, password_hash, role, area)
                VALUES (?, ?, ?, ?, ?)
                """,
                (name, email, password_hash, role, area),
            )
            conn.commit()
        except sqlite3.IntegrityError:
            # Triggered when the UNIQUE email constraint rejects a duplicate email.
            flash("That email is already registered. Please use another email.", "danger")
            return render_template("register.html", form=form_data), 409

        flash("Account created successfully! Please log in.", "success")
        return redirect(url_for("login"))

    # GET request: show an empty registration form.
    return render_template("register.html", form={})


@app.route("/login", methods=["GET", "POST"])
def login():
    """Show the login form (GET) and authenticate a user (POST)."""
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        if not email or not password:
            flash("Please enter both your email and password.", "danger")
            return render_template("login.html", email=email), 400

        conn = db.get_db()
        user = conn.execute(
            "SELECT user_id, name, email, password_hash, role, area FROM users WHERE email = ?",
            (email,),
        ).fetchone()

        # Always show the same message for unknown email or wrong password.
        if user is None or not check_password_hash(user["password_hash"], password):
            flash("Invalid email or password.", "danger")
            return render_template("login.html", email=email), 401

        # Clear any old session data before saving the new logged-in user.
        session.clear()
        session["user_id"] = user["user_id"]
        session["user_name"] = user["name"]
        session["role"] = user["role"]
        session["area"] = user["area"]

        flash(f"Welcome back, {user['name']}!", "success")
        if user["role"] == "admin":
            return redirect(url_for("admin_panel"))
        return redirect(url_for("dashboard"))

    return render_template("login.html", email="")


@app.route("/logout", methods=["POST"])
def logout():
    """Clear the user's session and log them out."""
    session.clear()
    flash("You have been logged out.", "info")
    return redirect(url_for("home"))


# ---------------------------------------------------------------------------
# Service Management (Provider & Admin)
# ---------------------------------------------------------------------------

@app.route("/services/new", methods=["GET", "POST"])
@role_required("provider", "admin")
def create_service():
    """Create a new service listing owned by the logged-in provider/admin."""
    if request.method == "POST":
        service_name = request.form.get("service_name", "").strip()
        category = request.form.get("category", "").strip()
        description = request.form.get("description", "").strip()
        area = request.form.get("area", "").strip()

        form_data = {
            "service_name": service_name,
            "category": category,
            "description": description,
            "area": area,
        }

        if not service_name or not category or not description or not area:
            flash("Please fill in all service fields.", "danger")
            return render_template(
                "service_form.html",
                mode="create",
                form=form_data,
                categories=SERVICE_CATEGORIES,
            ), 400

        if category not in SERVICE_CATEGORIES:
            flash("Please select a valid category.", "danger")
            return render_template(
                "service_form.html",
                mode="create",
                form=form_data,
                categories=SERVICE_CATEGORIES,
            ), 400

        conn = db.get_db()
        conn.execute(
            """
            INSERT INTO services (provider_id, service_name, category, description, area)
            VALUES (?, ?, ?, ?, ?)
            """,
            (session["user_id"], service_name, category, description, area),
        )
        conn.commit()

        flash("Service listing created successfully!", "success")
        return redirect(safe_redirect_target())

    return render_template(
        "service_form.html",
        mode="create",
        form={"area": session.get("area", "")},
        categories=SERVICE_CATEGORIES,
    )


@app.route("/services/<int:service_id>/edit", methods=["GET", "POST"])
@role_required("provider", "admin")
def edit_service(service_id):
    """Edit an existing service (only its owner provider or an admin)."""
    service = get_service_or_404(service_id)
    if not can_manage_service(service):
        abort(403)

    if request.method == "POST":
        service_name = request.form.get("service_name", "").strip()
        category = request.form.get("category", "").strip()
        description = request.form.get("description", "").strip()
        area = request.form.get("area", "").strip()

        form_data = {
            "service_id": service_id,
            "service_name": service_name,
            "category": category,
            "description": description,
            "area": area,
        }

        if not service_name or not category or not description or not area:
            flash("Please fill in all service fields.", "danger")
            return render_template(
                "service_form.html",
                mode="edit",
                form=form_data,
                categories=SERVICE_CATEGORIES,
            ), 400

        if category not in SERVICE_CATEGORIES:
            flash("Please select a valid category.", "danger")
            return render_template(
                "service_form.html",
                mode="edit",
                form=form_data,
                categories=SERVICE_CATEGORIES,
            ), 400

        conn = db.get_db()
        conn.execute(
            """
            UPDATE services
            SET service_name = ?, category = ?, description = ?, area = ?
            WHERE service_id = ?
            """,
            (service_name, category, description, area, service_id),
        )
        conn.commit()

        flash("Service updated successfully!", "success")
        return redirect(safe_redirect_target())

    return render_template(
        "service_form.html",
        mode="edit",
        form=dict(service),
        categories=SERVICE_CATEGORIES,
    )


@app.route("/services/<int:service_id>/toggle", methods=["POST"])
@role_required("provider", "admin")
def toggle_service(service_id):
    """Soft-delete (deactivate) or re-activate a service listing."""
    service = get_service_or_404(service_id)
    if not can_manage_service(service):
        abort(403)

    new_status = 0 if service["is_active"] == 1 else 1
    conn = db.get_db()
    conn.execute(
        "UPDATE services SET is_active = ? WHERE service_id = ?",
        (new_status, service_id),
    )
    conn.commit()

    label = "activated" if new_status == 1 else "deactivated"
    flash(f"Service '{service['service_name']}' {label}.", "info")
    return redirect(safe_redirect_target())


# ---------------------------------------------------------------------------
# Service Requests & Role-Aware Dashboard
# ---------------------------------------------------------------------------

@app.route("/services/<int:service_id>/request", methods=["POST"])
@role_required("customer")
def submit_request(service_id):
    """Submit a new service request for an active service."""
    service = get_service_or_404(service_id)
    if service["is_active"] == 0:
        abort(404)

    notes = request.form.get("notes", "").strip()
    if len(notes) > 500:
        flash("Request notes must be 500 characters or fewer.", "danger")
        return redirect(url_for("service_detail", service_id=service_id))

    conn = db.get_db()

    # Stop duplicate pending requests for the exact same service.
    existing = conn.execute(
        """
        SELECT 1 FROM requests
        WHERE user_id = ? AND service_id = ? AND status = 'pending'
        """,
        (session["user_id"], service_id),
    ).fetchone()
    if existing is not None:
        flash("You already have a pending request for this service.", "info")
        return redirect(url_for("dashboard"))

    conn.execute(
        """
        INSERT INTO requests (user_id, service_id, notes, status)
        VALUES (?, ?, ?, 'pending')
        """,
        (session["user_id"], service_id, notes),
    )
    conn.commit()

    flash("Service request submitted! You can track its status below.", "success")
    return redirect(url_for("dashboard"))


@app.route("/requests/<int:request_id>/status", methods=["POST"])
@role_required("provider", "admin")
def update_request_status(request_id):
    """Update a request's status (only the service's provider or an admin)."""
    new_status = request.form.get("status", "").strip().lower()
    if new_status not in VALID_REQUEST_STATUSES:
        flash("Invalid request status.", "danger")
        return redirect(safe_redirect_target()), 400

    conn = db.get_db()
    req_row = conn.execute(
        """
        SELECT r.request_id, s.provider_id
        FROM requests r
        JOIN services s ON s.service_id = r.service_id
        WHERE r.request_id = ?
        """,
        (request_id,),
    ).fetchone()

    if req_row is None:
        abort(404)

    if session.get("role") != "admin" and req_row["provider_id"] != session.get("user_id"):
        abort(403)

    conn.execute(
        "UPDATE requests SET status = ? WHERE request_id = ?",
        (new_status, request_id),
    )
    conn.commit()

    flash(f"Request #{request_id} marked as {new_status}.", "success")
    return redirect(safe_redirect_target())


@app.route("/services/<int:service_id>/review", methods=["POST"])
@role_required("customer")
def submit_review(service_id):
    """Create or update a rating & review for a service the customer completed."""
    service = get_service_or_404(service_id)
    if service["is_active"] == 0:
        abort(404)

    conn = db.get_db()

    # Verify the customer completed a request for this service (stops fake reviews).
    completed = conn.execute(
        """
        SELECT 1 FROM requests
        WHERE user_id = ? AND service_id = ? AND status = 'completed'
        """,
        (session["user_id"], service_id),
    ).fetchone()
    if completed is None:
        flash("You can review a service only after completing a request for it.", "danger")
        return redirect(url_for("service_detail", service_id=service_id)), 403

    try:
        rating = int(request.form.get("rating", ""))
    except ValueError:
        rating = 0

    comment = request.form.get("comment", "").strip()
    if rating < 1 or rating > 5:
        flash("Please choose a rating between 1 and 5 stars.", "danger")
        return redirect(url_for("service_detail", service_id=service_id)), 400

    if len(comment) > 500:
        flash("Review comment must be 500 characters or fewer.", "danger")
        return redirect(url_for("service_detail", service_id=service_id)), 400

    # SQLite UPSERT: inserts a new review, or updates it if this user already reviewed.
    conn.execute(
        """
        INSERT INTO reviews (user_id, service_id, rating, comment)
        VALUES (?, ?, ?, ?)
        ON CONFLICT(user_id, service_id) DO UPDATE SET
            rating = excluded.rating,
            comment = excluded.comment,
            created_at = CURRENT_TIMESTAMP
        """,
        (session["user_id"], service_id, rating, comment),
    )
    conn.commit()

    flash("Thank you! Your review has been saved.", "success")
    return redirect(url_for("service_detail", service_id=service_id))


@app.route("/reviews/<int:review_id>/delete", methods=["POST"])
@role_required("admin")
def delete_review(review_id):
    """Allow admins to remove an inappropriate review."""
    conn = db.get_db()
    review = conn.execute(
        "SELECT review_id, service_id FROM reviews WHERE review_id = ?",
        (review_id,),
    ).fetchone()
    if review is None:
        abort(404)

    conn.execute("DELETE FROM reviews WHERE review_id = ?", (review_id,))
    conn.commit()

    flash(f"Review #{review_id} deleted.", "info")
    if request.form.get("next") == "admin":
        return redirect(url_for("admin_panel"))
    return redirect(url_for("service_detail", service_id=review["service_id"]))


@app.route("/dashboard")
@login_required
def dashboard():
    """Show a personalized dashboard based on the logged-in user's role."""
    conn = db.get_db()
    role = session.get("role")
    user_id = session.get("user_id")

    my_requests = []
    my_services = []
    incoming_requests = []
    summary = None

    if role == "customer":
        my_requests = conn.execute(
            """
            SELECT r.request_id, r.notes, r.status, r.request_date,
                   s.service_id, s.service_name, s.category, s.area,
                   u.name AS provider_name
            FROM requests r
            JOIN services s ON s.service_id = r.service_id
            JOIN users u ON u.user_id = s.provider_id
            WHERE r.user_id = ?
            ORDER BY r.request_id DESC
            """,
            (user_id,),
        ).fetchall()

    elif role == "provider":
        my_services = conn.execute(
            """
            SELECT * FROM services
            WHERE provider_id = ?
            ORDER BY service_id DESC
            """,
            (user_id,),
        ).fetchall()
        incoming_requests = conn.execute(
            """
            SELECT r.request_id, r.notes, r.status, r.request_date,
                   s.service_name, u.name AS customer_name, u.area AS customer_area
            FROM requests r
            JOIN services s ON s.service_id = r.service_id
            JOIN users u ON u.user_id = r.user_id
            WHERE s.provider_id = ?
            ORDER BY r.request_id DESC
            """,
            (user_id,),
        ).fetchall()

    elif role == "admin":
        summary = analytics.get_analytics_summary(conn)

    return render_template(
        "dashboard.html",
        my_requests=my_requests,
        my_services=my_services,
        incoming_requests=incoming_requests,
        summary=summary,
        valid_statuses=VALID_REQUEST_STATUSES,
    )


# ---------------------------------------------------------------------------
# Admin Panel & Analytics JSON Endpoint (for Member 2's Chart.js charts)
# ---------------------------------------------------------------------------

@app.route("/admin")
@role_required("admin")
def admin_panel():
    """Admin overview: analytics, users, services, and requests."""
    conn = db.get_db()
    summary = analytics.get_analytics_summary(conn)

    users = conn.execute(
        "SELECT user_id, name, email, role, area, created_at FROM users ORDER BY user_id ASC"
    ).fetchall()

    services = conn.execute(
        """
        SELECT s.*, u.name AS provider_name
        FROM services s
        JOIN users u ON u.user_id = s.provider_id
        ORDER BY s.service_id DESC
        """
    ).fetchall()

    requests_list = conn.execute(
        """
        SELECT r.request_id, r.notes, r.status, r.request_date,
               s.service_name,
               cu.name AS customer_name,
               pr.name AS provider_name
        FROM requests r
        JOIN services s ON s.service_id = r.service_id
        JOIN users cu ON cu.user_id = r.user_id
        JOIN users pr ON pr.user_id = s.provider_id
        ORDER BY r.request_id DESC
        """
    ).fetchall()

    reviews_list = conn.execute(
        """
        SELECT rv.review_id, rv.service_id, rv.rating, rv.comment, rv.created_at,
               s.service_name, u.name AS customer_name
        FROM reviews rv
        JOIN services s ON s.service_id = rv.service_id
        JOIN users u ON u.user_id = rv.user_id
        ORDER BY rv.review_id DESC
        """
    ).fetchall()

    return render_template(
        "admin.html",
        summary=summary,
        users=users,
        services=services,
        requests_list=requests_list,
        reviews_list=reviews_list,
        valid_statuses=VALID_REQUEST_STATUSES,
    )


@app.route("/api/analytics")
@role_required("admin")
def api_analytics():
    """Return analytics summary as JSON for Member 2's Chart.js dashboard."""
    conn = db.get_db()
    return jsonify(analytics.get_analytics_summary(conn))


# ---------------------------------------------------------------------------
# Custom Error Pages
# ---------------------------------------------------------------------------

@app.errorhandler(403)
def forbidden(error):
    return (
        render_template(
            "error.html",
            code=403,
            title="Access Denied",
            message="You do not have permission to view or change this page.",
        ),
        403,
    )


@app.errorhandler(404)
def not_found(error):
    return (
        render_template(
            "error.html",
            code=404,
            title="Page Not Found",
            message="We could not find the page or service you were looking for.",
        ),
        404,
    )


@app.errorhandler(500)
def server_error(error):
    return (
        render_template(
            "error.html",
            code=500,
            title="Something Went Wrong",
            message="An unexpected error occurred on the server. Please try again.",
        ),
        500,
    )


if __name__ == "__main__":
    # debug=True auto-reloads the server when you save changes
    # and shows helpful error messages during development.
    app.run(debug=True)
