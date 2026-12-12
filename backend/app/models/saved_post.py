from datetime import datetime, timezone

from pymongo.errors import DuplicateKeyError

from app.models.database import saved_posts_collection


class SavedPost:
    """A post that a user bookmarked from their dashboard.

    Students save teacher offers they like; teachers save student requests
    they want to answer later."""

    def __init__(self, user_id, post_id):
        self.user_id = user_id      # ObjectId of the user who saved it
        self.post_id = post_id      # ObjectId of the post (posts collection)
        self.created_at = datetime.now(timezone.utc)

    def to_document(self):
        return {
            "user_id": self.user_id,
            "post_id": self.post_id,
            "created_at": self.created_at,
        }


# Database operations for saved posts

def insert_saved(saved):
    # Returns False when the user has already saved this post
    try:
        saved_posts_collection.insert_one(saved.to_document())
    except DuplicateKeyError:
        return False
    return True


def find_by_user(user_id, limit=None):
    cursor = saved_posts_collection.find({"user_id": user_id}).sort("created_at", -1)
    if limit is not None:
        cursor = cursor.limit(limit)
    return list(cursor)


def count_by_user(user_id):
    return saved_posts_collection.count_documents({"user_id": user_id})


def delete_saved(user_id, post_id):
    result = saved_posts_collection.delete_one({"user_id": user_id, "post_id": post_id})
    return result.deleted_count == 1

