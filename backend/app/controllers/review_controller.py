from app.models.review import Review
from app.services import review_service


def _star_counts(summary):
    # Always five rows, 5 stars first, so the page can draw the bars
    return [{"stars": stars, "count": summary["stars"].get(stars, 0)} for stars in (5, 4, 3, 2, 1)]


def get_teacher_reviews(teacher_id, user):
    teacher, summary, reviews, my_review, can_review, rule = review_service.get_teacher_reviews(teacher_id, user)
    return {
        "teacher_id": str(teacher["_id"]),
        "teacher_name": teacher["full_name"],
        "verified_subjects": teacher.get("verified_subjects", []),
        "average_rating": summary["average"],
        "review_count": summary["count"],
        "star_counts": _star_counts(summary),
        "reviews": [Review.to_public(review, user["_id"]) for review in reviews],
        "my_review": Review.to_public(my_review, user["_id"]) if my_review is not None else None,
        "can_review": can_review,
        "review_rule": rule,
    }


def list_my_teachers(student):
    teachers = review_service.list_my_teachers(student)
    return [
        {
            "teacher_id": str(item["teacher_id"]),
            "teacher_name": item["teacher_name"],
            "subjects": item["subjects"],
            "classes_taken": item["classes_taken"],
            "average_rating": item["summary"]["average"],
            "review_count": item["summary"]["count"],
            "my_review": Review.to_public(item["my_review"], student["_id"]) if item["my_review"] else None,
        }
        for item in teachers
    ]


def create_review(data, student):
    return Review.to_public(review_service.create_review(data, student), student["_id"])


def update_review(review_id, data, student):
    return Review.to_public(review_service.update_review(review_id, data, student), student["_id"])


def delete_review(review_id, student):
    review_service.delete_review(review_id, student)
    return {"message": "Review deleted."}