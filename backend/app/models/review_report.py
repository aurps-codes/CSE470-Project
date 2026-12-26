"""Reports about reviews: "this review looks fake" (R10 / F10). The admin decides (R14 / F14)."""

from datetime import datetime, timezone

from pymongo.errors import DuplicateKeyError

from app.models.database import review_reports_collection

REPORT_REASONS = {
    "fake": "Fake review, this did not happen",
    "abusive": "Rude or abusive language",
    "personal_info": "Contains personal information",
    "wrong_teacher": "About another teacher",
    "other": "Something else",
}


class ReviewReport:
    """One report of one review. A user can have only one report per review."""

    def __init__(self, review_id, reporter, reason, details):
        self.review_id = review_id              # MongoDB _id of the review
        self.reporter_id = reporter["_id"]
        self.reporter_role = reporter["role"]
        self.reason = reason                    # a key of REPORT_REASONS
        self.details = details                  # may be None
        self.created_at = datetime.now(timezone.utc)

    def to_document(self):
        return {
            "review_id": self.review_id,
            "reporter_id": self.reporter_id,
            "reporter_role": self.reporter_role,
            "reason": self.reason,
            "details": self.details,
            "status": "open",                   # open -> accepted (review hidden) or rejected (review kept)
            "created_at": self.created_at,
            "decided_at": None,
        }


# Database operations for review reports

def insert_report(report):
    try:
        review_reports_collection.insert_one(report.to_document())
    except DuplicateKeyError:
        return False   # double click
    return True


def find_one(review_id, reporter_id):
    return review_reports_collection.find_one({"review_id": review_id, "reporter_id": reporter_id})


def find_by_reporter(reporter_id):
    """{review_id: report} for every report this user has made."""
    return {report["review_id"]: report for report in review_reports_collection.find({"reporter_id": reporter_id})}


def find_by_reviews(review_ids):
    """{review_id: [reports, oldest first]}"""
    result = {}
    cursor = review_reports_collection.find({"review_id": {"$in": review_ids}}).sort("created_at", 1)
    for report in cursor:
        result.setdefault(report["review_id"], []).append(report)
    return result


def count_open(review_id):
    return review_reports_collection.count_documents({"review_id": review_id, "status": "open"})


def count_open_by_reporter(reporter_id):
    return review_reports_collection.count_documents({"reporter_id": reporter_id, "status": "open"})


def close_open_reports(review_id, status):
    review_reports_collection.update_many(
        {"review_id": review_id, "status": "open"},
        {"$set": {"status": status, "decided_at": datetime.now(timezone.utc)}},
    )


def delete_report(report_id):
    review_reports_collection.delete_one({"_id": report_id})


def delete_by_review(review_id):
    review_reports_collection.delete_many({"review_id": review_id})
