"""Read-only database queries used by the dashboards (R3 / F3).

The dashboards only *read* data that other features create (users, posts,
course verifications, parent links), so the counting and grouping queries
live here instead of being spread over the other model files."""

from app.models.database import (
    course_verifications_collection,
    parent_links_collection,
    posts_collection,
    users_collection,
)


def _count_grouped(collection, field, keys, match=None):
    # Count documents per value of `field`, e.g. users per role.
    # Every key in `keys` is returned, with 0 when nothing matched.
    pipeline = []
    if match:
        pipeline.append({"$match": match})
    pipeline.append({"$group": {"_id": "$" + field, "count": {"$sum": 1}}})

    counts = {key: 0 for key in keys}
    for row in collection.aggregate(pipeline):
        if row["_id"] in counts:
            counts[row["_id"]] = row["count"]
    return counts


# ----- Users -----

def count_users_by_role():
    # Only verified accounts count as real users (unverified ones never finished sign-up)
    return _count_grouped(
        users_collection,
        "role",
        ["student", "teacher", "parent", "admin"],
        {"is_verified": True},
    )


def find_recent_users(limit):
    cursor = users_collection.find({"is_verified": True}).sort([("created_at", -1), ("_id", -1)])
    return list(cursor.limit(limit))


def find_user_signup_dates(since):
    # Only the fields the sign-up chart needs
    cursor = users_collection.find(
        {"is_verified": True, "created_at": {"$gte": since}},
        {"created_at": 1, "role": 1},
    )
    return list(cursor)


# ----- Posts -----

def count_posts_by_type():
    return _count_grouped(posts_collection, "post_type", ["student", "teacher"])


def find_post_dates(since):
    cursor = posts_collection.find(
        {"created_at": {"$gte": since}},
        {"created_at": 1, "post_type": 1},
    )
    return list(cursor)


def find_posts_by_ids(post_ids):
    return list(posts_collection.find({"_id": {"$in": post_ids}}))


def find_candidates(post_type, subject_keys, exclude_author_id, limit):
    # Newest posts of one type for some subjects (all subjects when the list is empty),
    # leaving out the user's own posts. The service scores and sorts them afterwards.
    query = {"post_type": post_type, "author_id": {"$ne": exclude_author_id},
             "status": {"$ne": "accepted"}}   # taken posts are not recommended (F6)
    if subject_keys:
        query["subject_key"] = {"$in": subject_keys}
    cursor = posts_collection.find(query).sort([("created_at", -1), ("_id", -1)])
    return list(cursor.limit(limit))


def count_posts_for_subjects(post_type, subject_keys, exclude_author_id):
    if not subject_keys:
        return 0
    return posts_collection.count_documents(
        {
            "post_type": post_type,
            "subject_key": {"$in": subject_keys},
            "author_id": {"$ne": exclude_author_id},
            "status": {"$ne": "accepted"},
        }
    )


def top_subjects(post_type, since, limit):
    # Most posted subjects since a date, with the average honorarium (BDT).
    # post_type None means both requests and offers.
    match = {"created_at": {"$gte": since}}
    if post_type is not None:
        match["post_type"] = post_type

    pipeline = [
        {"$match": match},
        {
            "$group": {
                "_id": "$subject_key",
                "subject": {"$first": "$subject"},
                "count": {"$sum": 1},
                "avg_honorarium": {"$avg": "$honorarium"},
            }
        },
        {"$sort": {"count": -1, "_id": 1}},
        {"$limit": limit},
    ]
    return list(posts_collection.aggregate(pipeline))


def price_stats_for_subjects(post_type, subject_keys):
    # Average / lowest / highest honorarium per subject, e.g. what teachers charge for Physics.
    if not subject_keys:
        return []
    pipeline = [
        {"$match": {"post_type": post_type, "subject_key": {"$in": subject_keys}}},
        {
            "$group": {
                "_id": "$subject_key",
                "subject": {"$first": "$subject"},
                "count": {"$sum": 1},
                "avg_honorarium": {"$avg": "$honorarium"},
                "min_honorarium": {"$min": "$honorarium"},
                "max_honorarium": {"$max": "$honorarium"},
            }
        },
        {"$sort": {"count": -1, "_id": 1}},
    ]
    return list(posts_collection.aggregate(pipeline))


# ----- Course verifications and parent links -----

def count_verifications_by_status():
    return _count_grouped(
        course_verifications_collection, "status", ["pending", "approved", "rejected"]
    )


def count_parent_links():
    return parent_links_collection.count_documents({})
