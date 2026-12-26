"""Finds reviews that may be fake or harmful (R10 / F10).

1. find_problem(): the review is NOT saved, and the student is told what to change.
   Used when saving it would do harm at once (a phone number, or the student's own name).
2. find_flags(): the review is saved and shown, but it goes to the admin's list (F14).
   A flag is only a warning. The computer never hides a review by itself, because an
   honest review can look strange too. The admin decides.
"""

import re
from datetime import datetime, timedelta, timezone

from app import config
from app.models import attendance as attendance_model
from app.models import review as review_model

# The text the admin sees for each flag
FLAG_LABELS = {
    "low_rating": "Low rating (1 or 2 stars)",
    "rude_words": "Rude words",
    "copied_text": "Same text as another review",
    "many_reviews": "Many reviews for this teacher in one day",
    "new_account": "Student account is very new",
    "invited": "Teacher and student are linked by a referral code",
    "no_completed_class": "No completed class with this teacher yet",
}

EMAIL_PATTERN = re.compile(r"\S+@\S+\.\S+")
LINK_PATTERN = re.compile(r"https?://|www\.|\b\w+\.(com|net|org|info|xyz)\b", re.IGNORECASE)
PHONE_PATTERN = re.compile(r"(\d[\s\-().]*){9,}")   # 9 or more digits, e.g. 01712-345678 (Bangla digits too)
RUDE_PATTERN = re.compile(r"\b(fuck\w*|shit\w*|bitch\w*|bastard\w*|asshole\w*|idiot\w*|moron\w*)\b", re.IGNORECASE)

MIN_COPIED_LENGTH = 20   # "Very good teacher" is short and common, so it is not a copy


def _words(text):
    return set(re.findall(r"\w+", text.lower()))


def find_problem(comment, student, teacher):
    """Why this comment cannot be saved, or None when it is fine."""
    if not comment:
        return None

    if EMAIL_PATTERN.search(comment) or LINK_PATTERN.search(comment) or PHONE_PATTERN.search(comment):
        return "Please remove phone numbers, emails and links from your review."

    # The student's own name would tell the teacher who wrote it. Names that the teacher
    # also has are fine: "Hasan sir is great" is about the teacher.
    own_names = _words(student["full_name"]) - _words(teacher["full_name"])
    for word in _words(comment):
        if word in own_names and len(word) >= 3:
            return "Your review contains your own name. Please remove it, so that your review stays anonymous."
    return None


def find_flags(rating, comment, student, teacher):
    """Every warning that fits this review, e.g. ["low_rating", "copied_text"]."""
    now = datetime.now(timezone.utc)
    flags = []

    if rating <= 2:
        flags.append("low_rating")

    if comment and RUDE_PATTERN.search(comment):
        flags.append("rude_words")

    comment_key = review_model.make_comment_key(comment)
    if comment_key and len(comment_key) >= MIN_COPIED_LENGTH:
        if review_model.find_same_comment(comment_key, student["_id"], teacher["_id"]) is not None:
            flags.append("copied_text")

    # Several reviews in 24 hours: a group attack, or a teacher collecting 5-star reviews
    others_today = review_model.count_recent_for_teacher(teacher["_id"], now - timedelta(days=1), student["_id"])
    if others_today + 1 >= config.REVIEWS_PER_DAY_LIMIT:
        flags.append("many_reviews")

    if now - student["created_at"] < timedelta(days=config.NEW_ACCOUNT_DAYS):
        flags.append("new_account")

    # One of them joined TutorNest with the other's referral code (F15), so they may be friends
    if student.get("referred_by") == teacher["_id"] or teacher.get("referred_by") == student["_id"]:
        flags.append("invited")

    if not attendance_model.has_completed_class(teacher["_id"], student["_id"]):
        flags.append("no_completed_class")

    return flags
