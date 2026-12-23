"""Business logic for the role-based dashboards (R3 / F3).

Every role gets its own dashboard, built from data the other features create:
    student  -> own requests, best-matching teacher offers, fee insights, parents, saved offers
    teacher  -> verification progress, best-matching student requests, subject demand, saved requests
    parent   -> each linked child's requests and how many teacher offers fit them
    admin    -> platform totals, weekly sign-ups and posts, top subjects, review queue, support queue
"""

from datetime import datetime, timedelta, timezone

from bson import ObjectId
from bson.errors import InvalidId

from app.exceptions import AppError
from app.models import course_verification as cv_model
from app.models import dashboard_queries as queries
from app.models import parent_link as parent_link_model
from app.models import post as post_model
from app.models import saved_post as saved_post_model
from app.models import support_ticket as ticket_model
from app.models import user as user_model
from app.models.parent_link import ParentLink
from app.models.post import Post
from app.models.saved_post import SavedPost
from app.services import match_service

MATCH_LIMIT = 6          # match cards shown on a dashboard
CANDIDATE_LIMIT = 60     # newest posts that are scored to find those matches
RECENT_LIMIT = 5         # the user's own latest posts
SAVED_LIMIT = 6          # saved posts shown on a dashboard
ACTIVITY_LIMIT = 8       # entries in the "Recent activity" list
CHILD_MATCH_LIMIT = 3    # match cards per child on the parent dashboard
MAX_PARENTS = 2          # a student can share their dashboard with at most two parents
CHART_WEEKS = 8          # admin charts show the last 8 weeks
DEMAND_DAYS = 30         # "top subjects" looks at the last 30 days
TOP_SUBJECTS = 6


# ----- Small helpers -----

def _now():
    return datetime.now(timezone.utc)


def _person(user):
    return {"id": str(user["_id"]), "full_name": user["full_name"], "email": user["email"]}


def _to_object_id(text, not_found_message):
    try:
        return ObjectId(text)
    except (InvalidId, TypeError):
        raise AppError(not_found_message, 404)


def _match_items(ranked, saved_ids):
    # ranked: list of (post, score, reasons) from match_service.rank_by_score
    return [
        {
            "post": Post.to_public(post),
            "score": score,
            "reasons": reasons,
            "is_saved": post["_id"] in saved_ids,
        }
        for post, score, reasons in ranked
    ]


def _newest_as_items(posts, saved_ids, hint):
    # Used when there is nothing to compare with yet (e.g. a student with no requests)
    return [
        {"post": Post.to_public(post), "score": None, "reasons": [hint], "is_saved": post["_id"] in saved_ids}
        for post in posts[:MATCH_LIMIT]
    ]


def _saved_posts(user_id):
    # The user's latest saved posts, newest first. Posts deleted by their author are skipped.
    saved = saved_post_model.find_by_user(user_id, SAVED_LIMIT)
    posts_by_id = {post["_id"]: post for post in queries.find_posts_by_ids([s["post_id"] for s in saved])}
    return [Post.to_public(posts_by_id[s["post_id"]]) for s in saved if s["post_id"] in posts_by_id]


def _saved_id_set(user_id):
    return {s["post_id"] for s in saved_post_model.find_by_user(user_id)}


def _activity(entries):
    # entries: list of (kind, text, datetime). Newest first, limited.
    entries.sort(key=lambda entry: entry[2], reverse=True)
    return [{"kind": kind, "text": text, "at": at} for kind, text, at in entries[:ACTIVITY_LIMIT]]


def _price_insights(post_type, subject_keys, my_posts):
    # What the other side charges or budgets for my subjects, next to my own average
    my_amounts = {}
    for post in my_posts:
        my_amounts.setdefault(post["subject_key"], []).append(post["honorarium"])

    insights = []
    for row in queries.price_stats_for_subjects(post_type, subject_keys):
        mine = my_amounts.get(row["_id"])
        insights.append(
            {
                "subject": row["subject"],
                "count": row["count"],
                "avg_honorarium": round(row["avg_honorarium"]),
                "min_honorarium": row["min_honorarium"],
                "max_honorarium": row["max_honorarium"],
                "my_average": round(sum(mine) / len(mine)) if mine else None,
            }
        )
    return insights


def _week_starts(weeks, now):
    # Start of each of the last `weeks` 7-day windows, oldest first; the last window ends now
    first = now - timedelta(days=7 * weeks)
    return [first + timedelta(days=7 * i) for i in range(weeks)]


def _bucket_index(starts, moment):
    # Which 7-day window a date falls in (None if before the first one)
    for index in range(len(starts) - 1, -1, -1):
        if moment >= starts[index]:
            return index
    return None


# ----- Student -----

def get_student_dashboard(student):
    student_id = student["_id"]
    my_requests = post_model.find_by_author(student_id)
    subject_keys = list({post["subject_key"] for post in my_requests})
    saved_ids = _saved_id_set(student_id)

    if my_requests:
        candidates = queries.find_candidates("teacher", subject_keys, student_id, CANDIDATE_LIMIT)
        ranked = match_service.rank_by_score(
            candidates,
            lambda offer: match_service.best_score_for_offer(offer, my_requests),
            MATCH_LIMIT,
        )
        matches = _match_items(ranked, saved_ids)
    else:
        newest = queries.find_candidates("teacher", [], student_id, MATCH_LIMIT)
        matches = _newest_as_items(newest, saved_ids, "Post a request to see your match score")

    links = parent_link_model.find_by_student(student_id)
    parents = user_model.find_by_ids([link["parent_id"] for link in links])
    parent_names = {parent["_id"]: parent["full_name"] for parent in parents}

    activity = [("post", f"You posted a request: {post['title']}", post["created_at"]) for post in my_requests]
    activity += [
        ("parent", f"{parent_names.get(link['parent_id'], 'A parent')} can now see your dashboard", link["created_at"])
        for link in links
    ]

    return {
        "full_name": student["full_name"],
        "member_since": student["created_at"],
        "stats": {
            "my_requests": len(my_requests),
            "matching_offers": queries.count_posts_for_subjects("teacher", subject_keys, student_id),
            "saved_offers": len(saved_ids),
            "linked_parents": len(parents),
        },
        "checklist": [
            {"key": "post_request", "label": "Post your first tuition request", "done": len(my_requests) > 0},
            {"key": "save_offer", "label": "Save a teacher offer you like", "done": len(saved_ids) > 0},
            {"key": "link_parent", "label": "Share your progress with a parent", "done": len(parents) > 0},
        ],
        "matches": matches,
        "my_recent_requests": [Post.to_public(post) for post in my_requests[:RECENT_LIMIT]],
        "fee_insights": _price_insights("teacher", subject_keys, my_requests),
        "saved_posts": _saved_posts(student_id),
        "parents": [_person(parent) for parent in parents],
        "activity": _activity(activity),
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
    parent_object_id = _to_object_id(parent_id, "Parent not found.")
    if not parent_link_model.delete_link(parent_object_id, student["_id"]):
        raise AppError("This parent is not linked to your account.", 404)


# ----- Teacher -----

def get_teacher_dashboard(teacher):
    teacher_id = teacher["_id"]
    verified_subjects = teacher.get("verified_subjects", [])
    verified_keys = [subject.lower() for subject in verified_subjects]
    my_offers = post_model.find_by_author(teacher_id)
    verifications = cv_model.find_by_teacher(teacher_id)
    saved_ids = _saved_id_set(teacher_id)

    # A teacher can only teach verified subjects, so only those requests are suggested
    matches = []
    if verified_keys:
        candidates = queries.find_candidates("student", verified_keys, teacher_id, CANDIDATE_LIMIT)
        ranked = match_service.rank_by_score(
            candidates,
            lambda request: match_service.best_score_for_request(request, my_offers, verified_keys),
            MATCH_LIMIT,
        )
        matches = _match_items(ranked, saved_ids)

    since = _now() - timedelta(days=DEMAND_DAYS)
    demand = [
        {
            "subject": row["subject"],
            "count": row["count"],
            "avg_honorarium": round(row["avg_honorarium"]),
            "is_mine": row["_id"] in verified_keys,
        }
        for row in queries.top_subjects("student", since, TOP_SUBJECTS)
    ]

    counts = {"pending": 0, "approved": 0, "rejected": 0}
    activity = []
    for request in verifications:
        counts[request["status"]] += 1
        activity.append(("verification", f"Submitted {request['subject']} for verification", request["created_at"]))
        if request["status"] != "pending" and request["reviewed_at"] is not None:
            activity.append(
                (request["status"], f"{request['subject']} was {request['status']} by the admin", request["reviewed_at"])
            )
    activity += [("post", f"You posted an offer: {post['title']}", post["created_at"]) for post in my_offers]

    return {
        "full_name": teacher["full_name"],
        "member_since": teacher["created_at"],
        "stats": {
            "my_offers": len(my_offers),
            "verified_subjects": len(verified_subjects),
            "pending_verifications": counts["pending"],
            "matching_requests": queries.count_posts_for_subjects("student", verified_keys, teacher_id),
        },
        "checklist": [
            {"key": "submit_verification", "label": "Submit a course for verification", "done": len(verifications) > 0},
            {"key": "get_verified", "label": "Get your first subject verified", "done": len(verified_subjects) > 0},
            {"key": "post_offer", "label": "Post a teaching offer", "done": len(my_offers) > 0},
        ],
        "verified_subjects": verified_subjects,
        "verifications": [
            {
                "id": str(request["_id"]),
                "subject": request["subject"],
                "status": request["status"],
                "rejection_reason": request["rejection_reason"],
                "created_at": request["created_at"],
                "reviewed_at": request["reviewed_at"],
            }
            for request in verifications
        ],
        "matches": matches,
        "my_recent_offers": [Post.to_public(post) for post in my_offers[:RECENT_LIMIT]],
        "subject_demand": demand,
        "budget_insights": _price_insights("student", verified_keys, my_offers),
        "saved_posts": _saved_posts(teacher_id),
        "activity": _activity(activity),
    }


# ----- Parent -----

def get_parent_dashboard(parent):
    links = parent_link_model.find_by_parent(parent["_id"])
    linked_at = {link["student_id"]: link["created_at"] for link in links}
    students = user_model.find_by_ids(list(linked_at))

    children = []
    for student in students:
        requests = post_model.find_by_author(student["_id"])
        subject_keys = list({post["subject_key"] for post in requests})
        candidates = queries.find_candidates("teacher", subject_keys, student["_id"], CANDIDATE_LIMIT) if requests else []
        ranked = match_service.rank_by_score(
            candidates,
            lambda offer, reqs=requests: match_service.best_score_for_offer(offer, reqs),
            CHILD_MATCH_LIMIT,
        )
        children.append(
            {
                **_person(student),
                "linked_at": linked_at[student["_id"]],
                "total_requests": len(requests),
                "subjects": sorted({post["subject"] for post in requests}),
                "matching_offers": queries.count_posts_for_subjects("teacher", subject_keys, student["_id"]),
                "last_request_at": requests[0]["created_at"] if requests else None,
                "recent_requests": [Post.to_public(post) for post in requests[:RECENT_LIMIT]],
                "top_matches": _match_items(ranked, set()),
            }
        )

    return {
        "full_name": parent["full_name"],
        "member_since": parent["created_at"],
        "stats": {
            "children": len(children),
            "total_requests": sum(child["total_requests"] for child in children),
            "matching_offers": sum(child["matching_offers"] for child in children),
        },
        "children": children,
    }


# ----- Admin -----

def get_admin_dashboard(admin):
    now = _now()
    starts = _week_starts(CHART_WEEKS, now)

    signups = [{"start": start, "count": 0} for start in starts]
    for user in queries.find_user_signup_dates(starts[0]):
        index = _bucket_index(starts, user["created_at"])
        if index is not None:
            signups[index]["count"] += 1

    posts = [{"start": start, "requests": 0, "offers": 0} for start in starts]
    for post in queries.find_post_dates(starts[0]):
        index = _bucket_index(starts, post["created_at"])
        if index is not None:
            posts[index]["requests" if post["post_type"] == "student" else "offers"] += 1

    users_by_role = queries.count_users_by_role()
    posts_by_type = queries.count_posts_by_type()
    verifications = queries.count_verifications_by_status()

    pending = cv_model.find_by_status("pending")[:5]
    teachers = {user["_id"]: user for user in user_model.find_by_ids([r["teacher_id"] for r in pending])}
    tickets = ticket_model.count_by_status()

    return {
        "full_name": admin["full_name"],
        "member_since": admin["created_at"],
        "stats": {
            "total_users": sum(users_by_role.values()),
            "students": users_by_role["student"],
            "teachers": users_by_role["teacher"],
            "parents": users_by_role["parent"],
            "admins": users_by_role["admin"],
            "requests": posts_by_type["student"],
            "offers": posts_by_type["teacher"],
            "pending_verifications": verifications["pending"],
            "approved_verifications": verifications["approved"],
            "rejected_verifications": verifications["rejected"],
            "parent_links": queries.count_parent_links(),
            "open_tickets": tickets["open"],
            "in_progress_tickets": tickets["in_progress"],
            "resolved_tickets": tickets["resolved"],
        },
        "signups_by_week": signups,
        "posts_by_week": posts,
        "top_subjects": [
            {"subject": row["subject"], "count": row["count"], "avg_honorarium": round(row["avg_honorarium"]), "is_mine": False}
            for row in queries.top_subjects(None, now - timedelta(days=DEMAND_DAYS), TOP_SUBJECTS)
        ],
        "recent_users": [
            {**_person(user), "role": user["role"], "created_at": user["created_at"]}
            for user in queries.find_recent_users(8)
        ],
        "pending_queue": [
            {
                "id": str(request["_id"]),
                "subject": request["subject"],
                "teacher_name": teachers[request["teacher_id"]]["full_name"] if request["teacher_id"] in teachers else "Unknown",
                "files": len(request["files"]),
                "created_at": request["created_at"],
            }
            for request in pending
        ],
        "support_queue": [
            {
                "id": str(ticket["_id"]),
                "subject": ticket["subject"],
                "category": ticket["category"],
                "status": ticket["status"],
                "user_name": ticket["user_name"],
                "has_update": not ticket["seen_by_admin"],
                "updated_at": ticket["updated_at"],
            }
            for ticket in ticket_model.find_needing_attention(5)
        ],
    }


# ----- Saved posts (students save offers, teachers save requests) -----

def _savable_type(user):
    # A student saves teacher offers; a teacher saves student requests
    return "teacher" if user["role"] == "student" else "student"


def save_post(user, post_id):
    post = post_model.find_by_id(post_id)
    if post is None:
        raise AppError("Post not found.", 404)
    if post["author_id"] == user["_id"]:
        raise AppError("You cannot save your own post.", 400)
    if post["post_type"] != _savable_type(user):
        kind = "teacher offers" if user["role"] == "student" else "student requests"
        raise AppError(f"You can only save {kind}.", 400)

    if not saved_post_model.insert_saved(SavedPost(user["_id"], post["_id"])):
        raise AppError("You have already saved this post.", 400)


def unsave_post(user, post_id):
    post_object_id = _to_object_id(post_id, "Saved post not found.")
    if not saved_post_model.delete_saved(user["_id"], post_object_id):
        raise AppError("Saved post not found.", 404)


def list_saved_posts(user):
    saved = saved_post_model.find_by_user(user["_id"])
    posts_by_id = {post["_id"]: post for post in queries.find_posts_by_ids([s["post_id"] for s in saved])}
    return [Post.to_public(posts_by_id[s["post_id"]]) for s in saved if s["post_id"] in posts_by_id]
