from datetime import datetime, timezone

from app.models.database import discount_credits_collection


class DiscountCredit:
    """Money off a future payment, earned through a referral (F15)."""

    def __init__(self, user_id, amount, description, referral_id):
        self.user_id = user_id
        self.amount = amount
        self.remaining = amount
        self.description = description
        self.referral_id = referral_id
        self.created_at = datetime.now(timezone.utc)
        self.last_used_at = None

    def to_document(self):
        return {
            "user_id": self.user_id,
            "amount": self.amount,
            "remaining": self.remaining,
            "description": self.description,
            "referral_id": self.referral_id,
            "created_at": self.created_at,
            "last_used_at": self.last_used_at,
        }

    @staticmethod
    def to_public(document):
        return {
            "id": str(document["_id"]),
            "amount": document["amount"],
            "remaining": document["remaining"],
            "description": document["description"],
            "created_at": document["created_at"],
            "last_used_at": document["last_used_at"],
        }


def insert_credits(credits):
    discount_credits_collection.insert_many([credit.to_document() for credit in credits])


def find_by_user(user_id):
    cursor = discount_credits_collection.find({"user_id": user_id})
    return list(cursor.sort([("created_at", -1), ("_id", -1)]))


def find_available(user_id):
    cursor = discount_credits_collection.find({"user_id": user_id, "remaining": {"$gt": 0}})
    return list(cursor.sort([("created_at", 1), ("_id", 1)]))


def balance_of(user_id):
    rows = list(
        discount_credits_collection.aggregate(
            [
                {"$match": {"user_id": user_id}},
                {"$group": {"_id": None, "total": {"$sum": "$remaining"}}},
            ]
        )
    )
    return rows[0]["total"] if rows else 0


def take_from(credit_id, amount):
    result = discount_credits_collection.update_one(
        {"_id": credit_id, "remaining": {"$gte": amount}},
        {"$inc": {"remaining": -amount}, "$set": {"last_used_at": datetime.now(timezone.utc)}},
    )
    return result.modified_count == 1
