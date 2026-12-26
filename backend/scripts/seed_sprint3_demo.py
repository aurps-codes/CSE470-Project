"""Demo data for sprint 3: reviews (F10), admin feedback (F14), cancel and reschedule (F16),
and a new schedule that waits for the student's answer (F18).

Run from the backend folder:
    python -m scripts.seed_sprint3_demo            (add it, replacing the previous sprint 3 demo data)
    python -m scripts.seed_sprint3_demo --remove   (delete it)

It needs the demo accounts (sara, rafi, lamia, tariq, mitu, arif). It does not change those
accounts, their other classes or their other reviews. If there is no demo admin yet, it adds
admin.demo@example.com with the same password as the other demo accounts.
"""

import sys
from datetime import datetime, timedelta, timezone

from bson import ObjectId

from app.exceptions import AppError
from app.models import class_session as class_model
from app.models import user as user_model
from app.models.class_session import ClassSession
from app.models.database import (
    attendance_collection,
    class_rooms_collection,
    class_sessions_collection,
    create_indexes,
    review_reports_collection,
    reviews_collection,
    users_collection,
)
from app.models.review import upgrade_old_reviews
from app.schemas.review_schema import CreateReviewRequest
from app.services import review_service

NOTE = "Sprint 3 demo class"
COPIED_TEXT = "Worst teacher ever, do not waste your money here."
GOOD_TEXT = "Speaks clearly and corrects my writing after every class."
NOW = datetime.now(timezone.utc).replace(second=0, microsecond=0)


def find_user(name):
    return user_model.find_by_email(name + ".demo@example.com")


def remove():
    class_ids = [item["_id"] for item in class_sessions_collection.find({"note": NOTE})]
    attendance_collection.delete_many({"class_id": {"$in": class_ids}})
    class_rooms_collection.delete_many({"class_id": {"$in": class_ids}})
    class_sessions_collection.delete_many({"_id": {"$in": class_ids}})

    demo_ids = [user["_id"] for user in map(find_user, ["rafi", "lamia"]) if user is not None]
    query = {"student_id": {"$in": demo_ids}, "comment": {"$in": [COPIED_TEXT, GOOD_TEXT]}}
    review_ids = [review["_id"] for review in reviews_collection.find(query)]
    review_reports_collection.delete_many({"review_id": {"$in": review_ids}})
    reviews_collection.delete_many({"_id": {"$in": review_ids}})


def add_class(teacher, student, subject, start_at):
    lesson = ClassSession(ObjectId(), teacher, student, subject, NOTE, start_at, 60, 1, 1)
    lesson.created_at = NOW - timedelta(days=10)   # booked long ago, so the notice rules apply
    if not class_model.insert_many([lesson]):
        sys.exit("A demo class already starts at that minute. Wait a minute and try again.")
    return class_sessions_collection.find_one({"series_id": lesson.series_id})


def add_waiting_schedule(teacher, student, subject, weeks):
    """Weekly classes the student has not accepted yet."""
    series_id = ObjectId()
    start = NOW + timedelta(days=4)
    lessons = [
        ClassSession(series_id, teacher, student, subject, NOTE, start + timedelta(weeks=week), 60, week + 1, weeks)
        for week in range(weeks)
    ]
    for lesson in lessons:
        lesson.status = "pending"
    class_model.insert_many(lessons)


def add_finished_class(teacher, student, subject, days_ago):
    """A class in the past where both checked in and out, so the student may write a review."""
    lesson = add_class(teacher, student, subject, NOW - timedelta(days=days_ago))
    attendance_collection.insert_one(
        {
            "class_id": lesson["_id"],
            "teacher_id": teacher["_id"],
            "student_id": student["_id"],
            "teacher_check_in": lesson["start_at"],
            "student_check_in": lesson["start_at"],
            "teacher_check_out": lesson["end_at"],
            "student_check_out": lesson["end_at"],
            "completed_at": lesson["end_at"],
            "created_at": lesson["start_at"],
        }
    )


def add_review(student, teacher, rating, comment):
    data = CreateReviewRequest(teacher_id=str(teacher["_id"]), rating=rating, comment=comment)
    try:
        review_service.create_review(data, student)   # the real service, so the flags are real too
    except AppError as error:
        print(f"  Review of {teacher['full_name']} by {student['full_name']} not added: {error.message}")


def main():
    create_indexes()
    upgrade_old_reviews()
    remove()
    if "--remove" in sys.argv:
        print("Sprint 3 demo data removed.")
        return

    people = {name: find_user(name) for name in ["sara", "rafi", "lamia", "tariq", "mitu", "arif"]}
    if None in people.values():
        sys.exit("Demo accounts are missing. Add them first (python -m scripts.seed_demo).")

    if find_user("admin") is None:
        users_collection.insert_one(
            {
                "full_name": "Nadia Admin",
                "email": "admin.demo@example.com",
                "password_hash": people["sara"]["password_hash"],   # same password as the other demo accounts
                "role": "admin",
                "is_verified": True,
                "verified_subjects": [],
                "created_at": NOW,
            }
        )

    # Finished classes. Sara has not rated Mitu yet, so she can do it in the demo
    add_finished_class(people["mitu"], people["sara"], "Chemistry", 3)
    add_finished_class(people["mitu"], people["rafi"], "Chemistry", 4)
    add_finished_class(people["arif"], people["rafi"], "English", 5)
    add_finished_class(people["tariq"], people["lamia"], "Physics", 6)

    # Rafi writes the same angry text about two teachers: this looks fake
    add_review(people["rafi"], people["mitu"], 1, COPIED_TEXT)
    add_review(people["rafi"], people["arif"], 1, COPIED_TEXT)
    add_review(people["lamia"], people["tariq"], 5, GOOD_TEXT)

    # Coming classes of Tariq and Sara: one inside and one outside the notice period
    add_class(people["tariq"], people["sara"], "Physics", NOW + timedelta(hours=5))
    add_class(people["tariq"], people["sara"], "Physics", NOW + timedelta(days=3))

    # Arif asks Sara for weekly classes. She can accept or decline them
    add_waiting_schedule(people["arif"], people["sara"], "English", 3)

    print("Sprint 3 demo data added. All demo accounts use the same password.")
    print("  Rate a teacher:      sara.demo@example.com   -> Rate teachers -> Mitu Sultana")
    print("  Accept new classes:  sara.demo@example.com   -> My classes")
    print("  Report a review:     mitu.demo@example.com   -> My reviews")
    print("  Check reviews:       admin.demo@example.com  -> Feedback")
    print("  Cancel / reschedule: tariq.demo or sara.demo -> Schedule / My classes")


if __name__ == "__main__":
    main()
