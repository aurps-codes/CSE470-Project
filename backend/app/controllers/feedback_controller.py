from app.controllers.review_controller import star_counts
from app.models.review import Review
from app.services import feedback_service


def _to_response(item):
    data = Review.to_admin(item["review"])
    data["student_name"] = item["student_name"]
    data["teacher_name"] = item["teacher_name"]
    data["flags"] = item["flag_labels"]
    data["reports"] = item["reports"]
    return data


def get_summary():
    summary = feedback_service.get_summary()
    return {
        "average_rating": summary["average_rating"],
        "star_counts": star_counts(summary),
        "counts": summary["counts"],
        "teachers": summary["teachers"],
    }


def list_reviews(view, teacher_id):
    return [_to_response(item) for item in feedback_service.list_reviews(view, teacher_id)]


def decide(review_id, data):
    return _to_response(feedback_service.decide(review_id, data))
