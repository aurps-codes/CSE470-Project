from datetime import datetime, timezone

from pymongo.errors import DuplicateKeyError

from app.models.database import referrals_collection


class Referral:
    """A new user who signed up with another user's referral code (F15)."""

    def __init__(self, referrer_id, referred, code):
        self.referrer_id = referrer_id
        self.referred_id = referred["_id"]
        self.referred_name = referred["full_name"]
        self.referred_role = referred["role"]
        self.code = code
        self.status = "pending"
        self.credit_amount = None
        self.created_at = datetime.now(timezone.utc)
        self.rewarded_at = None

    def to_document(self):
        return {
            "referrer_id": self.referrer_id,
            "referred_id": self.referred_id,
            "referred_name": self.referred_name,
            "referred_role": self.referred_role,
            "code": self.code,
            "status": self.status,
            "credit_amount": self.credit_amount,
            "created_at": self.created_at,
            "rewarded_at": self.rewarded_at,
        }

    @staticmethod
    def to_public(document):
        return {
            "id": str(document["_id"]),
            "referred_name": document["referred_name"],
            "referred_role": document["referred_role"],
            "status": document["status"],
            "credit_amount": document["credit_amount"],
            "created_at": document["created_at"],
            "rewarded_at": document["rewarded_at"],
        }


def insert_referral(referral):
    try:
        referrals_collection.insert_one(referral.to_document())
    except DuplicateKeyError:
        return False
    return True


def find_by_referred(user_id):
    return referrals_collection.find_one({"referred_id": user_id})


def find_by_referrer(user_id):
    cursor = referrals_collection.find({"referrer_id": user_id})
    return list(cursor.sort([("created_at", -1), ("_id", -1)]))


def mark_rewarded(referral_id, credit_amount):
    result = referrals_collection.update_one(
        {"_id": referral_id, "status": "pending"},
        {
            "$set": {
                "status": "rewarded",
                "credit_amount": credit_amount,
                "rewarded_at": datetime.now(timezone.utc),
            }
        },
    )
    return result.modified_count == 1
