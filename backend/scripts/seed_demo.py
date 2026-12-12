"""Fill the local database with demo data so every dashboard has something to show.

Run from the backend folder:
    python -m scripts.seed_demo            (add / refresh the demo data)
    python -m scripts.seed_demo --remove   (delete the demo data again)

Only accounts with an email ending in .demo@example.com (and everything they
own) are created or deleted. Real accounts are never touched.

All demo accounts use the password below. Logging in still needs the OTP: when
SMTP is not set up in .env, the backend prints the OTP in its terminal.
"""
import sys
from datetime import datetime, timedelta, timezone

from app.models.database import (
    course_verifications_collection,
    create_indexes,
    parent_links_collection,
    posts_collection,
    saved_posts_collection,
    users_collection,
)
from app.services.auth_service import _hash_password

DEMO_DOMAIN = ".demo@example.com"   # example.com is reserved: no real inbox exists
DEMO_PASSWORD = "DemoPass123"

NOW = datetime.now(timezone.utc)


def days_ago(days, hours=0):
    return NOW - timedelta(days=days, hours=hours)


USERS = [
    # (key, full name, role, verified subjects, joined days ago)
    ("admin", "Nadia Admin", "admin", [], 60),
    ("sara", "Sara Rahman", "student", [], 52),
    ("rafi", "Rafi Ahmed", "student", [], 34),
    ("lamia", "Lamia Chowdhury", "student", [], 9),
    ("tariq", "Tariq Hasan", "teacher", ["Physics", "Higher Math"], 48),
    ("mitu", "Mitu Sultana", "teacher", ["Chemistry", "Biology"], 27),
    ("arif", "Arif Karim", "teacher", ["English"], 15),
    ("nabil", "Nabil Islam", "teacher", [], 3),
    ("mona", "Mona Rahman", "parent", [], 40),
]


def remove_demo_data():
    demo_users = list(users_collection.find({"email": {"$regex": DEMO_DOMAIN.replace(".", r"\.") + "$"}}))
    ids = [user["_id"] for user in demo_users]
    posts_collection.delete_many({"author_id": {"$in": ids}})
    course_verifications_collection.delete_many({"teacher_id": {"$in": ids}})
    parent_links_collection.delete_many({"$or": [{"parent_id": {"$in": ids}}, {"student_id": {"$in": ids}}]})
    saved_posts_collection.delete_many({"user_id": {"$in": ids}})
    users_collection.delete_many({"_id": {"$in": ids}})
    return len(ids)


def add_users():
    password_hash = _hash_password(DEMO_PASSWORD)
    ids = {}
    for key, name, role, subjects, joined in USERS:
        result = users_collection.insert_one(
            {
                "full_name": name,
                "email": key + DEMO_DOMAIN,
                "password_hash": password_hash,
                "role": role,
                "is_verified": True,
                "verified_subjects": subjects,
                "created_at": days_ago(joined),
            }
        )
        ids[key] = result.inserted_id
    return ids


def post(ids, author_key, post_type, title, subject, level, honorarium, days, time, created_days_ago, description=None):
    author = users_collection.find_one({"_id": ids[author_key]})
    posts_collection.insert_one(
        {
            "author_id": author["_id"],
            "author_name": author["full_name"],
            "post_type": post_type,
            "title": title,
            "subject": subject,
            "subject_key": subject.lower(),
            "class_level": level,
            "number_of_classes": 24,
            "classes_per_week": len(days),
            "total_hours": 36,
            "honorarium": honorarium,
            "preferred_days": days,
            "preferred_time": time,
            "start_date": None,
            "description": description,
            "qualification": "BSc in Physics, BUET" if author_key == "tariq" else
                             "MSc in Chemistry, DU" if author_key == "mitu" else
                             "BA in English, NSU" if author_key == "arif" else None,
            "experience_years": {"tariq": 5, "mitu": 3, "arif": 2}.get(author_key),
            "created_at": days_ago(created_days_ago),
        }
    )


def add_posts(ids):
    hsc = "HSC (Class 11-12)"
    ssc = "SSC (Class 9-10)"
    # Student requests
    post(ids, "sara", "student", "Need a Physics tutor for HSC", "Physics", hsc, 9000, ["Saturday", "Monday", "Wednesday"], "Evening", 1,
         "Weak in mechanics, want to prepare for board exams.")
    post(ids, "sara", "student", "Higher Math tutor wanted", "Higher Math", hsc, 8000, ["Sunday", "Tuesday"], "Evening", 12)
    post(ids, "rafi", "student", "Chemistry help for SSC", "Chemistry", ssc, 6000, ["Saturday", "Thursday"], "Afternoon", 4)
    post(ids, "rafi", "student", "Physics for SSC candidate", "Physics", ssc, 5500, ["Friday"], "Morning", 26)
    post(ids, "lamia", "student", "IELTS-focused English classes", "English", "University", 10000, ["Monday", "Wednesday"], "Night", 2)
    post(ids, "lamia", "student", "Biology tutor for HSC", "Biology", hsc, 7500, ["Sunday", "Tuesday", "Thursday"], "Evening", 6)
    post(ids, "sara", "student", "Chemistry crash course", "Chemistry", hsc, 7000, ["Friday", "Saturday"], "Morning", 40)
    # Teacher offers
    post(ids, "tariq", "teacher", "HSC Physics with problem solving", "Physics", hsc, 8500, ["Saturday", "Monday", "Wednesday"], "Evening", 3,
         "Concept-first lessons with weekly practice tests.")
    post(ids, "tariq", "teacher", "Higher Math, board exam focused", "Higher Math", hsc, 9500, ["Sunday", "Tuesday"], "Flexible", 18)
    post(ids, "tariq", "teacher", "SSC Physics basics", "Physics", ssc, 6000, ["Friday", "Saturday"], "Morning", 33)
    post(ids, "mitu", "teacher", "Chemistry made simple (SSC/HSC)", "Chemistry", ssc, 5800, ["Saturday", "Thursday"], "Afternoon", 5)
    post(ids, "mitu", "teacher", "HSC Biology with diagrams", "Biology", hsc, 8000, ["Sunday", "Thursday"], "Evening", 10)
    post(ids, "arif", "teacher", "Spoken English and IELTS", "English", "University", 11000, ["Monday", "Wednesday", "Friday"], "Night", 8)
    post(ids, "mitu", "teacher", "HSC Chemistry full syllabus", "Chemistry", hsc, 9000, ["Friday", "Saturday"], "Morning", 47)


def add_verifications(ids, admin_id):
    def verification(teacher_key, subject, status, created, reviewed=None, reason=None):
        course_verifications_collection.insert_one(
            {
                "teacher_id": ids[teacher_key],
                "subject": subject,
                "subject_key": subject.lower(),
                "files": [{"stored_name": "demo.pdf", "original_name": f"{subject} certificate.pdf"}],
                "status": status,
                "rejection_reason": reason,
                "reviewed_by": admin_id if reviewed is not None else None,
                "reviewed_at": days_ago(reviewed) if reviewed is not None else None,
                "created_at": days_ago(created),
            }
        )

    verification("tariq", "Physics", "approved", 46, 45)
    verification("tariq", "Higher Math", "approved", 30, 29)
    verification("tariq", "Statistics", "rejected", 20, 19, "The certificate is not readable. Please upload a clearer scan.")
    verification("mitu", "Chemistry", "approved", 25, 24)
    verification("mitu", "Biology", "approved", 22, 21)
    verification("arif", "English", "approved", 14, 13)
    verification("nabil", "ICT", "pending", 2)
    verification("nabil", "Accounting", "pending", 1)
    verification("mitu", "Physics", "pending", 0)


def main():
    create_indexes()
    removed = remove_demo_data()
    if "--remove" in sys.argv:
        print(f"Removed {removed} demo accounts and everything they owned.")
        return

    ids = add_users()
    add_posts(ids)
    add_verifications(ids, ids["admin"])
    parent_links_collection.insert_one({"parent_id": ids["mona"], "student_id": ids["sara"], "created_at": days_ago(20)})

    print("Demo data ready. Log in with any of these emails (password is in this file):")
    for key, name, role, _, _ in USERS:
        print(f"  {role:8} {name:18} {key}{DEMO_DOMAIN}")


main()
