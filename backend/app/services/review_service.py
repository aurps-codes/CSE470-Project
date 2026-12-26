"""Students rate teachers (R10 / F10).

Rules:
  - only a student who has CHECKED IN to a class with the teacher can write a review.
    Being on the teacher's calendar is not enough: someone who never came cannot judge
  - one review per student per teacher; the student can edit or delete it
  - nobody except the admin can find out who wrote a review (see models/review.py)
  - phone numbers, emails, links and the student's own name are refused
  - suspicious reviews are flagged, and anyone can report a review. The admin decides (F14)
  - a review the admin has hidden cannot be edited or deleted. Otherwise the student could
    delete it and post the same thing again
"""

from datetime import datetime, timezone

from bson import ObjectId
from bson.errors import InvalidId
from pymongo.errors import DuplicateKeyError

from app import config
from app.exceptions import AppError
from app.models import attendance as attendance_model
from app.models import class_session as class_model
from app.models import review as review_model
from app.models import review_report as report_model
from app.models import user as user_model
from app.models.review import Review
from app.models.review_report import ReviewReport
from app.services import reliability_service, review_check_service

REVIEW_RULE = "You can rate a teacher after you have checked in to a class with them."


def _get_teacher_or_404(teacher_id):
    try:
        object_id = ObjectId(teacher_id)
    except (InvalidId, TypeError):
        raise AppError("Teacher not found.", 404)
    teacher = user_model.find_by_id(object_id)
    if teacher is None or teacher["role"] != "teacher":
        raise AppError("Teacher not found.", 404)
    return teacher


def _get_own_review(review_id, student):
    review = review_model.find_by_public_id(review_id)
    if review is None or review["student_id"] != student["_id"]:
        raise AppError("Review not found.", 404)   # same message, so nothing is revealed about other reviews
    if review["is_hidden"]:
        raise AppError("The admin has removed this review, so it cannot be changed.", 403)
    return review


def _check_comment(comment, student, teacher):
    comment = comment if comment else None   # empty text becomes "no comment"
    problem = review_check_service.find_problem(comment, student, teacher)
    if problem is not None:
        raise AppError(problem, 400)
    return comment


def get_teacher_reviews(teacher_id, user):
    """Everything the tutor profile page needs."""
    teacher = _get_teacher_or_404(teacher_id)
    my_review, can_review, rule, easy_to_guess = None, False, None, False

    if user["role"] == "student":
        my_review = review_model.find_one(user["_id"], teacher["_id"])
        if my_review is None:
            can_review = attendance_model.has_checked_in(teacher["_id"], user["_id"])
            rule = None if can_review else REVIEW_RULE
        # With one or two students, a teacher can guess who wrote a review
        students = class_model.count_students_of_teacher(teacher["_id"], datetime.now(timezone.utc))
        easy_to_guess = students < config.FEW_STUDENTS

    # The student's own review is shown separately, so it is left out of the list
    reviews = [
        review for review in review_model.find_visible_by_teacher(teacher["_id"]) if review["student_id"] != user["_id"]
    ]
    return {
        "teacher": teacher,
        "summary": review_model.rating_summaries([teacher["_id"]])[teacher["_id"]],
        "reviews": reviews,
        "my_reports": report_model.find_by_reporter(user["_id"]),
        "my_review": my_review,
        "can_review": can_review,
        "rule": rule,
        "easy_to_guess": easy_to_guess,
        "reliability": reliability_service.get_reliability(teacher),
    }


def list_my_teachers(student):
    """Teachers the student has had classes with, with their rating and the student's own review."""
    teachers = class_model.teachers_of_student(student["_id"], datetime.now(timezone.utc))
    summaries = review_model.rating_summaries([item["teacher_id"] for item in teachers])
    my_reviews = {review["teacher_id"]: review for review in review_model.find_by_student(student["_id"])}
    for item in teachers:
        item["summary"] = summaries[item["teacher_id"]]
        item["my_review"] = my_reviews.get(item["teacher_id"])
        item["can_review"] = item["my_review"] is None and attendance_model.has_checked_in(
            item["teacher_id"], student["_id"]
        )
    return teachers


def create_review(data, student):
    teacher = _get_teacher_or_404(data.teacher_id)

    if review_model.find_one(student["_id"], teacher["_id"]) is not None:
        raise AppError("You have already reviewed this teacher.", 409)
    if not attendance_model.has_checked_in(teacher["_id"], student["_id"]):
        raise AppError(REVIEW_RULE, 403)

    comment = _check_comment(data.comment, student, teacher)
    flags = review_check_service.find_flags(data.rating, comment, student, teacher)
    try:
        return review_model.insert_review(Review(student, teacher["_id"], data.rating, comment, flags))
    except DuplicateKeyError:
        raise AppError("You have already reviewed this teacher.", 409)   # double click


def update_review(review_id, data, student):
    review = _get_own_review(review_id, student)
    teacher = _get_teacher_or_404(review["teacher_id"])
    comment = _check_comment(data.comment, student, teacher)

    if data.rating == review["rating"] and comment == review["comment"]:
        return review   # nothing changed

    flags = review_check_service.find_flags(data.rating, comment, student, teacher)
    if not review_model.update_review(review, data.rating, comment, flags):
        raise AppError("The admin has removed this review, so it cannot be changed.", 403)
    return review_model.find_by_public_id(review_id)


def delete_review(review_id, student):
    review = _get_own_review(review_id, student)
    if report_model.count_open(review["_id"]) > 0:
        raise AppError("Someone has reported this review. You can delete it after the admin has checked it.", 409)
    review_model.delete_by_id(review["_id"])
    report_model.delete_by_review(review["_id"])


def report_review(review_id, data, user):
    """A teacher, student or parent tells the admin that a review looks fake or harmful.
    The review stays visible until the admin decides, so a teacher cannot use reports to
    take down every bad rating."""
    if user["role"] == "admin":
        raise AppError("Admins decide about reviews on the Feedback page.", 403)

    review = review_model.find_by_public_id(review_id)
    if review is None or review["is_hidden"]:
        raise AppError("Review not found.", 404)
    if review["student_id"] == user["_id"]:
        raise AppError("This is your own review. You can edit or delete it.", 400)

    earlier = report_model.find_one(review["_id"], user["_id"])
    if earlier is not None:
        if earlier["status"] == "open":
            raise AppError("You have already reported this review. The admin will check it.", 409)
        changed_since = review["updated_at"] is not None and review["updated_at"] > earlier["decided_at"]
        if not changed_since:
            raise AppError("The admin has already checked your report and kept this review.", 409)
        report_model.delete_report(earlier["_id"])   # the review was edited, so a new report is fair

    if report_model.count_open_by_reporter(user["_id"]) >= config.MAX_OPEN_REPORTS:
        raise AppError(f"You already have {config.MAX_OPEN_REPORTS} open reports. Please wait for the admin.", 409)

    details = data.details if data.details else None
    if not report_model.insert_report(ReviewReport(review["_id"], user, data.reason, details)):
        raise AppError("You have already reported this review.", 409)
    review_model.mark_for_check(review["_id"])
