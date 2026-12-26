from app.models.review import Review
from app.services import review_service


def star_counts(summary):
    # Always five rows, 5 stars first, so the page can draw the bars
    return [{"stars": stars, "count": summary["stars"].get(stars, 0)} for stars in (5, 4, 3, 2, 1)]


def _review_for_viewer(review, my_reports):
    # An anonymous review, plus "open" or "rejected" when the viewer has reported it
    report = my_reports.get(review["_id"])
    return {**Review.to_public(review), "my_report": report["status"] if report else None}


def get_teacher_reviews(teacher_id, user):
    data = review_service.get_teacher_reviews(teacher_id, user)
    teacher = data["teacher"]
    return {
        "teacher_id": str(teacher["_id"]),
        "teacher_name": teacher["full_name"],
        "verified_subjects": teacher.get("verified_subjects", []),
        "average_rating": data["summary"]["average"],
        "review_count": data["summary"]["count"],
        "star_counts": star_counts(data["summary"]),
        "reviews": [_review_for_viewer(review, data["my_reports"]) for review in data["reviews"]],
        "my_review": Review.to_owner(data["my_review"]) if data["my_review"] else None,
        "can_review": data["can_review"],
        "review_rule": data["rule"],
        "easy_to_guess": data["easy_to_guess"],
        "reliability": data["reliability"],
    }


def list_my_teachers(student):
    return [
        {
            "teacher_id": str(item["teacher_id"]),
            "teacher_name": item["teacher_name"],
            "subjects": item["subjects"],
            "classes_taken": item["classes_taken"],
            "average_rating": item["summary"]["average"],
            "review_count": item["summary"]["count"],
            "my_review": Review.to_owner(item["my_review"]) if item["my_review"] else None,
            "can_review": item["can_review"],
        }
        for item in review_service.list_my_teachers(student)
    ]


def create_review(data, student):
    return Review.to_owner(review_service.create_review(data, student))


def update_review(review_id, data, student):
    return Review.to_owner(review_service.update_review(review_id, data, student))


def delete_review(review_id, student):
    review_service.delete_review(review_id, student)
    return {"message": "Review deleted."}


def report_review(review_id, data, user):
    review_service.report_review(review_id, data, user)
    return {"message": "Thank you. The admin will check this review."}
