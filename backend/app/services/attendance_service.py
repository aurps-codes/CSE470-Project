"""Attendance: check-in and check-out by both sides (R20 / F20).

For a class from 17:00 to 18:00 (with the default settings):
    check in        16:50 - 18:00
    check out       17:50 - 20:00, only after checking in
    completed       when the teacher AND the student have checked in and out
"""

from datetime import datetime, timedelta, timezone

from bson import ObjectId
from bson.errors import InvalidId

from app import config
from app.exceptions import AppError
from app.models import attendance as attendance_model
from app.models import class_session as class_model
from app.models import parent_link as parent_link_model
from app.models.class_session import ClassSession

HISTORY_DAYS = 60
AHEAD_DAYS = 30


def _now():
    return datetime.now(timezone.utc)


def windows(lesson):
    """When each button works for this class."""
    return {
        "join_opens": lesson["start_at"] - timedelta(minutes=config.CLASS_JOIN_EARLY_MINUTES),
        "join_closes": lesson["end_at"] + timedelta(minutes=config.CLASS_JOIN_LATE_MINUTES),
        "check_out_opens": lesson["end_at"] - timedelta(minutes=config.CHECKOUT_EARLY_MINUTES),
        "check_out_closes": lesson["end_at"] + timedelta(hours=config.CHECKOUT_LATE_HOURS),
    }


def find_lesson(class_id, user):
    """The class, only if this user takes part in it. Parents may look at their child's class.
    Anyone else gets "not found", so ids of other people's classes give nothing away."""
    try:
        lesson = class_model.find_by_id(ObjectId(class_id))
    except (InvalidId, TypeError):
        lesson = None
    if lesson is not None:
        if user["_id"] in (lesson["teacher_id"], lesson["student_id"]):
            return lesson
        if user["role"] == "parent" and lesson["student_id"] in _child_ids(user):
            return lesson
    raise AppError("Class not found.", 404)


def _child_ids(parent):
    return [link["student_id"] for link in parent_link_model.find_by_parent(parent["_id"])]


def _state(lesson, record, role, now):
    """One class as the page shows it, including which buttons are allowed right now."""
    record = record or {}
    times = windows(lesson)
    scheduled = lesson["status"] == "scheduled"
    takes_part = scheduled and role in attendance_model.ROLES
    checked_in = record.get(f"{role}_check_in") is not None
    checked_out = record.get(f"{role}_check_out") is not None

    if record.get("completed_at"):
        status = "completed"
    elif now < times["join_opens"]:
        status = "upcoming"
    elif now <= times["check_out_closes"]:
        status = "open"
    elif any(record.get(field) for field in attendance_model.TIME_FIELDS):
        status = "incomplete"
    else:
        status = "missed"

    state = {field: record.get(field) for field in attendance_model.TIME_FIELDS}
    state.update(
        {
            "lesson": ClassSession.to_public(lesson),
            "status": status,
            "completed_at": record.get("completed_at"),
            "can_join": takes_part and times["join_opens"] <= now <= times["join_closes"],
            "can_check_in": takes_part and not checked_in and times["join_opens"] <= now <= lesson["end_at"],
            "can_check_out": takes_part
            and checked_in
            and not checked_out
            and times["check_out_opens"] <= now <= times["check_out_closes"],
            "join_opens_at": times["join_opens"],
            "check_out_opens_at": times["check_out_opens"],
        }
    )
    return state


def get_one(user, class_id):
    lesson = find_lesson(class_id, user)
    return _state(lesson, attendance_model.find_by_class(lesson["_id"]), user["role"], _now())


def get_list(user):
    """Classes of the last 60 and next 30 days, newest first, with a summary."""
    now = _now()
    start, end = now - timedelta(days=HISTORY_DAYS), now + timedelta(days=AHEAD_DAYS)
    if user["role"] == "teacher":
        lessons = class_model.find_for_teacher(user["_id"], start, end)
    elif user["role"] == "student":
        lessons = class_model.find_for_students([user["_id"]], start, end)
    elif user["role"] == "parent":
        lessons = class_model.find_for_students(_child_ids(user), start, end)
    else:
        raise AppError("Attendance is for students, teachers and parents.", 403)

    lessons = [lesson for lesson in lessons if lesson["status"] == "scheduled"]
    records = attendance_model.find_by_classes([lesson["_id"] for lesson in lessons])
    items = [_state(lesson, records.get(lesson["_id"]), user["role"], now) for lesson in reversed(lessons)]

    summary = {key: 0 for key in ("completed", "incomplete", "missed", "upcoming")}
    for item in items:
        if item["status"] in summary:
            summary[item["status"]] += 1
    return {"summary": summary, "classes": items}


def _record(user, class_id, action):
    lesson = find_lesson(class_id, user)
    now = _now()
    role = user["role"]
    record = attendance_model.find_by_class(lesson["_id"]) or {}
    state = _state(lesson, record, role, now)

    if not state[f"can_{action}"]:
        label = action.replace("_", " ")
        if record.get(f"{role}_{action}"):
            raise AppError(f"You have already done your {label} for this class.", 400)
        if action == "check_out" and not record.get(f"{role}_check_in"):
            raise AppError("Check in before you check out.", 400)
        raise AppError(f"The {label} time for this class is not open.", 400)

    attendance_model.ensure_exists(lesson)
    if not attendance_model.set_time_once(lesson["_id"], f"{role}_{action}", now):
        raise AppError("This was already recorded.", 400)
    attendance_model.mark_completed_if_full(lesson["_id"], now)
    return get_one(user, class_id)


def check_in(user, class_id):
    return _record(user, class_id, "check_in")


def check_out(user, class_id):
    return _record(user, class_id, "check_out")
