"""Student reviews of teachers (R10 / F10), and what the admin needs to check them (R14 / F14).

Privacy: the teacher, other students and parents must never find out who wrote a review.
  - to_public() has no student id and no student name, so they are never sent to the browser
  - the id sent to the browser is a random public_id. A MongoDB id cannot be used, because
    it contains the exact time it was made, and that would give the student away
  - only the month is shown, not the day (a teacher knows who had a class on which day)
Only to_admin() contains the student, because the admin has to investigate fake reviews.
"""

import re
import uuid
from datetime import datetime, timezone

from app.models.class_session import LOCAL_TIMEZONE
from app.models.database import reviews_collection

VISIBLE = {"is_hidden": {"$ne": True}}   # reviews the admin has not hidden


def make_comment_key(comment):
    """"Very GOOD teacher!!" -> "verygoodteacher". Used to find copied reviews, even when
    the capital letters, spaces or punctuation were changed."""
    if not comment:
        return None
    return re.sub(r"[\W_]+", "", comment.lower())


class Review:
    """A student's rating (1 to 5 stars) and comment about a teacher.
    A student can review each teacher only once, and can change or delete it later."""

    def __init__(self, student, teacher_id, rating, comment, flags):
        self.public_id = uuid.uuid4().hex          # random id, safe to show to everyone
        self.student_id = student["_id"]
        self.teacher_id = teacher_id
        self.rating = rating                       # whole number from 1 to 5
        self.comment = comment                     # may be None
        self.flags = flags                         # automatic warnings, see review_check_service
        self.created_at = datetime.now(timezone.utc)

    def to_document(self):
        return {
            "public_id": self.public_id,
            "student_id": self.student_id,
            "teacher_id": self.teacher_id,
            "rating": self.rating,
            "comment": self.comment,
            "comment_key": make_comment_key(self.comment),
            "created_at": self.created_at,
            "updated_at": None,                    # set when the student edits the review
            "history": [],                         # older versions, so an edit cannot hide evidence
            # For the admin (F14)
            "flags": self.flags,
            "needs_check": len(self.flags) > 0,    # True = waiting for the admin's decision
            "is_hidden": False,                    # True = not shown and not counted
            "hidden_reason": None,
            "checked_at": None,
        }

    @staticmethod
    def to_public(document):
        """What everyone may see. Do not add anything here that points to the student."""
        return {
            "id": document["public_id"],
            "rating": document["rating"],
            "comment": document["comment"],
            "month": document["created_at"].astimezone(LOCAL_TIMEZONE).strftime("%B %Y"),
        }

    @staticmethod
    def to_owner(document):
        """What the student who wrote the review sees."""
        return {
            **Review.to_public(document),
            "created_at": document["created_at"],
            "updated_at": document["updated_at"],
            "is_hidden": document["is_hidden"],
            "hidden_reason": document["hidden_reason"],
        }

    @staticmethod
    def to_admin(document):
        """What the admin sees. The student's and teacher's names are added by the service."""
        return {
            **Review.to_owner(document),
            "teacher_id": str(document["teacher_id"]),
            "flags": document["flags"],
            "needs_check": document["needs_check"],
            "checked_at": document["checked_at"],
            "history": document["history"],
        }


# Database operations for reviews

def insert_review(review):
    # Raises DuplicateKeyError when this student has already reviewed this teacher
    reviews_collection.insert_one(review.to_document())
    return find_by_public_id(review.public_id)


def find_by_public_id(public_id):
    return reviews_collection.find_one({"public_id": public_id})


def find_visible_by_teacher(teacher_id):
    """A teacher's visible reviews, newest month first.

    Inside one month the order is random (by public_id). If the newest review was always
    on top, the teacher could tell that it came from the student they just taught."""
    reviews = list(reviews_collection.find({"teacher_id": teacher_id, **VISIBLE}))
    reviews.sort(key=lambda review: review["public_id"])
    reviews.sort(key=lambda review: review["created_at"].astimezone(LOCAL_TIMEZONE).strftime("%Y-%m"), reverse=True)
    return reviews


def find_one(student_id, teacher_id):
    return reviews_collection.find_one({"student_id": student_id, "teacher_id": teacher_id})


def find_by_student(student_id):
    return list(reviews_collection.find({"student_id": student_id}))


def find_for_admin(query):
    return list(reviews_collection.find(query).sort([("created_at", -1), ("_id", -1)]))


def find_same_comment(comment_key, student_id, teacher_id):
    """Another review with the same words (this student's own review of this teacher not counted)."""
    query = {
        "comment_key": comment_key,
        "$or": [{"student_id": {"$ne": student_id}}, {"teacher_id": {"$ne": teacher_id}}],
    }
    return reviews_collection.find_one(query)


def count_recent_for_teacher(teacher_id, since, except_student_id):
    query = {"teacher_id": teacher_id, "created_at": {"$gte": since}, "student_id": {"$ne": except_student_id}}
    return reviews_collection.count_documents(query)


def update_review(review, rating, comment, flags):
    """Save the student's edit. The old version is kept in "history" for the admin, and the
    new version is checked again (needs_check).
    Returns False when the admin has hidden the review in the meantime."""
    now = datetime.now(timezone.utc)
    old_version = {"rating": review["rating"], "comment": review["comment"], "replaced_at": now}
    result = reviews_collection.update_one(
        {"_id": review["_id"], **VISIBLE},
        {
            "$set": {
                "rating": rating,
                "comment": comment,
                "comment_key": make_comment_key(comment),
                "updated_at": now,
                "flags": flags,
                # A review that is already waiting for the admin stays in the queue
                "needs_check": review["needs_check"] or len(flags) > 0,
            },
            "$push": {"history": old_version},
        },
    )
    return result.matched_count == 1


def mark_for_check(review_id):
    reviews_collection.update_one({"_id": review_id}, {"$set": {"needs_check": True}})


def save_decision(review_id, is_hidden, hidden_reason):
    reviews_collection.update_one(
        {"_id": review_id},
        {
            "$set": {
                "is_hidden": is_hidden,
                "hidden_reason": hidden_reason,
                "needs_check": False,
                "checked_at": datetime.now(timezone.utc),
            }
        },
    )


def delete_by_id(review_id):
    result = reviews_collection.delete_one({"_id": review_id})
    return result.deleted_count == 1


def rating_summaries(teacher_ids):
    """Average rating and number of reviews for each teacher, worked out by MongoDB:
    {teacher_id: {"average": 4.5, "count": 2, "stars": {5: 1, 4: 1, ...}}}.

    The average is always calculated from the visible reviews, so it changes the moment a
    review is added, edited, deleted or hidden, and can never be out of date."""
    pipeline = [
        {"$match": {"teacher_id": {"$in": teacher_ids}, **VISIBLE}},
        {
            "$group": {
                "_id": "$teacher_id",
                "average": {"$avg": "$rating"},
                "count": {"$sum": 1},
                "ratings": {"$push": "$rating"},
            }
        },
    ]
    rows = {row["_id"]: row for row in reviews_collection.aggregate(pipeline)}

    result = {}
    for teacher_id in teacher_ids:
        row = rows.get(teacher_id)
        if row is None:
            result[teacher_id] = {"average": None, "count": 0, "stars": {}}
            continue
        stars = {}
        for rating in row["ratings"]:
            stars[rating] = stars.get(rating, 0) + 1   # how many 5-star, 4-star, ... reviews
        result[teacher_id] = {"average": round(row["average"], 1), "count": row["count"], "stars": stars}
    return result


def upgrade_old_reviews():
    """Reviews saved in sprint 2 have no public_id and no admin fields, and they contain the
    student's name. Add what is missing and remove the name. Runs once, when the app starts."""
    for review in reviews_collection.find({"public_id": {"$exists": False}}):
        flags = ["low_rating"] if review["rating"] <= 2 else []
        reviews_collection.update_one(
            {"_id": review["_id"]},
            {
                "$set": {
                    "public_id": uuid.uuid4().hex,
                    "comment_key": make_comment_key(review["comment"]),
                    "history": [],
                    "flags": flags,
                    "needs_check": len(flags) > 0,
                    "is_hidden": False,
                    "hidden_reason": None,
                    "checked_at": None,
                },
                "$unset": {"student_name": ""},
            },
        )
