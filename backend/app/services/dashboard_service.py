from bson import ObjectId
from bson.errors import InvalidId

from app.exceptions import AppError
from app.models import course_verification as cv_model
from app.models import parent_link as parent_link_model
from app.models import post as post_model
from app.models import user as user_model
from app.models.parent_link import ParentLink
from app.models.post import Post

RECENT_LIMIT = 5      # how many of the user's own posts to show
MATCH_LIMIT = 5       # how many suggested posts to show
MAX_PARENTS = 2       # a student can share their dashboard with at most two parents


def _person(user):
    return {"id": str(user["_id"]), "full_name": user["full_name"], "email": user["email"]}


def _public_posts(posts):
    return [Post.to_public(post) for post in posts]


# ----- Student -----

def get_student_dashboard(student):
    my_posts = post_model.find_recent_by_author(student["_id"], RECENT_LIMIT)

    # Suggest teacher offers for the subjects of the student's own requests
    subject_keys = list({post["subject_key"] for post in my_posts})
    offers = post_model.find_recent_for_subjects("teacher", subject_keys, student["_id"], MATCH_LIMIT)

    links = parent_link_model.find_by_student(student["_id"])
    parents = user_model.find_by_ids([link["parent_id"] for link in links])

    return {
        "full_name": student["full_name"],
        "stats": {
            "my_requests": post_model.count_by_author(student["_id"]),
            "linked_parents": len(parents),
        },
        "my_recent_requests": _public_posts(my_posts),
        "matching_offers": _public_posts(offers),
        "parents": [_person(parent) for parent in parents],
    }


def link_parent(student, parent_email):
    parent = user_model.find_by_email(parent_email.lower())
    if parent is None or parent["role"] != "parent" or not parent.get("is_verified"):
        raise AppError("No parent account was found with this email.", 404)

    if parent_link_model.count_by_student(student["_id"]) >= MAX_PARENTS:
        raise AppError(f"You can link at most {MAX_PARENTS} parents.", 400)

    if not parent_link_model.insert_link(ParentLink(parent["_id"], student["_id"])):
        raise AppError("This parent is already linked to your account.", 400)
    return parent


def unlink_parent(student, parent_id):
    try:
        parent_object_id = ObjectId(parent_id)
    except (InvalidId, TypeError):
        raise AppError("Parent not found.", 404)

    if not parent_link_model.delete_link(parent_object_id, student["_id"]):
        raise AppError("This parent is not linked to your account.", 404)


# ----- Teacher -----

def get_teacher_dashboard(teacher):
    verified_subjects = teacher.get("verified_subjects", [])
    counts = cv_model.count_by_status_for_teacher(teacher["_id"])
    my_posts = post_model.find_recent_by_author(teacher["_id"], RECENT_LIMIT)

    # A teacher without verified subjects sees no suggestions (they cannot offer anything yet)
    requests = []
    if verified_subjects:
        subject_keys = [subject.lower() for subject in verified_subjects]
        requests = post_model.find_recent_for_subjects("student", subject_keys, teacher["_id"], MATCH_LIMIT)

    return {
        "full_name": teacher["full_name"],
        "stats": {
            "my_offers": post_model.count_by_author(teacher["_id"]),
            "verified_subjects": len(verified_subjects),
            "pending_verifications": counts["pending"],
            "rejected_verifications": counts["rejected"],
        },
        "verified_subjects": verified_subjects,
        "my_recent_offers": _public_posts(my_posts),
        "matching_requests": _public_posts(requests),
    }


# ----- Parent -----

def get_parent_dashboard(parent):
    links = parent_link_model.find_by_parent(parent["_id"])
    students = user_model.find_by_ids([link["student_id"] for link in links])

    children = []
    for student in students:
        children.append(
            {
                **_person(student),
                "total_requests": post_model.count_by_author(student["_id"]),
                "recent_requests": _public_posts(
                    post_model.find_recent_by_author(student["_id"], RECENT_LIMIT)
                ),
            }
        )

    return {"full_name": parent["full_name"], "children": children}
