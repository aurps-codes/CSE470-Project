"""Students rate teachers (R10 / F10).

Rules:
  - only a student can write a review, and only about a teacher they have had a class
    with (a class from the schedule, F18, that has already started), so reviews are real
  - one review per student per teacher; the student can edit or delete it
  - the teacher's average rating is calculated from the reviews every time it is shown,
    so it updates the moment a review is added, changed or deleted
"""

from datetime import datetime, timezone

from bson import ObjectId
from bson.errors import InvalidId

from app.exceptions import AppError
from app.models import class_session as class_model
from app.models import review as review_model
from app.models import user as user_model
from app.models.review import Review

REVIEW_RULE = "You can rate a teacher after your first class with them."


def _get_teacher_or_404(teacher_id):
    try:
        object_id = ObjectId(teacher_id)
    except (InvalidId, TypeError):
        raise AppError("Teacher not found.", 404)
    teacher = user_model.find_by_id(object_id)
    if teacher is None or teacher["role"] != "teacher":
        raise AppError("Teacher not found.", 404)
    return teacher


def _get_own_review_or_404(review_id, student):
    review = review_model.find_by_id(review_id)
    if review is None or review["student_id"] != student["_id"]:
        raise AppError("Review not found.", 404)   # same message, so ids of other reviews are not revealed
    return review


def _clean_comment(comment):
    return comment if comment else None   # empty text becomes "no comment"


def _has_had_class(student, teacher_id):
    return class_model.has_started_class(teacher_id, student["_id"], datetime.now(timezone.utc))


def get_teacher_reviews(teacher_id, user):
    """Everything the tutor profile page needs. Returns (teacher, summary, reviews, my_review, can_review, rule)."""
    teacher = _get_teacher_or_404(teacher_id)
    summary = review_model.rating_summaries([teacher["_id"]])[teacher["_id"]]
    reviews = review_model.find_by_teacher(teacher["_id"])

    my_review, can_review, rule = None, False, None
    if user["role"] == "student":
        my_review = next((r for r in reviews if r["student_id"] == user["_id"]), None)
        if my_review is None:
            can_review = _has_had_class(user, teacher["_id"])
            rule = None if can_review else REVIEW_RULE
    return teacher, summary, reviews, my_review, can_review, rule


def list_my_teachers(student):
    """Teachers the student has had classes with, with their rating and the student's own review."""
    teachers = class_model.teachers_of_student(student["_id"], datetime.now(timezone.utc))
    summaries = review_model.rating_summaries([item["teacher_id"] for item in teachers])
    my_reviews = {review["teacher_id"]: review for review in review_model.find_by_student(student["_id"])}
    for item in teachers:
        item["summary"] = summaries[item["teacher_id"]]
        item["my_review"] = my_reviews.get(item["teacher_id"])
    return teachers


def create_review(data, student):
    teacher = _get_teacher_or_404(data.teacher_id)

    if review_model.find_one(student["_id"], teacher["_id"]) is not None:
        raise AppError("You have already reviewed this teacher. You can edit your review instead.", 409)

    if not _has_had_class(student, teacher["_id"]):
        raise AppError(REVIEW_RULE, 403)

    review = Review(student, teacher["_id"], data.rating, _clean_comment(data.comment))
    review_id = review_model.insert_review(review)
    if review_id is None:
        raise AppError("You have already reviewed this teacher.", 409)   # double click
    return review_model.find_by_id(str(review_id))


def update_review(review_id, data, student):
    review = _get_own_review_or_404(review_id, student)
    review_model.update_review(review["_id"], data.rating, _clean_comment(data.comment))
    return review_model.find_by_id(review_id)


def delete_review(review_id, student):
    review = _get_own_review_or_404(review_id, student)
    review_model.delete_by_id(review["_id"])