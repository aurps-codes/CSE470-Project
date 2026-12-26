"""Reminders for classes, payments and approvals (R19 / F19).

Other features only need the functions under "Events". Each one saves an in-app
notification; the reminder job (reminder_job.py) then emails it.
"""

from datetime import datetime, timedelta, timezone

from bson import ObjectId

from app.exceptions import AppError
from app.models import class_session as class_model
from app.models import notification as notification_model
from app.models import user as user_model
from app.models.class_session import LOCAL_TIMEZONE
from app.models.notification import Notification
from app.services import email_service


def notify(user_id, kind, title, message, link, dedupe_key):
    """Create one notification. Returns False if the user already had it."""
    if kind not in notification_model.KINDS:
        raise ValueError(f"Unknown notification kind: {kind}")
    return notification_model.insert_once(
        Notification(ObjectId(user_id), kind, title, message, link, dedupe_key)
    )


# ---------- Events: payments (for the payment feature, F5) ----------

def remind_payment_due(user_id, payment_id, amount, due_date, link="/notifications"):
    """Call when a payment is waiting. Safe to call again and again: the user is
    reminded once for each due date. due_date is a datetime.date."""
    return notify(
        user_id,
        "payment",
        "Payment due",
        f"Your payment of BDT {amount} is due on {due_date.strftime('%d %b %Y')}.",
        link,
        f"payment:{payment_id}:due:{due_date.isoformat()}",
    )


def notify_payment_received(user_id, payment_id, amount, link="/notifications"):
    """Call after a payment succeeds."""
    return notify(
        user_id,
        "payment",
        "Payment received",
        f"We received your payment of BDT {amount}. Thank you.",
        link,
        f"payment:{payment_id}:received",
    )


# ---------- Events: approvals ----------

def notify_course_review(request, approved, reason=None):
    subject = request["subject"]
    if approved:
        title, message = "Course approved", f"You are now verified to teach {subject}."
    else:
        title, message = "Course not approved", f"Your request for {subject} was rejected. Reason: {reason}"
    status = "approved" if approved else "rejected"
    return notify(
        request["teacher_id"], "approval", title, message, "/verify-course", f"verification:{request['_id']}:{status}"
    )


# ---------- Events: classes ----------

def create_class_reminders(now=None):
    """Remind the teacher and student of every class that starts within 24 hours,
    and once more within the last hour. Cancelled classes are left out."""
    now = now or datetime.now(timezone.utc)
    created = 0
    for lesson in class_model.find_starting_between(now, now + timedelta(hours=24)):
        soon = lesson["start_at"] - now <= timedelta(hours=1)
        stage = "1h" if soon else "24h"
        start = lesson["start_at"].astimezone(LOCAL_TIMEZONE)
        when = start.strftime("%a %d %b at %H:%M")
        for user_id, other in (
            (lesson["teacher_id"], lesson["student_name"]),
            (lesson["student_id"], lesson["teacher_name"]),
        ):
            created += notify(
                user_id,
                "session",
                "Class starting soon" if soon else "Upcoming class",
                f"{lesson['subject']} class with {other} on {when} (Bangladesh time).",
                f"/classes/{lesson['_id']}",
                f"class:{lesson['_id']}:{stage}",
            )
    return created


# ---------- Email ----------

def send_pending_emails():
    sent = 0
    while True:
        item = notification_model.claim_next_email()
        if item is None:
            return sent
        user = user_model.find_by_id(item["user_id"])
        if user is not None:
            email_service.send_reminder_email(
                user["email"], user["full_name"], item["title"], item["message"], item["link"]
            )
            sent += 1


# ---------- Notification center ----------

def get_list(user):
    items = notification_model.find_for_user(user["_id"])
    return {
        "unread": notification_model.count_unread(user["_id"]),
        "items": [Notification.to_public(item) for item in items],
    }


def get_unread_count(user):
    return {"count": notification_model.count_unread(user["_id"])}


def mark_read(user, notification_id):
    if not notification_model.mark_read(notification_id, user["_id"]):
        raise AppError("Notification not found.", 404)
    return get_unread_count(user)


def mark_all_read(user):
    notification_model.mark_all_read(user["_id"])
    return get_unread_count(user)
