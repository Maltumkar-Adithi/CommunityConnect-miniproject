"""Analytics helper module for the Admin Dashboard and Chart.js API.

The Flask route GET /api/analytics returns this exact dictionary as JSON.
"""


def get_analytics_summary(conn):
    """Calculate key platform totals, ratings, and breakdowns from SQLite."""
    total_users = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
    total_customers = conn.execute(
        "SELECT COUNT(*) FROM users WHERE role = 'customer'"
    ).fetchone()[0]
    total_providers = conn.execute(
        "SELECT COUNT(*) FROM users WHERE role = 'provider'"
    ).fetchone()[0]
    total_services = conn.execute("SELECT COUNT(*) FROM services").fetchone()[0]
    active_services = conn.execute(
        "SELECT COUNT(*) FROM services WHERE is_active = 1"
    ).fetchone()[0]
    total_requests = conn.execute("SELECT COUNT(*) FROM requests").fetchone()[0]

    review_stats = conn.execute(
        "SELECT COUNT(*) AS count, ROUND(AVG(rating), 1) AS avg_rating FROM reviews"
    ).fetchone()
    total_reviews = review_stats["count"]
    average_rating = review_stats["avg_rating"] if review_stats["avg_rating"] is not None else 0.0

    category_rows = conn.execute(
        """
        SELECT category, COUNT(*) AS count
        FROM services
        WHERE is_active = 1
        GROUP BY category
        ORDER BY count DESC, category ASC
        """
    ).fetchall()

    status_rows = conn.execute(
        """
        SELECT status, COUNT(*) AS count
        FROM requests
        GROUP BY status
        ORDER BY count DESC, status ASC
        """
    ).fetchall()

    # Keep all four statuses present so Chart.js labels stay consistent even with 0 rows
    status_counts = {"pending": 0, "accepted": 0, "completed": 0, "rejected": 0}
    for row in status_rows:
        status_counts[row["status"]] = row["count"]

    return {
        "total_users": total_users,
        "total_customers": total_customers,
        "total_providers": total_providers,
        "total_services": total_services,
        "active_services": active_services,
        "total_requests": total_requests,
        "total_reviews": total_reviews,
        "average_rating": average_rating,
        "category_counts": {row["category"]: row["count"] for row in category_rows},
        "status_counts": status_counts,
    }
