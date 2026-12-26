"""Check-in and check-out of one class (R20 / F20)."""

from datetime import datetime, timezone

from pymongo.errors import DuplicateKeyError

from app.models.database import attendance_collection

ROLES = ("teacher", "student")
TIME_FIELDS = [f"{role}_{action}" for role in ROLES for action in ("check_in", "check_out")]


class Attendance:
    """One document per class. The four times start empty; when all four are filled,
    the class counts as completed (completed_at is set).

    This is kept apart from class_sessions on purpose: the calendar, reviews and the
    double-booking indexes rely on a class staying "scheduled"."""

    def __init__(self, class_session):
        self.class_id = class_session["_id"]
        self.teacher_id = class_session["teacher_id"]
        self.student_id = class_session["student_id"]
        self.created_at = datetime.now(timezone.utc)

    def to_document(self):
        document = {
            "class_id": self.class_id,
            "teacher_id": self.teacher_id,
            "student_id": self.student_id,
            "completed_at": None,
            "created_at": self.created_at,
        }
        document.update({field: None for field in TIME_FIELDS})
        return document


# Database operations for attendance

def find_by_class(class_id):
    return attendance_collection.find_one({"class_id": class_id})


def find_by_classes(class_ids):
    return {item["class_id"]: item for item in attendance_collection.find({"class_id": {"$in": class_ids}})}


def ensure_exists(class_session):
    if find_by_class(class_session["_id"]) is None:
        try:
            attendance_collection.insert_one(Attendance(class_session).to_document())
        except DuplicateKeyError:
            pass


def set_time_once(class_id, field, moment):
    """Fill one time, only if it is still empty. Returns False if it was already filled."""
    result = attendance_collection.update_one({"class_id": class_id, field: None}, {"$set": {field: moment}})
    return result.modified_count == 1


def mark_completed_if_full(class_id, moment):
    # One database step: completed only when all four times are filled
    query = {"class_id": class_id, "completed_at": None}
    query.update({field: {"$ne": None} for field in TIME_FIELDS})
    attendance_collection.update_one(query, {"$set": {"completed_at": moment}})


# Aurpita, sprint 3: used by the review rules (F10) and the reliability score (F16)

def has_checked_in(teacher_id, student_id):
    """True when the student has checked in to at least one class with this teacher."""
    query = {"teacher_id": teacher_id, "student_id": student_id, "student_check_in": {"$ne": None}}
    return attendance_collection.find_one(query) is not None


def has_completed_class(teacher_id, student_id):
    """True when both of them checked in and out of at least one class."""
    query = {"teacher_id": teacher_id, "student_id": student_id, "completed_at": {"$ne": None}}
    return attendance_collection.find_one(query) is not None


def find_missed_by(user_id, role, since):
    """Classes where the other person checked in, but this user did not. role = the user's role.
    An attendance document is made at the first check-in, so created_at is the class day."""
    other_role = "student" if role == "teacher" else "teacher"
    query = {
        f"{role}_id": user_id,
        f"{role}_check_in": None,
        f"{other_role}_check_in": {"$ne": None},
        "created_at": {"$gte": since},
    }
    return list(attendance_collection.find(query))
