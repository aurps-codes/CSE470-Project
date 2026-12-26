from datetime import datetime, timedelta, timezone

from bson import ObjectId
from bson.errors import InvalidId
from pymongo.errors import BulkWriteError

from app import config
from app.models.database import class_sessions_collection

# Bangladesh time (UTC+6). Used only to show times; the database keeps UTC.
LOCAL_TIMEZONE = timezone(timedelta(hours=config.CLASS_UTC_OFFSET_HOURS))


class ClassSession:
    """One class between a teacher and a student (F18).

    A weekly schedule saves one ClassSession per week. All classes made together share
    the same series_id, so the whole schedule can be shown or removed at once."""

    def __init__(
        self, series_id, teacher, student, subject, note, start_at, duration_minutes, class_number, series_size
    ):
        self.series_id = series_id              # ObjectId shared by every class of one schedule
        self.teacher_id = teacher["_id"]
        self.teacher_name = teacher["full_name"]   # saved here so lists need no extra lookup
        self.student_id = student["_id"]
        self.student_name = student["full_name"]
        self.subject = subject
        self.note = note                        # optional, e.g. "Bring the chapter 3 sheet"
        self.start_at = start_at                # UTC datetime
        self.end_at = start_at + timedelta(minutes=duration_minutes)
        self.duration_minutes = duration_minutes
        self.class_number = class_number        # 1, 2, 3 ... inside its schedule
        self.series_size = series_size          # how many classes the schedule has
        self.status = "scheduled"               # F16 (sprint 3) will add "cancelled"
        self.created_at = datetime.now(timezone.utc)

    def to_document(self):
        return {
            "series_id": self.series_id,
            "teacher_id": self.teacher_id,
            "teacher_name": self.teacher_name,
            "student_id": self.student_id,
            "student_name": self.student_name,
            "subject": self.subject,
            "note": self.note,
            "start_at": self.start_at,
            "end_at": self.end_at,
            "duration_minutes": self.duration_minutes,
            "class_number": self.class_number,
            "series_size": self.series_size,
            "status": self.status,
            "created_at": self.created_at,
        }

    @staticmethod
    def to_public(document):
        start_local = document["start_at"].astimezone(LOCAL_TIMEZONE)
        end_local = document["end_at"].astimezone(LOCAL_TIMEZONE)
        return {
            "id": str(document["_id"]),
            "series_id": str(document["series_id"]),
            "teacher_id": str(document["teacher_id"]),
            "teacher_name": document["teacher_name"],
            "student_id": str(document["student_id"]),
            "student_name": document["student_name"],
            "subject": document["subject"],
            "note": document["note"],
            "start_at": document["start_at"],
            "end_at": document["end_at"],
            # Bangladesh date and times, so every browser shows the same clock time
            "local_date": start_local.date().isoformat(),
            "local_start": start_local.strftime("%H:%M"),
            "local_end": end_local.strftime("%H:%M"),
            "duration_minutes": document["duration_minutes"],
            "class_number": document["class_number"],
            "series_size": document["series_size"],
            "status": document["status"],
        }


# Database operations for class sessions

def insert_many(sessions):
    """Save all classes of one schedule. Returns False when one of them breaks the
    "one class per slot" index (someone booked the same time a moment earlier).
    In that case nothing of this schedule is kept."""
    if not sessions:
        return True
    documents = [session.to_document() for session in sessions]
    try:
        class_sessions_collection.insert_many(documents, ordered=True)
    except BulkWriteError:
        delete_series(sessions[0].series_id)   # remove the classes saved before the error
        return False
    return True


def find_scheduled_between(user_ids, range_start, range_end):
    """Scheduled classes of any of these users (as teacher or as student)
    that overlap the time range. Used to find double bookings."""
    return list(
        class_sessions_collection.find(
            {
                "status": "scheduled",
                "$or": [{"teacher_id": {"$in": user_ids}}, {"student_id": {"$in": user_ids}}],
                "start_at": {"$lt": range_end},
                "end_at": {"$gt": range_start},
            }
        )
    )


def find_for_teacher(teacher_id, range_start, range_end):
    query = {"teacher_id": teacher_id, "start_at": {"$gte": range_start, "$lt": range_end}}
    return list(class_sessions_collection.find(query).sort("start_at", 1))


def find_for_students(student_ids, range_start, range_end):
    # One student, or all the children of a parent
    query = {"student_id": {"$in": student_ids}, "start_at": {"$gte": range_start, "$lt": range_end}}
    return list(class_sessions_collection.find(query).sort("start_at", 1))


def find_upcoming_for_user(user_id, now):
    query = {
        "status": "scheduled",
        "end_at": {"$gt": now},
        "$or": [{"teacher_id": user_id}, {"student_id": user_id}],
    }
    return list(class_sessions_collection.find(query).sort("start_at", 1))


def find_starting_between(range_start, range_end):
    """Everyone's scheduled classes that start in this time range (for reminders, F19)."""
    query = {"status": "scheduled", "start_at": {"$gt": range_start, "$lte": range_end}}
    return list(class_sessions_collection.find(query))


def find_by_id(class_id):
    # class_id is an ObjectId
    return class_sessions_collection.find_one({"_id": class_id})


def find_series(series_id):
    try:
        object_id = ObjectId(series_id)
    except (InvalidId, TypeError):
        return []   # the id in the URL is not a valid MongoDB id
    return list(class_sessions_collection.find({"series_id": object_id}).sort("start_at", 1))


def delete_series(series_id):
    result = class_sessions_collection.delete_many({"series_id": series_id})
    return result.deleted_count


def has_started_class(teacher_id, student_id, now):
    """True when this student has had at least one class with this teacher
    (a class whose start time has passed). Reviews (F10) need this."""
    query = {"teacher_id": teacher_id, "student_id": student_id, "status": "scheduled", "start_at": {"$lte": now}}
    return class_sessions_collection.find_one(query) is not None


def teachers_of_student(student_id, now):
    """The teachers a student has had classes with: [{teacher_id, teacher_name, classes_taken}]."""
    pipeline = [
        {"$match": {"student_id": student_id, "status": "scheduled", "start_at": {"$lte": now}}},
        {
            "$group": {
                "_id": "$teacher_id",
                "teacher_name": {"$last": "$teacher_name"},
                "subjects": {"$addToSet": "$subject"},
                "classes_taken": {"$sum": 1},
            }
        },
        {"$sort": {"teacher_name": 1}},
    ]
    return [
        {
            "teacher_id": row["_id"],
            "teacher_name": row["teacher_name"],
            "subjects": sorted(row["subjects"]),
            "classes_taken": row["classes_taken"],
        }
        for row in class_sessions_collection.aggregate(pipeline)
    ]