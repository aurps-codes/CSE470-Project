"""Reliability score of a teacher or student (R16 / F16).

    score = 100
            - 10 for every late cancellation   (less than 24 hours before the class)
            - 15 for every no-show             (the other person checked in, this user did not)

Only the last 90 days count, so the score recovers when someone improves.
The score is worked out every time it is shown, like the average rating (F10), so it can
never be out of date. The numbers are settings in config.py.
"""

from datetime import datetime, timedelta, timezone

from app import config
from app.models import attendance as attendance_model
from app.models import class_session as class_model


def get_label(score):
    if score >= 90:
        return "Excellent"
    if score >= 70:
        return "Good"
    if score >= 50:
        return "Fair"
    return "Low"


def get_reliability(user):
    """user = a teacher or a student."""
    now = datetime.now(timezone.utc)
    since = now - timedelta(days=config.RELIABILITY_DAYS)

    late_cancellations = class_model.count_late_cancellations(user["_id"], since)

    # Without this, not coming at all would be "cheaper" than cancelling late
    missed = attendance_model.find_missed_by(user["_id"], user["role"], since)
    no_shows = class_model.count_ended([item["class_id"] for item in missed], now)

    score = 100 - late_cancellations * config.LATE_CANCEL_PENALTY - no_shows * config.NO_SHOW_PENALTY
    score = max(score, 0)
    return {
        "score": score,
        "label": get_label(score),
        "late_cancellations": late_cancellations,
        "no_shows": no_shows,
        "days": config.RELIABILITY_DAYS,
    }
