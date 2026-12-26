"""Cancel or reschedule a class, with notice rules (R16 / F16).

"Session" here means a class session, not a login session.

Example: a class on Friday at 17:00, with 24 hours notice.
    until Thursday 17:00   cancel: free.               reschedule: allowed
    after Thursday 17:00   cancel: late, -10 points.   reschedule: too late
    after Friday 16:50     the class room is open, so the class can no longer be cancelled

A reschedule is only a REQUEST. The other person has to accept it, because the new time
must suit them too. Until then the class stays at its old time.
"""

from datetime import datetime, timedelta, timezone

from app import config
from app.exceptions import AppError
from app.models import class_session as class_model
from app.models import user as user_model
from app.models.class_session import LOCAL_TIMEZONE
from app.services import attendance_service, calendar_service, email_service, holiday_service, reliability_service

CHANGED_MESSAGE = "This class was changed a moment ago. Please reload the page."


def _now():
    return datetime.now(timezone.utc)


def _time_text(moment):
    """UTC datetime -> "Fri 01 Jan 2027, 17:00" in Bangladesh time."""
    return moment.astimezone(LOCAL_TIMEZONE).strftime("%a %d %b %Y, %H:%M")


def _other_role(role):
    return "student" if role == "teacher" else "teacher"


def _get_class(class_id, user):
    # attendance_service.find_lesson already checks that the user takes part in this class
    lesson = attendance_service.find_lesson(class_id, user)
    if user["role"] not in ("teacher", "student"):
        raise AppError("Only the teacher and the student can change a class.", 403)
    return lesson


def get_deadline(lesson):
    """The last moment for a free cancellation or a reschedule request."""
    return lesson["start_at"] - timedelta(hours=config.CANCEL_NOTICE_HOURS)


def _is_late(lesson, now):
    # Also for a class added at the last minute: the student has accepted it
    return now > get_deadline(lesson)


def _why_not_cancel(lesson, now):
    """Why this class cannot be cancelled, or None when it can."""
    if lesson["status"] == "cancelled":
        return "This class is already cancelled."
    if lesson["status"] != "scheduled":
        return "The student has not accepted this class, so there is nothing to change yet."
    if now >= attendance_service.windows(lesson)["join_opens"]:
        return "The class room is already open, so this class can no longer be changed."
    return None


def _why_not_reschedule(lesson, now):
    """Why nobody can ask to move this class, or None when they can."""
    problem = _why_not_cancel(lesson, now)
    if problem is not None:
        return problem
    if now > get_deadline(lesson):
        return f"A class can only be moved more than {config.CANCEL_NOTICE_HOURS} hours before it starts."
    if lesson.get("reschedule_count", 0) >= config.MAX_RESCHEDULES:
        return f"This class has already been moved {config.MAX_RESCHEDULES} times."
    if lesson.get("reschedule_request") is not None:
        return "There is already a request to move this class."
    return None


def _email_other_person(background_tasks, lesson, user, subject, text):
    """Tell the other person by email. It runs in the background, so the page does not wait."""
    other = user_model.find_by_id(lesson[_other_role(user["role"]) + "_id"])
    if other is not None:
        background_tasks.add_task(
            email_service.send_class_change_email, other["email"], other["full_name"], subject, text
        )


def get_options(class_id, user):
    """What this user can do with the class right now, and what it would cost."""
    lesson = _get_class(class_id, user)
    now = _now()
    why_not_cancel = _why_not_cancel(lesson, now)
    return {
        "lesson": lesson,
        "notice_hours": config.CANCEL_NOTICE_HOURS,
        "deadline": get_deadline(lesson),
        "can_cancel": why_not_cancel is None,
        "why_not_cancel": why_not_cancel,
        "is_late": _is_late(lesson, now),
        "penalty": config.LATE_CANCEL_PENALTY,
        "why_not_reschedule": _why_not_reschedule(lesson, now),
        "reliability": reliability_service.get_reliability(user),
    }


def cancel_class(class_id, reason, user, background_tasks):
    lesson = _get_class(class_id, user)
    now = _now()
    problem = _why_not_cancel(lesson, now)
    if problem is not None:
        raise AppError(problem, 400)

    late = _is_late(lesson, now)
    if not class_model.cancel_class(lesson["_id"], user["role"], user["_id"], reason, late):
        raise AppError(CHANGED_MESSAGE, 409)

    _email_other_person(
        background_tasks, lesson, user,
        f"Class cancelled: {lesson['subject']}, {_time_text(lesson['start_at'])}",
        f"{user['full_name']} cancelled the {lesson['subject']} class on {_time_text(lesson['start_at'])}.\n"
        f"Reason: {reason}",
    )
    return class_model.find_by_id(lesson["_id"]), late


def _check_new_time(lesson, user, start_at, end_at):
    """Raise when the teacher or the student already has a class at the new time (F18)."""
    busy = class_model.find_scheduled_between([lesson["teacher_id"], lesson["student_id"]], start_at, end_at)
    for other_class in busy:
        if other_class["_id"] == lesson["_id"]:
            continue   # this class itself, at its old time
        if user["_id"] in (other_class["teacher_id"], other_class["student_id"]):
            raise AppError("You already have another class at this time.", 409)
        # Do not tell what the other person is doing at that time
        raise AppError(f"{lesson[_other_role(user['role']) + '_name']} is not free at this time.", 409)


def request_reschedule(class_id, data, user, background_tasks):
    lesson = _get_class(class_id, user)
    now = _now()
    problem = _why_not_reschedule(lesson, now)
    if problem is not None:
        raise AppError(problem, 400)

    hour, minute = [int(part) for part in data.new_time.split(":")]
    day = data.new_date
    start_at = datetime(day.year, day.month, day.day, hour, minute, tzinfo=LOCAL_TIMEZONE).astimezone(timezone.utc)
    end_at = start_at + timedelta(minutes=lesson["duration_minutes"])

    if start_at == lesson["start_at"]:
        raise AppError("This is the time the class already has.", 400)
    if start_at < now + timedelta(hours=config.CANCEL_NOTICE_HOURS):
        raise AppError(f"The new time must be at least {config.CANCEL_NOTICE_HOURS} hours from now.", 400)
    if start_at > now + timedelta(days=config.MAX_RESCHEDULE_DAYS):
        raise AppError(f"The new time can be at most {config.MAX_RESCHEDULE_DAYS} days from now.", 400)
    _check_new_time(lesson, user, start_at, end_at)

    # A public holiday (NagerAPI, F18) is allowed, but the other person will see a warning
    holidays, _ = holiday_service.holidays_by_date(day, day)
    request = {
        "requested_by": user["role"],
        "requested_at": now.replace(microsecond=0),
        "start_at": start_at,
        "end_at": end_at,
        "reason": data.reason,
        "holiday_name": holidays.get(day.isoformat()),
    }
    if not class_model.save_request(lesson["_id"], request):
        raise AppError(CHANGED_MESSAGE, 409)

    _email_other_person(
        background_tasks, lesson, user,
        f"New time requested: {lesson['subject']} class",
        f"{user['full_name']} asks to move the {lesson['subject']} class\n"
        f"from {_time_text(lesson['start_at'])}\nto   {_time_text(start_at)}.\n"
        f"Reason: {data.reason}\n\nPlease accept or decline it on TutorNest. Until then the old time stays.",
    )
    return class_model.find_by_id(lesson["_id"])


def _get_waiting_request(lesson):
    request = lesson.get("reschedule_request")
    if request is None or lesson["status"] != "scheduled":
        raise AppError("There is no request for this class.", 404)
    return request


def answer_request(class_id, accept, user, background_tasks):
    """The other person accepts or declines the new time."""
    lesson = _get_class(class_id, user)
    request = _get_waiting_request(lesson)
    if request["requested_by"] == user["role"]:
        raise AppError("You made this request, so the other person has to answer it.", 403)

    if accept:
        now = _now()
        if now >= attendance_service.windows(lesson)["join_opens"]:
            raise AppError("The class is about to start, so it can no longer be moved.", 400)
        if request["start_at"] <= now:
            raise AppError("The new time has already passed.", 400)
        # Checked again: one of them may have got another class since the request was made
        _check_new_time(lesson, user, request["start_at"], request["end_at"])
        done = class_model.move_class(lesson["_id"], request)
    else:
        done = class_model.remove_request(lesson["_id"], request)
    if not done:
        raise AppError(CHANGED_MESSAGE, 409)

    if accept:
        result = f"The class is now on {_time_text(request['start_at'])}."
    else:
        result = f"The class stays on {_time_text(lesson['start_at'])}."
    _email_other_person(
        background_tasks, lesson, user,
        f"New time {'accepted' if accept else 'declined'}: {lesson['subject']} class",
        f"{user['full_name']} {'accepted' if accept else 'declined'} the new time. {result}",
    )
    return class_model.find_by_id(lesson["_id"]), result


def withdraw_request(class_id, user):
    """The person who asked for a new time takes the request back."""
    lesson = _get_class(class_id, user)
    request = _get_waiting_request(lesson)
    if request["requested_by"] != user["role"]:
        raise AppError("Only the person who made the request can take it back.", 403)
    if not class_model.remove_request(lesson["_id"], request):
        raise AppError(CHANGED_MESSAGE, 409)
    return class_model.find_by_id(lesson["_id"])


def get_overview(user):
    """For the calendar page: my reliability score and everything that waits for an answer."""
    return {
        "reliability": reliability_service.get_reliability(user),
        "notice_hours": config.CANCEL_NOTICE_HOURS,
        "requests": class_model.find_with_request(user["_id"], _now()),   # new time for one class
        "schedule_requests": calendar_service.list_schedule_requests(user),   # new schedules (F18)
    }
