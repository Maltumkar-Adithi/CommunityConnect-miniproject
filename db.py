import os
import sqlite3
from flask import current_app, g

# Absolute path to the project folder (where db.py lives)
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DEFAULT_DB_PATH = os.path.join(BASE_DIR, "instance", "community_connect.db")
SCHEMA_PATH = os.path.join(BASE_DIR, "schema.sql")


def connect_db(db_path=None):
    """Open a raw SQLite connection with safety settings turned on."""
    path = db_path or DEFAULT_DB_PATH

    # Make sure the instance/ folder exists before creating the .db file
    os.makedirs(os.path.dirname(path), exist_ok=True)

    conn = sqlite3.connect(path)

    # Return rows like dictionaries so we can write row["email"] instead of row[2]
    conn.row_factory = sqlite3.Row

    # SQLite disables foreign key checks by default — turn them ON for every connection
    conn.execute("PRAGMA foreign_keys = ON;")

    return conn


def get_db():
    """Return a database connection tied to the current Flask request."""
    # 'g' is Flask's temporary storage for a single request.
    # Reuse the connection if this request already opened one.
    if "db" not in g:
        db_path = current_app.config.get("DATABASE", DEFAULT_DB_PATH)
        g.db = connect_db(db_path)
    return g.db


def close_db(error=None):
    """Close the database connection automatically when the request ends."""
    db = g.pop("db", None)
    if db is not None:
        db.close()


def create_tables(db_path=None):
    """Read schema.sql and create all empty tables in the SQLite database."""
    conn = connect_db(db_path)
    try:
        with open(SCHEMA_PATH, "r", encoding="utf-8") as schema_file:
            conn.executescript(schema_file.read())
        conn.commit()
    finally:
        conn.close()


def get_active_services(db_path=None):
    """Return all active services as a list of dictionaries with rating summaries.

    Used by recommender.py (TF-IDF + cosine similarity) so it can load services
    without writing raw SQL queries.
    """
    conn = connect_db(db_path)
    try:
        rows = conn.execute(
            """
            SELECT s.service_id, s.provider_id, s.service_name, s.category,
                   s.description, s.area, u.name AS provider_name,
                   ROUND(AVG(rv.rating), 1) AS avg_rating,
                   COUNT(rv.review_id) AS review_count
            FROM services s
            JOIN users u ON u.user_id = s.provider_id
            LEFT JOIN reviews rv ON rv.service_id = s.service_id
            WHERE s.is_active = 1
            GROUP BY s.service_id
            ORDER BY s.service_id ASC
            """
        ).fetchall()
        return [dict(row) for row in rows]
    finally:
        conn.close()


def init_app(app):
    """Register database cleanup with the Flask application."""
    app.config.setdefault("DATABASE", DEFAULT_DB_PATH)
    app.teardown_appcontext(close_db)
