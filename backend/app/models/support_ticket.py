import re
import uuid
from datetime import datetime, timezone

from bson import ObjectId
from bson.errors import InvalidId

from app.models.database import support_tickets_collection

CATEGORIES = ["website", "account", "payment", "class", "tutor", "other"]
STATUSES = ["open", "in_progress", "resolved"]
STATUS_LABELS = {"open": "Open", "in_progress": "In progress", "resolved": "Resolved"}


def _now():
    return datetime.now(timezone.utc)


def make_entry(kind, author, message=None, status=None):
    return {
        "id": uuid.uuid4().hex,
        "kind": kind,
        "author_id": author["_id"],
        "author_name": author["full_name"],
        "author_role": author["role"],
        "message": message,
        "status": status,
        "created_at": _now(),
    }


class SupportTicket:
    """A problem a user reports to the admin (F7)."""

    def __init__(self, user, category, subject, description, files):
        self.user_id = user["_id"]
        self.user_name = user["full_name"]
        self.user_email = user["email"]
        self.user_role = user["role"]
        self.category = category
        self.subject = subject
        self.description = description
        self.files = files
        self.status = "open"
        self.entries = []
        self.seen_by_user = True
        self.seen_by_admin = False
        self.created_at = _now()
        self.updated_at = self.created_at
        self.resolved_at = None

    def to_document(self):
        return {
            "user_id": self.user_id,
            "user_name": self.user_name,
            "user_email": self.user_email,
            "user_role": self.user_role,
            "category": self.category,
            "subject": self.subject,
            "description": self.description,
            "files": self.files,
            "status": self.status,
            "entries": self.entries,
            "seen_by_user": self.seen_by_user,
            "seen_by_admin": self.seen_by_admin,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
            "resolved_at": self.resolved_at,
        }

    @staticmethod
    def to_summary(document, viewer_is_admin):
        replies = [entry for entry in document["entries"] if entry["kind"] == "reply"]
        seen = document["seen_by_admin"] if viewer_is_admin else document["seen_by_user"]
        return {
            "id": str(document["_id"]),
            "category": document["category"],
            "subject": document["subject"],
            "status": document["status"],
            "user_name": document["user_name"],
            "user_role": document["user_role"],
            "reply_count": len(replies),
            "has_update": not seen,
            "created_at": document["created_at"],
            "updated_at": document["updated_at"],
        }

    @staticmethod
    def to_public(document, viewer_is_admin):
        result = SupportTicket.to_summary(document, viewer_is_admin)
        result.update(
            {
                "user_email": document["user_email"] if viewer_is_admin else None,
                "description": document["description"],
                "files": document["files"],
                "resolved_at": document["resolved_at"],
                "entries": [
                    {
                        "id": entry["id"],
                        "kind": entry["kind"],
                        "author_name": entry["author_name"],
                        "author_role": entry["author_role"],
                        "message": entry["message"],
                        "status": entry["status"],
                        "created_at": entry["created_at"],
                    }
                    for entry in document["entries"]
                ],
            }
        )
        return result


def insert_ticket(ticket):
    result = support_tickets_collection.insert_one(ticket.to_document())
    return result.inserted_id


def find_by_id(ticket_id):
    try:
        object_id = ObjectId(ticket_id)
    except (InvalidId, TypeError):
        return None
    return support_tickets_collection.find_one({"_id": object_id})


def find_by_user(user_id):
    cursor = support_tickets_collection.find({"user_id": user_id})
    return list(cursor.sort([("updated_at", -1), ("_id", -1)]))


def find_for_admin(status=None, category=None, search=None):
    query = {}
    if status:
        query["status"] = status
    if category:
        query["category"] = category
    if search:
        pattern = {"$regex": re.escape(search), "$options": "i"}
        query["$or"] = [{"subject": pattern}, {"user_name": pattern}, {"user_email": pattern}]
    cursor = support_tickets_collection.find(query)
    return list(cursor.sort([("updated_at", -1), ("_id", -1)]))


def find_needing_attention(limit):
    cursor = support_tickets_collection.find({"status": {"$ne": "resolved"}})
    return list(cursor.sort([("seen_by_admin", 1), ("updated_at", -1)]).limit(limit))


def count_by_status():
    counts = {status: 0 for status in STATUSES}
    for row in support_tickets_collection.aggregate([{"$group": {"_id": "$status", "count": {"$sum": 1}}}]):
        if row["_id"] in counts:
            counts[row["_id"]] = row["count"]
    return counts


def count_unresolved_by_user(user_id):
    return support_tickets_collection.count_documents({"user_id": user_id, "status": {"$ne": "resolved"}})


def count_unseen_for_user(user_id):
    return support_tickets_collection.count_documents({"user_id": user_id, "seen_by_user": False})


def count_unseen_for_admin():
    return support_tickets_collection.count_documents({"seen_by_admin": False})


def add_entry(ticket_id, entry, changes):
    changes = {**changes, "updated_at": entry["created_at"]}
    support_tickets_collection.update_one({"_id": ticket_id}, {"$push": {"entries": entry}, "$set": changes})


def mark_seen(ticket_id, by_admin):
    field = "seen_by_admin" if by_admin else "seen_by_user"
    support_tickets_collection.update_one({"_id": ticket_id, field: False}, {"$set": {field: True}})

