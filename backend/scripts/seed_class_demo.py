"""Make a class that is happening right now, to demonstrate R9 and R20.

    python -m scripts.seed_class_demo            (add it, replacing the previous demo class)
    python -m scripts.seed_class_demo --remove   (delete it)

It is a 30-minute Physics class between the demo teacher (Tariq) and demo student (Sara)
that started 21 minutes ago, so joining, check-in and check-out are all open for the
next 9 minutes of class (check-in closes when the class ends). Run scripts.seed_demo first.
"""

import sys
from datetime import datetime, timedelta, timezone

from bson import ObjectId

from app.models import class_session as class_model
from app.models import user as user_model
from app.models.class_session import ClassSession
from app.models.database import (
    attendance_collection,
    class_rooms_collection,
    class_sessions_collection,
    create_indexes,
)

NOTE = "Demo class (R9/R20)"


def remove():
    ids = [item["_id"] for item in class_sessions_collection.find({"note": NOTE})]
    for collection in (attendance_collection, class_rooms_collection):
        collection.delete_many({"class_id": {"$in": ids}})
    class_sessions_collection.delete_many({"_id": {"$in": ids}})


def main():
    create_indexes()
    remove()
    if "--remove" in sys.argv:
        print("Demo class removed.")
        return

    teacher = user_model.find_by_email("tariq.demo@example.com")
    student = user_model.find_by_email("sara.demo@example.com")
    if teacher is None or student is None:
        sys.exit("Demo accounts are missing. Run:  python -m scripts.seed_demo")

    start = datetime.now(timezone.utc).replace(second=0, microsecond=0) - timedelta(minutes=21)
    lesson = ClassSession(ObjectId(), teacher, student, "Physics", NOTE, start, 30, 1, 1)
    if not class_model.insert_many([lesson]):
        sys.exit("Tariq or Sara already has a class starting at that minute. Try again in a minute.")
    print("Demo class added. Log in as Tariq or Sara and open Attendance. You have about 9 minutes.")


if __name__ == "__main__":
    main()
