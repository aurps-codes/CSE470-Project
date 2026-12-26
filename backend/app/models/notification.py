"""Notifications and reminders (R19 / F19)."""

from datetime import datetime, timezone

from bson import ObjectId
from bson.errors import InvalidId
from pymongo.errors import DuplicateKeyError

from app.models.database import notifications_collection

KINDS = ("session", "payment", "approval")


class Notification:
    """One reminder for one user. It is shown inside the app and also emailed.

    dedupe_key says what the reminder is about (e.g. "class:<id>:1h"). A user gets
    only one notification per key, however often the reminder job runs."""

    def __init__(self, user_id, kind, title, message, link, dedupe_key):
        self.user_id = user_id
        self.kind = kind              # one of KINDS
        self.title = title
        self.message = message
        self.link = link              # page to open, e.g. "/classes/<id>"
        self.dedupe_key = dedupe_key
        self.created_at = datetime.now(timezone.utc)

    def to_document(self):
        return {
            "user_id": self.user_id,
            "kind": self.kind,
            "title": self.title,
            "message": self.message,
            "link": self.link,
            "dedupe_key": self.dedupe_key,
            "is_read": False,
            "email_pending": True,     # the reminder job sends it and sets this to False
            "created_at": self.created_at,
        }

    @staticmethod
    def to_public(document):
        return {
            "id": str(document["_id"]),
            "kind": document["kind"],
            "title": document["title"],
            "message": document["message"],
            "link": document["link"],
            "is_read": document["is_read"],
            "created_at": document["created_at"],
        }


# Database operations for notifications

def insert_once(notification):
    """Save it, unless this user already has one with the same dedupe_key."""
    try:
        notifications_collection.insert_one(notification.to_document())
    except DuplicateKeyError:
        return False
    return True


def find_for_user(user_id, limit=50):
    cursor = notifications_collection.find({"user_id": user_id})
    return list(cursor.sort([("created_at", -1), ("_id", -1)]).limit(limit))


def count_unread(user_id):
    return notifications_collection.count_documents({"user_id": user_id, "is_read": False})


def mark_read(notification_id, user_id):
    # The user_id filter means nobody can touch another user's notification
    try:
        object_id = ObjectId(notification_id)
    except (InvalidId, TypeError):
        return False
    query = {"_id": object_id, "user_id": user_id}
    return notifications_collection.update_one(query, {"$set": {"is_read": True}}).matched_count == 1


def mark_all_read(user_id):
    notifications_collection.update_many({"user_id": user_id, "is_read": False}, {"$set": {"is_read": True}})


def claim_next_email():
    """Take one notification whose email is not sent yet. Taking it and marking it is one
    database step, so the same email is never sent twice."""
    return notifications_collection.find_one_and_update({"email_pending": True}, {"$set": {"email_pending": False}})
