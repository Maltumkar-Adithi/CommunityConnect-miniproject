"""One-time setup script to create tables and load sample data.

Run with:
    python init_db.py

Safe to run multiple times — it skips data that already exists.
"""

from werkzeug.security import generate_password_hash
import db

SAMPLE_USERS = [
    # (name, email, plain_password_for_dev_only, role, area)
    ("Admin User", "admin@communityconnect.local", "admin123", "admin", "Central"),
    ("Ravi Kumar", "ravi@provider.local", "provider123", "provider", "Madhapur"),
    ("Ananya Sharma", "ananya@provider.local", "provider123", "provider", "Ameerpet"),
    ("Meera Reddy", "meera@provider.local", "provider123", "provider", "Kukatpally"),
    ("Arjun Patel", "arjun@user.local", "user123", "customer", "Madhapur"),
    ("Lakshmi Devi", "lakshmi@user.local", "user123", "customer", "Ameerpet"),
]

SAMPLE_SERVICES = [
    # (provider_email, service_name, category, description, area)
    (
        "ravi@provider.local",
        "Home Electrician",
        "Home Repair",
        "Licensed electrician for wiring fixes, switchboard repairs, fan installation, MCB tripping, and power backup setup at home.",
        "Madhapur",
    ),
    (
        "ravi@provider.local",
        "Plumbing Repair Service",
        "Home Repair",
        "Fast plumbing help for leaking taps, blocked kitchen sinks, bathroom pipe repairs, water tank valves, and geyser connections.",
        "Kukatpally",
    ),
    (
        "ravi@provider.local",
        "AC and Appliance Servicing",
        "Home Repair",
        "Cleaning, maintenance, and basic troubleshooting for split ACs, refrigerators, washing machines, and microwave ovens.",
        "Gachibowli",
    ),
    (
        "ravi@provider.local",
        "Carpentry and Furniture Fix",
        "Home Repair",
        "Door hinge repairs, cupboard locks, shelf mounting, wooden table assembly, and small home carpentry jobs.",
        "Madhapur",
    ),
    (
        "ananya@provider.local",
        "Basic Computer Tutor",
        "Education",
        "One-on-one basic computer and laptop training for beginners and students. Covers typing, MS Word, Excel, email, and safe internet browsing.",
        "Ameerpet",
    ),
    (
        "ananya@provider.local",
        "Senior Smartphone and Digital Help",
        "Tech Help",
        "Patient guidance for elderly citizens to learn smartphone usage, WhatsApp video calls, UPI payments, online bill pay, and internet safety.",
        "Ameerpet",
    ),
    (
        "ananya@provider.local",
        "Mathematics Home Tutor",
        "Education",
        "Friendly mathematics coaching for high school and intermediate students covering algebra, geometry, calculus, and exam preparation.",
        "Banjara Hills",
    ),
    (
        "ananya@provider.local",
        "Spoken English Coaching",
        "Education",
        "Practical spoken English and communication sessions for college students, job seekers, and working professionals.",
        "Ameerpet",
    ),
    (
        "meera@provider.local",
        "Home Deep Cleaning",
        "Cleaning",
        "Complete apartment and house deep cleaning including kitchen grease removal, bathroom sanitization, floor scrubbing, and sofa dusting.",
        "Kukatpally",
    ),
    (
        "meera@provider.local",
        "Elderly Companion Care",
        "Care & Support",
        "Non-medical home assistance for senior citizens including medicine reminders, light walking support, reading, and friendly company.",
        "Banjara Hills",
    ),
    (
        "meera@provider.local",
        "Grocery and Medicine Errands",
        "Errands",
        "Reliable local errand runner for picking up groceries, pharmacy medicines, parcel drop-offs, and bank paperwork for busy families or seniors.",
        "Madhapur",
    ),
    (
        "meera@provider.local",
        "Laptop and Wi-Fi Setup Help",
        "Tech Help",
        "Home visit support for setting up Wi-Fi routers, printers, smart TVs, software updates, and fixing slow laptops.",
        "Gachibowli",
    ),
]

SAMPLE_REQUESTS = [
    # (customer_email, service_name, notes, status)
    (
        "lakshmi@user.local",
        "Senior Smartphone and Digital Help",
        "Need help learning WhatsApp video calls and checking bank balance safely.",
        "pending",
    ),
    (
        "arjun@user.local",
        "Basic Computer Tutor",
        "Looking for weekend laptop and Excel training sessions.",
        "accepted",
    ),
    (
        "arjun@user.local",
        "Home Electrician",
        "Ceiling fan regulator in the bedroom needs replacement.",
        "completed",
    ),
]

SAMPLE_REVIEWS = [
    # (customer_email, service_name, rating, comment)
    (
        "arjun@user.local",
        "Home Electrician",
        5,
        "Arrived on time, replaced the fan regulator neatly, and explained safety tips clearly.",
    ),
    (
        "lakshmi@user.local",
        "Senior Smartphone and Digital Help",
        5,
        "Very patient teaching! I can now make WhatsApp video calls to my grandchildren comfortably.",
    ),
]


def seed_database():
    """Create tables and insert sample users, services, and requests."""
    # Step 1: Make sure tables exist
    db.create_tables()

    conn = db.connect_db()
    try:
        # Step 2: Insert sample users (INSERT OR IGNORE skips existing emails)
        for name, email, plain_password, role, area in SAMPLE_USERS:
            password_hash = generate_password_hash(plain_password)
            conn.execute(
                """
                INSERT OR IGNORE INTO users (name, email, password_hash, role, area)
                VALUES (?, ?, ?, ?, ?)
                """,
                (name, email, password_hash, role, area),
            )

        # Build a lookup map: email -> user_id
        user_ids = {
            row["email"]: row["user_id"]
            for row in conn.execute("SELECT user_id, email FROM users").fetchall()
        }

        # Step 3: Insert sample services only if none exist yet
        service_count = conn.execute("SELECT COUNT(*) FROM services").fetchone()[0]
        if service_count == 0:
            for provider_email, service_name, category, description, area in SAMPLE_SERVICES:
                provider_id = user_ids[provider_email]
                conn.execute(
                    """
                    INSERT INTO services (provider_id, service_name, category, description, area)
                    VALUES (?, ?, ?, ?, ?)
                    """,
                    (provider_id, service_name, category, description, area),
                )

        # Build a lookup map: service_name -> service_id
        service_ids = {
            row["service_name"]: row["service_id"]
            for row in conn.execute("SELECT service_id, service_name FROM services").fetchall()
        }

        # Step 4: Insert sample requests only if none exist yet
        request_count = conn.execute("SELECT COUNT(*) FROM requests").fetchone()[0]
        if request_count == 0:
            for customer_email, service_name, notes, status in SAMPLE_REQUESTS:
                conn.execute(
                    """
                    INSERT INTO requests (user_id, service_id, notes, status)
                    VALUES (?, ?, ?, ?)
                    """,
                    (user_ids[customer_email], service_ids[service_name], notes, status),
                )

        # Step 5: Insert sample reviews only if none exist yet
        review_count = conn.execute("SELECT COUNT(*) FROM reviews").fetchone()[0]
        if review_count == 0:
            for customer_email, service_name, rating, comment in SAMPLE_REVIEWS:
                conn.execute(
                    """
                    INSERT OR IGNORE INTO reviews (user_id, service_id, rating, comment)
                    VALUES (?, ?, ?, ?)
                    """,
                    (user_ids[customer_email], service_ids[service_name], rating, comment),
                )

        conn.commit()

        # Print a clear summary so you can verify what is inside the database
        totals = {
            "users": conn.execute("SELECT COUNT(*) FROM users").fetchone()[0],
            "services": conn.execute("SELECT COUNT(*) FROM services").fetchone()[0],
            "requests": conn.execute("SELECT COUNT(*) FROM requests").fetchone()[0],
            "reviews": conn.execute("SELECT COUNT(*) FROM reviews").fetchone()[0],
        }
        print("Database initialized successfully!")
        print(
            f"Users: {totals['users']} | "
            f"Services: {totals['services']} | "
            f"Requests: {totals['requests']} | "
            f"Reviews: {totals['reviews']}"
        )
    finally:
        conn.close()


if __name__ == "__main__":
    seed_database()
