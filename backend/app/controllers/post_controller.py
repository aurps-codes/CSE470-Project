from datetime import datetime, timezone

from app.exceptions import AppError
from app.models import post as post_model
from app.models import user as user_model
from app.models.post import Post
from app.schemas.post_schema import CLASS_LEVELS, DAYS, TIME_SLOTS

# One class should last between 15 minutes and 6 hours
MIN_HOURS_PER_CLASS = 0.25
MAX_HOURS_PER_CLASS = 6


def _get_post_or_404(post_id):
    post = post_model.find_by_id(post_id)
    if post is None:
        raise AppError("Post not found.", 404)
    return post


def _find_verified_subject(teacher, subject):
    """Return the teacher's verified subject that matches (ignoring upper/lower case), or None."""
    for verified in teacher.get("verified_subjects", []):
        if verified.lower() == subject.lower():
            return verified
    return None


def _to_view(post, viewer):
    """The post as this viewer may see it, with their own matching details (F6)."""
    data = Post.to_public(post)
    student_id = post.get("matched_student_id")
    teacher_id = post.get("matched_teacher_id")

    if viewer["_id"] in post.get("rejected_ids", []):
        data["my_status"] = "rejected"
    elif viewer["_id"] in (student_id, teacher_id):
        data["my_status"] = data["status"]
        other = user_model.find_by_id(teacher_id if viewer["_id"] == student_id else student_id)
        if other is not None:
            data["matched_name"] = other["full_name"]
            if data["status"] == "accepted":
                data["matched_email"] = other["email"]   # needed to schedule classes (F18)
    return data


def _check_can_accept(teacher, subject):
    """A teacher may accept only with a verified account (R4) and a matching verified subject."""
    verified = teacher.get("verified_subjects", [])
    if not verified:
        raise AppError(
            "You cannot accept this request because your account is not verified. "
            "Please get a course verified first.",
            403,
        )
    if _find_verified_subject(teacher, subject) is None:
        raise AppError(
            f'You cannot accept this request. Its subject is "{subject}", '
            f"but your verified subjects are: {', '.join(verified)}.",
            403,
        )


def get_options():
    return {"class_levels": CLASS_LEVELS, "days": DAYS, "time_slots": TIME_SLOTS}


def create_post(data, user):
    # Only students and teachers can post (the post type is the user's role)
    if user["role"] not in ("student", "teacher"):
        raise AppError("Only students and teachers can create posts.", 403)

    subject = " ".join(data.subject.split())   # remove extra spaces inside, e.g. "Higher   Math"
    qualification = None
    experience_years = None

    if user["role"] == "teacher":
        # A teacher can post only the subjects the admin has verified
        verified_subject = _find_verified_subject(user, subject)
        if verified_subject is None:
            raise AppError(
                "You can only post subjects you are verified to teach. "
                "Please get this subject verified first.",
                403,
            )
        subject = verified_subject   # use the verified spelling

        if data.qualification is None:
            raise AppError("Please enter your qualification.", 400)
        if data.experience_years is None:
            raise AppError("Please enter your years of experience.", 400)
        qualification = data.qualification
        experience_years = data.experience_years

    if data.classes_per_week > data.number_of_classes:
        raise AppError("Classes per week cannot be more than the total number of classes.", 400)

    hours_per_class = data.total_hours / data.number_of_classes
    if hours_per_class < MIN_HOURS_PER_CLASS or hours_per_class > MAX_HOURS_PER_CLASS:
        raise AppError(
            "Total hours do not match the number of classes. "
            "One class should be between 15 minutes and 6 hours long.",
            400,
        )

    if data.start_date is not None and data.start_date < datetime.now(timezone.utc).date():
        raise AppError("Start date cannot be in the past.", 400)

    description = data.description if data.description else None   # empty text becomes "no description"

    post = Post(
        author_id=user["_id"],
        author_name=user["full_name"],
        post_type=user["role"],
        title=" ".join(data.title.split()),
        subject=subject,
        class_level=data.class_level,
        number_of_classes=data.number_of_classes,
        classes_per_week=data.classes_per_week,
        total_hours=round(data.total_hours, 2),
        honorarium=data.honorarium,
        preferred_days=[day for day in DAYS if day in data.preferred_days],   # no duplicates, week order
        preferred_time=data.preferred_time,
        start_date=data.start_date.isoformat() if data.start_date else None,
        description=description,
        qualification=qualification,
        experience_years=experience_years,
    )
    post_id = post_model.insert_post(post)
    return Post.to_public(post_model.find_by_id(str(post_id)))


def list_posts(user, post_type, skip, limit, subject, min_amount, max_amount, involved):
    if min_amount is not None and max_amount is not None and min_amount > max_amount:
        raise AppError("The minimum amount cannot be more than the maximum amount.", 400)

    subject = " ".join(subject.split()) if subject else None
    posts = post_model.find_all(
        post_type, skip, limit, subject, min_amount, max_amount,
        involved_id=user["_id"] if involved else None,
    )
    return [_to_view(post, user) for post in posts]


def list_my_posts(user):
    posts = post_model.find_by_author(user["_id"])
    return [_to_view(post, user) for post in posts]


def list_matched_posts(user):
    return [_to_view(post, user) for post in post_model.find_matched(user["_id"])]


def get_post(post_id, user):
    return _to_view(_get_post_or_404(post_id), user)


# ----- Matching (F6) -----

def apply_to_offer(post_id, student):
    post = _get_post_or_404(post_id)
    if post["post_type"] != "teacher":
        raise AppError("You can only apply to a teacher's offer.", 400)
    if student["_id"] in post.get("rejected_ids", []):
        raise AppError("The teacher has already declined your request for this offer.", 409)
    if not post_model.apply_to_offer(post, student["_id"]):
        raise AppError("This offer is no longer open.", 409)
    return get_post(post_id, student)


def accept_post(post_id, teacher):
    post = _get_post_or_404(post_id)

    if post["post_type"] == "teacher":
        # A student applied to this teacher's own offer
        if post["author_id"] != teacher["_id"]:
            raise AppError("You can only answer applications to your own offers.", 403)
        _check_can_accept(teacher, post["subject"])
        changed = post_model.accept_application(post["_id"], post.get("matched_student_id"))
    else:
        # A student's request
        _check_can_accept(teacher, post["subject"])
        changed = post_model.accept_request(post, teacher["_id"])

    if not changed:
        raise AppError("There is nothing to accept: this post has already been answered or taken.", 409)
    return get_post(post_id, teacher)


def decline_post(post_id, teacher):
    post = _get_post_or_404(post_id)

    if post["post_type"] == "teacher":
        if post["author_id"] != teacher["_id"]:
            raise AppError("You can only answer applications to your own offers.", 403)
        changed = post_model.decline_application(post["_id"], post.get("matched_student_id"))
    else:
        changed = post_model.decline_request(post["_id"], teacher["_id"])

    if not changed:
        raise AppError("There is nothing to decline: this post has already been answered or taken.", 409)
    return get_post(post_id, teacher)


def delete_post(post_id, user):
    post = _get_post_or_404(post_id)

    # A user can delete only their own posts
    if post["author_id"] != user["_id"]:
        raise AppError("You can only delete your own posts.", 403)

    if not post_model.delete_by_id(post["_id"]):
        raise AppError("Post not found.", 404)   # it was deleted a moment ago
    return {"message": "Post deleted."}
