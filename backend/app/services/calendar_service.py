"""Conflict-free class scheduling (R18 / F18).

A teacher picks a student, a subject, the first date, a start time, a length and how
many weeks it repeats. The service works out every weekly class, then checks each one:
  - public holiday (from NagerAPI, see holiday_service)  -> left out, if the teacher wants
  - double booking: the teacher OR the student already has a class at that time -> refused
Only when nothing clashes are the classes saved.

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
from app.services import holiday_service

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


def create_schedule(data, teacher):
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

    series_id = ObjectId()
    note = data.note if data.note else None   # empty text becomes "no note"
    sessions = [
        ClassSession(series_id, teacher, student, subject, note, item["start_at"], data.duration_minutes, number, len(to_save))
        for number, item in enumerate(to_save, start=1)
    ]
    if not class_model.insert_many(sessions):
        raise AppError("Someone booked one of these times a moment ago. Please check again.", 409)

    skipped = [
        f"{item['local_date'].isoformat()} ({item['holiday_name']})" for item in planned if item["status"] == "holiday"
    ]
    return series_id, class_model.find_series(str(series_id)), skipped


def delete_schedule(series_id, teacher):
    """A teacher removes a schedule they made by mistake. This is only allowed before its
    first class starts; after that, classes are cancelled one by one (F16, sprint 3)."""
    classes = class_model.find_series(series_id)
    if not classes or classes[0]["teacher_id"] != teacher["_id"]:
        raise AppError("Schedule not found.", 404)

    now = datetime.now(timezone.utc)
    if any(item["start_at"] <= now for item in classes):
        raise AppError("Classes of this schedule have already started, so it cannot be removed.", 400)

    return class_model.delete_series(classes[0]["series_id"])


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
            f"DTSTART:{_ics_time(item['start_at'])}",
            f"DTEND:{_ics_time(item['end_at'])}",
            "SUMMARY:" + _ics_text(title),
            "DESCRIPTION:" + _ics_text(details),
            "END:VEVENT",
        ]
    lines.append("END:VCALENDAR")
    return "\r\n".join(lines) + "\r\n"   # the iCalendar format uses Windows line endings