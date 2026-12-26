"""Demonstrate R19: two upcoming classes, sample payment reminders and course approvals.

    python -m scripts.seed_reminder_demo                        (demo student Sara)
    python -m scripts.seed_reminder_demo --student you@mail.com (your own student account,
                                                                 to receive the real email)
    python -m scripts.seed_reminder_demo --remove

Keep the backend running: its reminder job creates and emails the reminders within a minute.
The payments and course reviews are only samples, made with the functions the real
features call. No real payment or course verification is created.
"""

import sys
from datetime import date, datetime, timedelta, timezone

from bson import ObjectId

from app.models import class_session as class_model
from app.models import user as user_model
from app.models.class_session import ClassSession
from app.models.database import class_sessions_collection, create_indexes, notifications_collection
from app.services import notification_service

NOTE = "Demo class (R19)"


def remove():
    ids = [item["_id"] for item in class_sessions_collection.find({"note": NOTE})]
    keys = [f"class:{class_id}:{stage}" for class_id in ids for stage in ("1h", "24h")]
    notifications_collection.delete_many({"$or": [{"dedupe_key": {"$in": keys}}, {"dedupe_key": {"$regex": "^(payment|verification):demo"}}]})
    class_sessions_collection.delete_many({"_id": {"$in": ids}})


def main():
    create_indexes()
    remove()
    if "--remove" in sys.argv:
        print("Demo reminders removed.")
        return

    email = "sara.demo@example.com"
    if "--student" in sys.argv:
        email = sys.argv[sys.argv.index("--student") + 1].lower()
    teacher = user_model.find_by_email("tariq.demo@example.com")
    student = user_model.find_by_email(email)
    if teacher is None or student is None or student["role"] != "student":
        sys.exit("Need the demo teacher and a student account. Run:  python -m scripts.seed_demo")

    # One class soon ("starting soon") and one later today or tomorrow ("upcoming")
    now = datetime.now(timezone.utc).replace(second=0, microsecond=0)
    for subject, wait in (("Physics", timedelta(minutes=30)), ("Higher Math", timedelta(hours=20))):
        lesson = ClassSession(ObjectId(), teacher, student, subject, NOTE, now + wait, 30, 1, 1)
        if not class_model.insert_many([lesson]):
            print(f"Skipped the {subject} class: that time is already booked.")

    # Payments for the student
    payment = f"demo-{student['_id']}"
    today = date.today()
    notification_service.notify_payment_received(student["_id"], payment + "-old", 1200)
    notification_service.remind_payment_due(student["_id"], payment + "-math", 2000, today + timedelta(days=7))
    notification_service.remind_payment_due(student["_id"], payment, 1500, today + timedelta(days=3))

    # Course reviews for the teacher
    for subject, approved in (("Higher Math", True), ("Chemistry", False)):
        request = {"_id": f"demo-{subject}", "teacher_id": teacher["_id"], "subject": subject}
        notification_service.notify_course_review(request, approved, "The certificate photo is not clear")

    print(f"Added. Open Notifications as {email} and as tariq.demo@example.com.")
    print("Class reminders appear within a minute.")


if __name__ == "__main__":
    main()
