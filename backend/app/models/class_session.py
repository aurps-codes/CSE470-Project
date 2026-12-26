from datetime import datetime, timedelta, timezone

from bson import ObjectId
from bson.errors import InvalidId
from pymongo.errors import BulkWriteError, DuplicateKeyError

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
        # pending    the teacher asked, the student has not answered yet
        # scheduled  the student accepted, the class will take place
        # declined   the student said no
        # cancelled  someone cancelled it later (F16)
        self.status = "scheduled"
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
            # Cancelling and rescheduling (F16). Classes saved in sprint 2 do not have these
            # fields, so .get() is used instead of [...]
            "decline_reason": document.get("decline_reason"),
            "cancelled_by": document.get("cancelled_by"),          # "teacher" or "student"
            "cancel_reason": document.get("cancel_reason"),
            "late_cancel": document.get("late_cancel", False),
            "reschedule_count": document.get("reschedule_count", 0),
            "reschedule_request": ClassSession.request_to_public(document.get("reschedule_request")),
        }

    @staticmethod
    def request_to_public(request):
        """A waiting request to move the class, or None."""
        if request is None:
            return None
        start_local = request["start_at"].astimezone(LOCAL_TIMEZONE)
        end_local = request["end_at"].astimezone(LOCAL_TIMEZONE)
        return {
            "requested_by": request["requested_by"],               # "teacher" or "student"
            "reason": request["reason"],
            "holiday_name": request["holiday_name"],
            "local_date": start_local.date().isoformat(),
            "local_start": start_local.strftime("%H:%M"),
            "local_end": end_local.strftime("%H:%M"),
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


def find_pending_of_teacher(teacher_id, range_start, range_end):
    """Classes this teacher has offered in this time range that nobody has answered yet."""
    query = {
        "teacher_id": teacher_id,
        "status": "pending",
        "start_at": {"$lt": range_end},
        "end_at": {"$gt": range_start},
    }
    return list(class_sessions_collection.find(query))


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


def count_students_of_teacher(teacher_id, now):
    """How many different students have had a class with this teacher."""
    query = {"teacher_id": teacher_id, "status": "scheduled", "start_at": {"$lte": now}}
    return len(class_sessions_collection.distinct("student_id", query))


# ----- The student accepts or declines a new schedule (F18) -----

def find_unanswered(user_id, now):
    """Pending and declined classes of this user that have not started yet."""
    query = {
        "status": {"$in": ["pending", "declined"]},
        "start_at": {"$gt": now},
        "$or": [{"teacher_id": user_id}, {"student_id": user_id}],
    }
    return list(class_sessions_collection.find(query).sort("start_at", 1))


def count_waiting_schedules(teacher_id, student_id, now):
    """How many schedules of this teacher are waiting for this student's answer."""
    query = {"teacher_id": teacher_id, "student_id": student_id, "status": "pending", "start_at": {"$gt": now}}
    return len(class_sessions_collection.distinct("series_id", query))


def accept_classes(class_ids, now):
    """pending -> scheduled for all these classes, or for none of them."""
    accepted_at = now.replace(microsecond=0)
    try:
        result = class_sessions_collection.update_many(
            {"_id": {"$in": class_ids}, "status": "pending"},
            {"$set": {"status": "scheduled", "accepted_at": accepted_at}},
        )
    except DuplicateKeyError:
        # One of them got another class at the same moment. Undo the classes accepted before the error
        class_sessions_collection.update_many(
            {"_id": {"$in": class_ids}, "accepted_at": accepted_at},
            {"$set": {"status": "pending", "accepted_at": None}},
        )
        return False
    return result.modified_count > 0


def decline_classes(class_ids, reason):
    result = class_sessions_collection.update_many(
        {"_id": {"$in": class_ids}, "status": "pending"},
        {"$set": {"status": "declined", "decline_reason": reason}},
    )
    return result.modified_count > 0


def delete_unanswered(series_id):
    """Delete the pending and declined classes of a schedule. Accepted classes are never deleted here."""
    result = class_sessions_collection.delete_many(
        {"series_id": series_id, "status": {"$in": ["pending", "declined"]}}
    )
    return result.deleted_count


# ----- Cancel and reschedule (F16) -----
# Every update repeats the condition ("still scheduled", "still the same request") in its
# filter. If the other person changed the class a moment earlier, nothing matches and the
# function returns False, so two clicks at the same time cannot both succeed.

def cancel_class(class_id, cancelled_by, user_id, reason, late):
    result = class_sessions_collection.update_one(
        {"_id": class_id, "status": "scheduled"},
        {
            "$set": {
                "status": "cancelled",
                "cancelled_by": cancelled_by,            # "teacher" or "student"
                "cancelled_by_id": user_id,
                "cancelled_at": datetime.now(timezone.utc),
                "cancel_reason": reason,
                "late_cancel": late,
                "reschedule_request": None,              # a waiting request is no longer needed
            }
        },
    )
    return result.modified_count == 1


def save_request(class_id, request):
    """Save a request to move the class. Only one can wait at a time."""
    result = class_sessions_collection.update_one(
        {"_id": class_id, "status": "scheduled", "reschedule_request": None},
        {"$set": {"reschedule_request": request}},
    )
    return result.modified_count == 1


def remove_request(class_id, request):
    result = class_sessions_collection.update_one(
        {"_id": class_id, "reschedule_request.requested_at": request["requested_at"]},
        {"$set": {"reschedule_request": None}},
    )
    return result.modified_count == 1


def move_class(class_id, request):
    """The request was accepted: give the class its new time."""
    try:
        result = class_sessions_collection.update_one(
            {"_id": class_id, "status": "scheduled", "reschedule_request.requested_at": request["requested_at"]},
            {
                "$set": {
                    "start_at": request["start_at"],
                    "end_at": request["end_at"],
                    "reschedule_request": None,
                },
                "$inc": {"reschedule_count": 1},
            },
        )
    except DuplicateKeyError:
        return False   # one of them got another class at that time a moment ago
    return result.modified_count == 1


def find_with_request(user_id, now):
    """Classes of this user that have not started and have a waiting request."""
    query = {
        "status": "scheduled",
        "start_at": {"$gt": now},
        "reschedule_request": {"$ne": None},
        "$or": [{"teacher_id": user_id}, {"student_id": user_id}],
    }
    return list(class_sessions_collection.find(query).sort("start_at", 1))


def count_late_cancellations(user_id, since):
    query = {"cancelled_by_id": user_id, "late_cancel": True, "cancelled_at": {"$gte": since}}
    return class_sessions_collection.count_documents(query)


def count_ended(class_ids, now):
    """How many of these classes are over (and were not cancelled)."""
    query = {"_id": {"$in": class_ids}, "status": "scheduled", "end_at": {"$lt": now}}
    return class_sessions_collection.count_documents(query)
