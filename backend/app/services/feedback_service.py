"""The admin monitors feedback quality (R14 / F14).

  - totals, the average of all ratings, and one row per teacher
  - the reviews that need a decision: low ratings, suspicious reviews and reported reviews
  - the decision: keep a review, or hide it (then it is not shown and not counted)
"""

from bson import ObjectId
from bson.errors import InvalidId

from app import config
from app.exceptions import AppError
from app.models import review as review_model
from app.models import review_report as report_model
from app.models import user as user_model
from app.models.review_report import REPORT_REASONS
from app.services import reliability_service
from app.services.review_check_service import FLAG_LABELS

# The tabs on the admin page and the reviews each one shows
VIEWS = {
    "needs_check": {"needs_check": True},
    "negative": {"rating": {"$lte": 2}, "is_hidden": False},
    "hidden": {"is_hidden": True},
    "all": {},
}


def _average(reviews):
    if not reviews:
        return None
    return round(sum(review["rating"] for review in reviews) / len(reviews), 1)


def _teacher_row(teacher, reviews):
    """One line of the teacher table. reviews = all reviews of this teacher."""
    visible = [review for review in reviews if not review["is_hidden"]]
    average = _average(visible)
    return {
        "teacher_id": str(teacher["_id"]),
        "teacher_name": teacher["full_name"],
        "average_rating": average,
        "review_count": len(visible),
        "negative_count": len([review for review in visible if review["rating"] <= 2]),
        "needs_check_count": len([review for review in reviews if review["needs_check"]]),
        "hidden_count": len(reviews) - len(visible),
        "low_average": average is not None and average < config.LOW_AVERAGE,
        "reliability": reliability_service.get_reliability(teacher),
    }


def get_summary():
    reviews = review_model.find_for_admin({})
    visible = [review for review in reviews if not review["is_hidden"]]

    by_teacher = {}
    for review in reviews:
        by_teacher.setdefault(review["teacher_id"], []).append(review)
    teachers = [
        _teacher_row(teacher, by_teacher[teacher["_id"]]) for teacher in user_model.find_by_ids(list(by_teacher))
    ]
    # Lowest average first, because those teachers need attention. No visible review = last
    teachers.sort(key=lambda row: (row["average_rating"] is None, row["average_rating"] or 0, row["teacher_name"]))

    stars = {}
    for review in visible:
        stars[review["rating"]] = stars.get(review["rating"], 0) + 1

    return {
        "average_rating": _average(visible),
        "stars": stars,
        "counts": {
            "all": len(reviews),
            "needs_check": len([review for review in reviews if review["needs_check"]]),
            "negative": len([review for review in visible if review["rating"] <= 2]),
            "hidden": len(reviews) - len(visible),
        },
        "teachers": teachers,
    }


def _add_details(reviews):
    """Add the names, the text of the flags and the reports to each review."""
    user_ids = {review["student_id"] for review in reviews} | {review["teacher_id"] for review in reviews}
    reports = report_model.find_by_reviews([review["_id"] for review in reviews])
    for review_reports in reports.values():
        user_ids |= {report["reporter_id"] for report in review_reports}
    names = {user["_id"]: user["full_name"] for user in user_model.find_by_ids(list(user_ids))}

    result = []
    for review in reviews:
        result.append(
            {
                "review": review,
                "student_name": names.get(review["student_id"], "Deleted account"),
                "teacher_name": names.get(review["teacher_id"], "Deleted account"),
                "flag_labels": [FLAG_LABELS[flag] for flag in review["flags"]],
                "reports": [
                    {
                        "reporter_name": names.get(report["reporter_id"], "Deleted account"),
                        "reporter_role": report["reporter_role"],
                        "reason": REPORT_REASONS[report["reason"]],
                        "details": report["details"],
                        "status": report["status"],
                        "created_at": report["created_at"],
                    }
                    for report in reports.get(review["_id"], [])
                ],
            }
        )
    return result


def list_reviews(view, teacher_id=None):
    query = dict(VIEWS[view])
    if teacher_id:
        try:
            query["teacher_id"] = ObjectId(teacher_id)
        except InvalidId:
            raise AppError("Teacher not found.", 404)
    return _add_details(review_model.find_for_admin(query))


def decide(review_id, data):
    """Keep or hide a review. The admin can change the decision later: "keep" shows a
    hidden review again."""
    review = review_model.find_by_public_id(review_id)
    if review is None:
        raise AppError("Review not found.", 404)   # the student may have deleted it

    # The student edited the review while the admin was reading the old version
    if review["updated_at"] is not None and review["updated_at"] != data.seen_updated_at:
        raise AppError("The student has just changed this review. Please reload the page and read it again.", 409)

    hide = data.action == "hide"
    if hide and not data.reason:
        raise AppError("Please write a reason. The student will see it.", 400)

    review_model.save_decision(review["_id"], hide, data.reason if hide else None)
    report_model.close_open_reports(review["_id"], "accepted" if hide else "rejected")
    return _add_details([review_model.find_by_public_id(review_id)])[0]
