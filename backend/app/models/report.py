"""A parent's progress report about one student for half a month (R17 / F17).

Days 1-15 are one period and day 16 to the end of the month is the other, so there are
two reports a month. There is one report per student per period; all linked parents share it.
"""

from datetime import datetime, timezone

from bson import ObjectId
from bson.errors import InvalidId

from app.models.database import reports_collection


class Report:
    def __init__(self, student, period_start, period_end, summary, classes, homework):
        self.student_id = student["_id"]
        self.student_name = student["full_name"]
        self.period_start = period_start        # "YYYY-MM-DD" text
        self.period_end = period_end            # "YYYY-MM-DD" text
        self.summary = summary                  # the headline numbers
        self.classes = classes                  # one entry per class, with its attendance
        self.homework = homework                # one entry per homework, with its score
        self.generated_at = datetime.now(timezone.utc)

    def to_document(self):
        return {
            "student_id": self.student_id,
            "student_name": self.student_name,
            "period_start": self.period_start,
            "period_end": self.period_end,
            "summary": self.summary,
            "classes": self.classes,
            "homework": self.homework,
            "generated_at": self.generated_at,
        }

    @staticmethod
    def to_public(document):
        return {
            "id": str(document["_id"]),
            "student_id": str(document["student_id"]),
            "student_name": document["student_name"],
            "period_start": document["period_start"],
            "period_end": document["period_end"],
            "summary": document["summary"],
            "classes": document["classes"],
            "homework": document["homework"],
            "generated_at": document["generated_at"],
        }


# Database operations for reports

def save(report):
    """Create the report of this student and period, or replace its contents with newer ones."""
    key = {"student_id": report.student_id, "period_start": report.period_start}
    reports_collection.update_one(
        key,
        # auto_sent_to: parents who already got this report automatically
        {"$set": report.to_document(), "$setOnInsert": {"auto_sent_to": []}},
        upsert=True,
    )
    return reports_collection.find_one(key)


def find_by_id(report_id):
    try:
        object_id = ObjectId(report_id)
    except (InvalidId, TypeError):
        return None   # the id in the URL is not a valid MongoDB id
    return reports_collection.find_one({"_id": object_id})


def find_by_students(student_ids):
    cursor = reports_collection.find({"student_id": {"$in": student_ids}})
    return list(cursor.sort([("period_start", -1), ("student_name", 1)]))   # newest first


def was_auto_sent(student_id, period_start, parent_id):
    query = {"student_id": student_id, "period_start": period_start, "auto_sent_to": parent_id}
    return reports_collection.find_one(query) is not None


def claim_auto_send(report_id, parent_id):
    # One database step, so the same email cannot be sent twice
    result = reports_collection.update_one(
        {"_id": report_id, "auto_sent_to": {"$ne": parent_id}},
        {"$addToSet": {"auto_sent_to": parent_id}},
    )
    return result.modified_count == 1


def release_auto_send(report_id, parent_id):
    # The email failed: try again at the next check
    reports_collection.update_one({"_id": report_id}, {"$pull": {"auto_sent_to": parent_id}})
