from datetime import datetime, timezone

from bson import ObjectId
from bson.errors import InvalidId
from pymongo.errors import DuplicateKeyError

from app.models.database import reviews_collection


class Review:
    """A student's rating (1 to 5 stars) and comment about a teacher (F10).
    A student can review each teacher only once, and can change or delete it later."""

    def __init__(self, student, teacher_id, rating, comment):
        self.student_id = student["_id"]
        self.student_name = student["full_name"]   # saved here so lists need no extra lookup
        self.teacher_id = teacher_id
        self.rating = rating                       # whole number from 1 to 5
        self.comment = comment                     # may be None
        self.created_at = datetime.now(timezone.utc)
        self.updated_at = None                     # set when the student edits the review

    def to_document(self):
        return {
            "student_id": self.student_id,
            "student_name": self.student_name,
            "teacher_id": self.teacher_id,
            "rating": self.rating,
            "comment": self.comment,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
        }

    @staticmethod
    def to_public(document, current_user_id=None):
        return {
            "id": str(document["_id"]),
            "student_id": str(document["student_id"]),
            "student_name": document["student_name"],
            "teacher_id": str(document["teacher_id"]),
            "rating": document["rating"],
            "comment": document["comment"],
            "created_at": document["created_at"],
            "updated_at": document["updated_at"],
            "is_mine": current_user_id is not None and document["student_id"] == current_user_id,
        }


# Database operations for reviews

def insert_review(review):
    # Returns None when this student has already reviewed this teacher
    try:
        result = reviews_collection.insert_one(review.to_document())
    except DuplicateKeyError:
        return None
    return result.inserted_id


def find_by_id(review_id):
    try:
        object_id = ObjectId(review_id)
    except (InvalidId, TypeError):
        return None   # the id in the URL is not a valid MongoDB id
    return reviews_collection.find_one({"_id": object_id})


def find_by_teacher(teacher_id):
    cursor = reviews_collection.find({"teacher_id": teacher_id})
    return list(cursor.sort([("created_at", -1), ("_id", -1)]))   # newest first


def find_one(student_id, teacher_id):
    return reviews_collection.find_one({"student_id": student_id, "teacher_id": teacher_id})


def find_by_student(student_id):
    return list(reviews_collection.find({"student_id": student_id}))


def update_review(review_id, rating, comment):
    reviews_collection.update_one(
        {"_id": review_id},
        {"$set": {"rating": rating, "comment": comment, "updated_at": datetime.now(timezone.utc)}},
    )


def delete_by_id(review_id):
    result = reviews_collection.delete_one({"_id": review_id})
    return result.deleted_count == 1


def rating_summaries(teacher_ids):
    """Average rating and number of reviews for each teacher, worked out by MongoDB:
    {teacher_id: {"average": 4.5, "count": 2, "stars": {5: 1, 4: 1, ...}}}.

    The average is always calculated from the reviews collection, so it changes the moment
    a review is added, edited or deleted and can never be out of date."""
    pipeline = [
        {"$match": {"teacher_id": {"$in": teacher_ids}}},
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