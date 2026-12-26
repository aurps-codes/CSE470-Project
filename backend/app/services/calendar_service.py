"""Conflict-free class scheduling (R18 / F18).

A teacher picks a student, a subject, the first date, a start time, a length and how
many weeks it repeats. The service works out every weekly class, then checks each one:
  - public holiday (from NagerAPI, see holiday_service)  -> left out, if the teacher wants
  - double booking: the teacher OR the student already has a class at that time -> refused
Only when nothing clashes are the classes saved.

The new classes are "pending" until the student accepts them (answer_schedule), because a
teacher should not be able to fill a student's calendar without asking. Pending classes:
  - cannot be joined, checked in to, reviewed or exported
  - block the time for the teacher (the same hour cannot be offered to two students),
    but not for the student. Otherwise a teacher could block a student by sending requests

Times are typed and shown in Bangladesh time and saved in UTC.
"""

from datetime import datetime, timedelta, timezone

from bson import ObjectId

from app import config
from app.exceptions import AppError
from app.models import class_session as class_model
from app.models import parent_link as parent_link_model
from app.models import user as user_model
from app.models.class_session import LOCAL_TIMEZONE, ClassSession
from app.services import email_service, holiday_service

WEEKDAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
MAX_CALENDAR_DAYS = 100   # the calendar page asks for about one month at a time


def local_today():
    return datetime.now(LOCAL_TIMEZONE).date()


def _local_text(moment):
    """UTC datetime -> "HH:MM" in Bangladesh time."""
    return moment.astimezone(LOCAL_TIMEZONE).strftime("%H:%M")


def _overlaps(start_a, end_a, start_b, end_b):
    # Two classes clash when one starts before the other ends.
    # 10:00-11:00 and 11:00-12:00 do NOT clash (one ends exactly when the other starts).
    return start_a < end_b and start_b < end_a


def _find_student(email):
    student = user_model.find_by_email(email.lower())
    if student is None or student["role"] != "student" or not student["is_verified"]:
        raise AppError("No student found with this email.", 404)
    return student


def _verified_subject(teacher, subject):
    """Return the subject as the admin saved it, or raise if the teacher is not verified for it."""
    subject = " ".join(subject.split())
    for verified in teacher.get("verified_subjects", []):
        if verified.lower() == subject.lower():
            return verified
    raise AppError("You can only schedule a subject the admin has verified for you. Verify the course first.", 400)


def _conflict_text(busy_class, teacher, student):
    """Explain a clash without showing other people's private details."""
    time_text = f"{_local_text(busy_class['start_at'])}-{_local_text(busy_class['end_at'])}"
    if busy_class["status"] == "pending":
        return f"You already offered {busy_class['student_name']} a {busy_class['subject']} class at {time_text}"
    if busy_class["teacher_id"] == teacher["_id"]:
        return f"You already teach {busy_class['student_name']} ({busy_class['subject']}) at {time_text}"
    # The student is busy with another teacher: the other teacher's name is not shown
    return f"{student['full_name']} already has a {busy_class['subject']} class at {time_text}"


def plan_schedule(data, teacher):
    """Work out every weekly class and check it. Nothing is saved here.
    Returns (student, subject, planned, holiday_source)."""
    student = _find_student(data.student_email)
    subject = _verified_subject(teacher, data.subject)

    # Dates are checked like homework due dates: today is fine, yesterday is not
    if data.first_date < local_today():
        raise AppError("The first class cannot be on a past date.", 400)

    hour, minute = [int(part) for part in data.start_time.split(":")]
    planned = []
    for week in range(1, data.weeks + 1):
        day = data.first_date + timedelta(weeks=week - 1)
        start_local = datetime(day.year, day.month, day.day, hour, minute, tzinfo=LOCAL_TIMEZONE)
        start_at = start_local.astimezone(timezone.utc)
        end_at = start_at + timedelta(minutes=data.duration_minutes)
        planned.append(
            {
                "week": week,
                "local_date": day,
                "weekday": WEEKDAYS[day.weekday()],
                "local_start": _local_text(start_at),
                "local_end": _local_text(end_at),
                "start_at": start_at,
                "end_at": end_at,
                "status": "ok",
                "holiday_name": None,
                "conflict": None,
            }
        )

    # 1) Public holidays from NagerAPI
    holidays, holiday_source = holiday_service.holidays_by_date(data.first_date, planned[-1]["local_date"])

    # 2) Every scheduled class of the teacher or the student in the whole period (one query)
    busy = class_model.find_scheduled_between(
        [teacher["_id"], student["_id"]], planned[0]["start_at"], planned[-1]["end_at"]
    )
    busy += class_model.find_pending_of_teacher(teacher["_id"], planned[0]["start_at"], planned[-1]["end_at"])

    for item in planned:
        item["holiday_name"] = holidays.get(item["local_date"].isoformat())
        if item["holiday_name"] and data.skip_holidays:
            item["status"] = "holiday"      # this week is left out, so a clash does not matter
            continue
        for busy_class in busy:
            if _overlaps(item["start_at"], item["end_at"], busy_class["start_at"], busy_class["end_at"]):
                item["status"] = "conflict"
                item["conflict"] = _conflict_text(busy_class, teacher, student)
                break

    # The student needs time to accept. Weeks left out because of a holiday do not matter
    kept = [item for item in planned if item["status"] != "holiday"]
    if kept and kept[0]["start_at"] <= _answer_deadline(datetime.now(timezone.utc)):
        raise AppError(
            f"The first class must start more than {config.CLASS_JOIN_EARLY_MINUTES} minutes from now. "
            "Check the date and AM/PM.",
            400,
        )

    return student, subject, planned, holiday_source


def _count(planned, status):
    return len([item for item in planned if item["status"] == status])


def preview_schedule(data, teacher):
    _, _, planned, holiday_source = plan_schedule(data, teacher)
    ok_count = _count(planned, "ok")
    conflict_count = _count(planned, "conflict")
    return {
        "classes": planned,
        "ok_count": ok_count,
        "holiday_count": _count(planned, "holiday"),
        "conflict_count": conflict_count,
        "holiday_source": holiday_source,
        "can_save": conflict_count == 0 and ok_count > 0,
    }


def create_schedule(data, teacher, background_tasks):
    """Save the classes as "pending" and ask the student."""
    student, subject, planned, _ = plan_schedule(data, teacher)

    conflicts = [item for item in planned if item["status"] == "conflict"]
    if conflicts:
        first = conflicts[0]
        more = f" (and {len(conflicts) - 1} more)" if len(conflicts) > 1 else ""
        raise AppError(
            f"Double booking on {first['local_date'].strftime('%d %b %Y')}: {first['conflict']}{more}. "
            "Choose another time.",
            409,
        )

    to_save = [item for item in planned if item["status"] == "ok"]
    if not to_save:
        raise AppError("Every chosen week falls on a public holiday. Choose other dates.", 400)

    now = datetime.now(timezone.utc)
    if class_model.count_waiting_schedules(teacher["_id"], student["_id"], now) >= config.MAX_WAITING_SCHEDULES:
        raise AppError(
            f"{student['full_name']} still has {config.MAX_WAITING_SCHEDULES} unanswered requests from you.", 409
        )

    series_id = ObjectId()
    note = data.note if data.note else None   # empty text becomes "no note"
    sessions = [
        ClassSession(series_id, teacher, student, subject, note, item["start_at"], data.duration_minutes, number, len(to_save))
        for number, item in enumerate(to_save, start=1)
    ]
    for session in sessions:
        session.status = "pending"
    class_model.insert_many(sessions)

    first = sessions[0]
    background_tasks.add_task(
        email_service.send_class_change_email,
        student["email"],
        student["full_name"],
        f"New class request: {subject}",
        f"{teacher['full_name']} would like to teach you {subject}.\n"
        f"{len(sessions)} class(es), the first on {first.start_at.astimezone(LOCAL_TIMEZONE):%a %d %b %Y, %H:%M}.\n\n"
        "Please accept or decline it on TutorNest.",
    )

    skipped = [
        f"{item['local_date'].isoformat()} ({item['holiday_name']})" for item in planned if item["status"] == "holiday"
    ]
    return series_id, class_model.find_series(str(series_id)), skipped


def delete_schedule(series_id, teacher):
    """A teacher removes a schedule they made by mistake. This is only allowed while the first
    class is still outside the notice period. After that, classes are cancelled one by one
    (F16). Otherwise a teacher could remove the schedule one hour before a class and avoid
    the late cancellation."""
    classes = class_model.find_series(series_id)
    if not classes or classes[0]["teacher_id"] != teacher["_id"]:
        raise AppError("Schedule not found.", 404)

    # The student has not accepted anything yet, so the teacher can simply take the request back
    if all(item["status"] in ("pending", "declined") for item in classes):
        return class_model.delete_unanswered(classes[0]["series_id"])

    now = datetime.now(timezone.utc)
    if any(item["start_at"] <= now for item in classes):
        raise AppError("Classes of this schedule have already started. Cancel the other classes one by one.", 400)
    if any(item["start_at"] <= now + timedelta(hours=config.CANCEL_NOTICE_HOURS) for item in classes):
        raise AppError(
            f"A class of this schedule starts in less than {config.CANCEL_NOTICE_HOURS} hours. "
            "Cancel the classes one by one.",
            400,
        )

    return class_model.delete_series(classes[0]["series_id"])


# ---------- The student answers a new schedule ----------

def _answer_deadline(now):
    # A class can be accepted until its video room opens, 10 minutes before it starts
    return now + timedelta(minutes=config.CLASS_JOIN_EARLY_MINUTES)


def list_schedule_requests(user):
    """One item per schedule that is not accepted (for the calendar page).
    A student sees the requests to answer. A teacher sees waiting and declined ones."""
    now = datetime.now(timezone.utc)
    classes = class_model.find_unanswered(user["_id"], _answer_deadline(now))

    by_series = {}
    for item in classes:
        if user["role"] == "student" and item["status"] == "declined":
            continue   # already answered
        by_series.setdefault(item["series_id"], []).append(item)

    result = []
    notice_end = now + timedelta(hours=config.CANCEL_NOTICE_HOURS)
    for series_id, items in by_series.items():
        first = items[0]
        first_day = first["start_at"].astimezone(LOCAL_TIMEZONE).date()
        result.append(
            {
                "series_id": str(series_id),
                "teacher_id": str(first["teacher_id"]),
                "teacher_name": first["teacher_name"],
                "student_name": first["student_name"],
                "subject": first["subject"],
                "note": first["note"],
                "status": first["status"],                    # "pending" or "declined"
                "decline_reason": first.get("decline_reason"),
                "class_count": len(items),
                "weekday": WEEKDAYS[first_day.weekday()],
                "first_date": first_day,
                "local_start": _local_text(first["start_at"]),
                "local_end": _local_text(first["end_at"]),
                "starts_soon": first["start_at"] <= notice_end,   # too late for a free cancellation
            }
        )
    return result


def answer_schedule(series_id, accept, reason, student, background_tasks):
    """The student accepts or declines all classes of a schedule together.
    If some weeks have already passed, the answer is only about the coming ones."""
    classes = class_model.find_series(series_id)
    if not classes or classes[0]["student_id"] != student["_id"]:
        raise AppError("Request not found.", 404)

    pending = [item for item in classes if item["status"] == "pending"]
    if not pending:
        raise AppError("You have already answered this request.", 409)
    now = datetime.now(timezone.utc)
    coming = [item for item in pending if item["start_at"] > _answer_deadline(now)]
    if not coming:
        raise AppError("These classes have already started, so the request is too old.", 400)

    teacher_name = coming[0]["teacher_name"]
    if accept:
        # Checked again: both may have got other classes since the teacher asked
        busy = class_model.find_scheduled_between(
            [coming[0]["teacher_id"], student["_id"]], coming[0]["start_at"], coming[-1]["end_at"]
        )
        for item in coming:
            for busy_class in busy:
                if not _overlaps(item["start_at"], item["end_at"], busy_class["start_at"], busy_class["end_at"]):
                    continue
                day = item["start_at"].astimezone(LOCAL_TIMEZONE).strftime("%d %b %Y")
                if student["_id"] == busy_class["student_id"]:
                    raise AppError(f"You already have a {busy_class['subject']} class at this time on {day}.", 409)
                raise AppError(f"{teacher_name} is no longer free on {day}. Please ask for another time.", 409)

    class_ids = [item["_id"] for item in coming]
    done = class_model.accept_classes(class_ids, now) if accept else class_model.decline_classes(class_ids, reason)
    if not done:
        raise AppError("This request was changed a moment ago. Please reload the page.", 409)

    answer = "accepted" if accept else "declined"
    teacher = user_model.find_by_id(coming[0]["teacher_id"])
    if teacher is not None:
        text = f"{student['full_name']} {answer} your {coming[0]['subject']} classes ({len(coming)})."
        if reason and not accept:
            text += f"\nReason: {reason}"
        background_tasks.add_task(
            email_service.send_class_change_email,
            teacher["email"], teacher["full_name"], f"Class request {answer}: {coming[0]['subject']}", text,
        )
    return len(coming)


def _linked_student_ids(parent):
    return [link["student_id"] for link in parent_link_model.find_by_parent(parent["_id"])]


def get_calendar(user, start=None, end=None):
    """Classes (and public holidays) between two Bangladesh dates, both included.
    Teachers see the classes they teach, students their own, parents their children's."""
    start = start or local_today()
    end = end or start + timedelta(days=30)
    if end < start:
        raise AppError("The end date must be after the start date.", 400)
    if (end - start).days > MAX_CALENDAR_DAYS:
        raise AppError(f"Ask for at most {MAX_CALENDAR_DAYS} days at a time.", 400)

    # Bangladesh midnight at the start, and midnight after the last day, in UTC
    range_start = datetime(start.year, start.month, start.day, tzinfo=LOCAL_TIMEZONE).astimezone(timezone.utc)
    after_end = end + timedelta(days=1)
    range_end = datetime(after_end.year, after_end.month, after_end.day, tzinfo=LOCAL_TIMEZONE).astimezone(timezone.utc)

    if user["role"] == "teacher":
        classes = class_model.find_for_teacher(user["_id"], range_start, range_end)
    elif user["role"] == "student":
        classes = class_model.find_for_students([user["_id"]], range_start, range_end)
    elif user["role"] == "parent":
        classes = class_model.find_for_students(_linked_student_ids(user), range_start, range_end)
    else:
        raise AppError("The class calendar is for students, teachers and parents.", 403)

    holidays, source = holiday_service.holidays_between(start, end)
    return {
        "start": start,
        "end": end,
        "timezone": config.CLASS_TIMEZONE_NAME,
        "classes": classes,
        "holidays": holidays,
        "holiday_country": config.HOLIDAY_COUNTRY.upper(),
        "holiday_source": source,
    }


# ---------- Calendar file (.ics) for Google Calendar, Outlook or a phone ----------

def _ics_text(text):
    # iCalendar needs \ , ; and new lines escaped inside text values
    return text.replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\n", "\\n")


def _ics_time(moment):
    return moment.astimezone(timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def export_ics(user):
    """All upcoming classes of the user as an iCalendar file. Google Calendar can import it
    (Settings > Import & export), and so can Outlook and phone calendars."""
    if user["role"] == "parent":
        classes = []
        for student_id in _linked_student_ids(user):
            classes += class_model.find_upcoming_for_user(student_id, datetime.now(timezone.utc))
    else:
        classes = class_model.find_upcoming_for_user(user["_id"], datetime.now(timezone.utc))

    now = _ics_time(datetime.now(timezone.utc))
    lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//TutorNest//Class Schedule//EN",
        "CALSCALE:GREGORIAN",
        "METHOD:PUBLISH",
        "X-WR-CALNAME:TutorNest classes",
    ]
    for item in classes:
        if user["role"] == "teacher":
            title = f"{item['subject']} class with {item['student_name']}"
        else:
            title = f"{item['subject']} class with {item['teacher_name']}"
        details = f"TutorNest class {item['class_number']} of {item['series_size']}."
        if item.get("note"):
            details += " Note: " + item["note"]
        lines += [
            "BEGIN:VEVENT",
            f"UID:{item['_id']}@tutornest",
            f"DTSTAMP:{now}",
            f"SEQUENCE:{item.get('reschedule_count', 0)}",   # a higher number replaces the old time
            f"DTSTART:{_ics_time(item['start_at'])}",
            f"DTEND:{_ics_time(item['end_at'])}",
            "SUMMARY:" + _ics_text(title),
            "DESCRIPTION:" + _ics_text(details),
            "END:VEVENT",
        ]
    lines.append("END:VCALENDAR")
    return "\r\n".join(lines) + "\r\n"   # the iCalendar format uses Windows line endings