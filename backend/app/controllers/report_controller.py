"""Parent progress reports (R17 / F17).

A report collects one child's classes, attendance, homework and scores for half a month.
Parents read it in the app, download it as a PDF and get it by email. When a half-month
ends, the report is made and emailed automatically (see run_auto_reports).
"""

import asyncio
import calendar
from datetime import date, datetime, time, timedelta, timezone

from fpdf import FPDF

from app import config
from app.exceptions import AppError
from app.models import attendance as attendance_model
from app.models import class_session as class_model
from app.models import homework as homework_model
from app.models import parent_link as parent_link_model
from app.models import report as report_model
from app.models import submission as submission_model
from app.models import user as user_model
from app.models.class_session import LOCAL_TIMEZONE
from app.models.report import Report
from app.services import email_service


# ---------- Periods ----------

def _period_of(day):
    """The half-month that contains this day, as (first day, last day)."""
    if day.day <= 15:
        return day.replace(day=1), day.replace(day=15)
    last_day = calendar.monthrange(day.year, day.month)[1]
    return day.replace(day=16), day.replace(day=last_day)


def _previous_period(day):
    start, _ = _period_of(day)
    return _period_of(start - timedelta(days=1))


def _local_today():
    return datetime.now(LOCAL_TIMEZONE).date()


def _local_date(moment):
    return moment.astimezone(LOCAL_TIMEZONE).date()


# ---------- Collecting the data ----------

def _collect_classes(student_id, start, end):
    # From the first midnight of the period to the midnight after it, Bangladesh time
    range_start = datetime.combine(start, time.min, LOCAL_TIMEZONE)
    range_end = datetime.combine(end + timedelta(days=1), time.min, LOCAL_TIMEZONE)
    lessons = [
        lesson for lesson in class_model.find_for_students([student_id], range_start, range_end)
        if lesson["status"] == "scheduled"
    ]
    records = attendance_model.find_by_classes([lesson["_id"] for lesson in lessons])

    now = datetime.now(timezone.utc)
    classes, minutes_attended = [], 0
    for lesson in lessons:
        if records.get(lesson["_id"], {}).get("student_check_in"):
            attendance = "Attended"
            minutes_attended += lesson["duration_minutes"]
        elif lesson["end_at"] < now:
            attendance = "Missed"      # the class is over and the student never checked in
        else:
            attendance = "Upcoming"
        local_start = lesson["start_at"].astimezone(LOCAL_TIMEZONE)
        classes.append({
            "date": local_start.date().isoformat(),
            "start": local_start.strftime("%H:%M"),
            "end": lesson["end_at"].astimezone(LOCAL_TIMEZONE).strftime("%H:%M"),
            "subject": lesson["subject"],
            "teacher_name": lesson["teacher_name"],
            "attendance": attendance,
            "note": lesson.get("note"),
        })
    return classes, round(minutes_attended / 60, 1)


def _collect_homework(student_id, start, end):
    """Homework that was assigned, due, submitted or marked during the period."""
    all_homework = homework_model.find_by_students([student_id])
    submissions = submission_model.find_by_homework_ids([item["_id"] for item in all_homework])

    result = []
    for item in all_homework:
        submission = submissions.get(item["_id"])
        days = [_local_date(item["created_at"]), date.fromisoformat(item["due_date"])]
        if submission is not None:
            days.append(_local_date(submission["submitted_at"]))
            if submission["marked_at"] is not None:
                days.append(_local_date(submission["marked_at"]))
        if not any(start <= day <= end for day in days):
            continue

        if submission is None:
            overdue = date.fromisoformat(item["due_date"]) < _local_today()
            status = "Not submitted" if overdue else "Pending"
        else:
            status = "Marked" if submission["score"] is not None else "Submitted"
        result.append({
            "title": item["title"],
            "teacher_name": item["teacher_name"],
            "due_date": item["due_date"],
            "status": status,
            "is_late": bool(submission and submission["is_late"]),
            "score": submission["score"] if submission else None,
            "max_score": item["max_score"],
            "feedback": submission["feedback"] if submission else None,
        })
    return sorted(result, key=lambda entry: entry["due_date"])


def _summarize(classes, hours_attended, homework):
    def count(items, key, value):
        return sum(1 for item in items if item[key] == value)

    attended = count(classes, "attendance", "Attended")
    missed = count(classes, "attendance", "Missed")
    scores = [100 * item["score"] / item["max_score"] for item in homework if item["score"] is not None]
    return {
        "classes_total": len(classes),
        "classes_attended": attended,
        "classes_missed": missed,
        "classes_upcoming": count(classes, "attendance", "Upcoming"),
        "attendance_percent": round(100 * attended / (attended + missed)) if attended + missed else None,
        "hours_attended": hours_attended,
        "subjects": sorted({item["subject"] for item in classes}),
        "homework_total": len(homework),
        "homework_submitted": sum(1 for item in homework if item["status"] in ("Submitted", "Marked")),
        "homework_late": sum(1 for item in homework if item["is_late"]),
        "homework_missing": count(homework, "status", "Not submitted"),
        "homework_marked": len(scores),
        "average_score_percent": round(sum(scores) / len(scores)) if scores else None,
    }


def _build_report(student, start, end):
    """Collect the data of one period and save it. Returns the saved document."""
    classes, hours_attended = _collect_classes(student["_id"], start, end)
    homework = _collect_homework(student["_id"], start, end)
    summary = _summarize(classes, hours_attended, homework)
    report = Report(student, start.isoformat(), end.isoformat(), summary, classes, homework)
    return report_model.save(report)


# ---------- Text and PDF ----------

def _day_text(iso_text):
    return date.fromisoformat(iso_text).strftime("%d %b %Y")


def _title(report):
    return (
        f"Progress report for {report['student_name']}: "
        f"{_day_text(report['period_start'])} to {_day_text(report['period_end'])}"
    )


def _summary_lines(summary):
    percent = lambda value: "-" if value is None else f"{value}%"
    return [
        f"Classes: {summary['classes_total']} (attended {summary['classes_attended']}, "
        f"missed {summary['classes_missed']}, upcoming {summary['classes_upcoming']})",
        f"Attendance: {percent(summary['attendance_percent'])}",
        f"Hours attended: {summary['hours_attended']}",
        f"Subjects: {', '.join(summary['subjects']) or '-'}",
        f"Homework: {summary['homework_total']} (submitted {summary['homework_submitted']}, "
        f"late {summary['homework_late']}, not submitted {summary['homework_missing']})",
        f"Average score: {percent(summary['average_score_percent'])} "
        f"from {summary['homework_marked']} marked",
    ]


def _score_text(item):
    return "-" if item["score"] is None else f"{item['score']:g} / {item['max_score']:g}"


def _pdf_text(value):
    # The built-in PDF fonts only have Latin letters. Other letters (e.g. Bangla) become "?".
    for fancy, plain in (("\u2018", "'"), ("\u2019", "'"), ("\u201c", '"'), ("\u201d", '"'),
                         ("\u2013", "-"), ("\u2014", "-")):
        value = value.replace(fancy, plain)
    return value.encode("latin-1", "replace").decode("latin-1")


def _pdf_table(pdf, headings, widths, rows):
    pdf.set_font("Helvetica", size=9)
    with pdf.table(col_widths=widths, text_align="LEFT", line_height=5) as table:
        for values in [headings] + rows:
            row = table.row()
            for value in values:
                row.cell(_pdf_text(value))


def _build_pdf(report):
    pdf = FPDF()
    pdf.add_page()

    def line(text, size=11, style="", height=6):
        pdf.set_font("Helvetica", style, size)
        pdf.multi_cell(0, height, _pdf_text(text), new_x="LMARGIN", new_y="NEXT")

    line("TutorNest", 18, "B", 9)
    line(_title(report), 12, "B")
    line(f"Generated on {_local_date(report['generated_at']).strftime('%d %b %Y')}", 9)
    pdf.ln(4)

    line("Summary", 13, "B", 8)
    for text in _summary_lines(report["summary"]):
        line(text)

    pdf.ln(4)
    line("Classes and attendance", 13, "B", 8)
    if report["classes"]:
        _pdf_table(
            pdf, ["Date", "Time", "Subject", "Teacher", "Attendance"], (22, 20, 30, 30, 18),
            [[_day_text(c["date"]), f"{c['start']}-{c['end']}", c["subject"], c["teacher_name"], c["attendance"]]
             for c in report["classes"]],
        )
    else:
        line("No classes in this period.")

    pdf.ln(4)
    line("Homework and scores", 13, "B", 8)
    if report["homework"]:
        _pdf_table(
            pdf, ["Homework", "Teacher", "Due", "Status", "Score", "Feedback"], (32, 24, 20, 20, 16, 38),
            [[h["title"], h["teacher_name"], _day_text(h["due_date"]),
              h["status"] + (" (late)" if h["is_late"] else ""), _score_text(h), h["feedback"] or "-"]
             for h in report["homework"]],
        )
    else:
        line("No homework in this period.")

    return bytes(pdf.output())


def _pdf_name(report):
    return f"progress-report-{report['period_start']}.pdf"


def _email_report(parent, report):
    """Returns "sent", "failed" or "not_configured"."""
    body = f"Hi {parent['full_name']},\n\n{_title(report)}\n\n"
    body += "\n".join(_summary_lines(report["summary"]))
    body += f"\n\nThe full report is attached as a PDF. You can also read it at {config.FRONTEND_URL}/reports\n"
    return email_service.send_progress_report_email(
        parent["email"], _title(report), body, _build_pdf(report), _pdf_name(report)
    )


# ---------- What a parent can do ----------

def _child_ids(parent):
    return [link["student_id"] for link in parent_link_model.find_by_parent(parent["_id"])]


def _get_report_or_404(report_id, parent):
    # Only reports about the parent's own linked children
    report = report_model.find_by_id(report_id)
    if report is None or report["student_id"] not in _child_ids(parent):
        raise AppError("Report not found.", 404)
    return report


def _send_response(parent, report, prefix):
    status = _email_report(parent, report)
    messages = {
        "sent": f"{prefix} emailed to {parent['email']}.",
        "failed": f"{prefix} saved, but the email could not be sent. Please try again later.",
        "not_configured": f"{prefix} saved. Email is not set up on this server, so nothing was sent.",
    }
    return {"message": messages[status], "email_status": status, "report": Report.to_public(report)}


def list_reports(parent):
    """What the "Progress reports" page shows. This and last half-month are made again first,
    so the parent sees the latest data without sending an email. Older reports stay as saved."""
    ids = _child_ids(parent)
    children = [child for child in (user_model.find_by_id(i) for i in ids) if child]
    today = _local_today()
    periods = {"current": _period_of(today), "previous": _previous_period(today)}
    for child in children:
        for start, end in periods.values():
            _build_report(child, start, end)
    return {
        "periods": {name: {"start": start, "end": end} for name, (start, end) in periods.items()},
        "children": [{"id": str(c["_id"]), "full_name": c["full_name"]} for c in children],
        "reports": [Report.to_public(report) for report in report_model.find_by_students(ids)],
    }


def generate_and_send(data, parent):
    """The "Send Email" button: make the report again, then email it."""
    student = next(
        (user_model.find_by_id(i) for i in _child_ids(parent) if str(i) == data.student_id), None
    )
    if student is None:
        raise AppError("Child not found.", 404)

    today = _local_today()
    start, end = _period_of(today) if data.period == "current" else _previous_period(today)
    return _send_response(parent, _build_report(student, start, end), "Report generated and")


def email_report(report_id, parent):
    return _send_response(parent, _get_report_or_404(report_id, parent), "Report")


def get_pdf(report_id, parent):
    report = _get_report_or_404(report_id, parent)
    return _build_pdf(report), _pdf_name(report)


# ---------- Automatic reports, twice a month ----------

def send_due_reports():
    """Email the report of the last finished period to every linked parent who has not had it.
    Safe to run again and again: each parent gets each period only once."""
    start, end = _previous_period(_local_today())
    sent = 0
    for link in parent_link_model.find_all():
        try:
            # A parent who linked after the period ended starts with the next one
            if _local_date(link["created_at"]) > end:
                continue
            if report_model.was_auto_sent(link["student_id"], start.isoformat(), link["parent_id"]):
                continue
            parent = user_model.find_by_id(link["parent_id"])
            student = user_model.find_by_id(link["student_id"])
            if parent is None or student is None:
                continue

            report = _build_report(student, start, end)
            if not report_model.claim_auto_send(report["_id"], parent["_id"]):
                continue
            if _email_report(parent, report) == "failed":
                report_model.release_auto_send(report["_id"], parent["_id"])
            else:
                sent += 1
        except Exception as error:   # one broken record must not stop the other parents
            print("Could not make a progress report:", error)
    return sent


async def run_auto_reports():
    """Runs while the backend is running: checks at start-up and then every hour."""
    while True:
        try:
            await asyncio.to_thread(send_due_reports)
        except Exception as error:
            print("Automatic progress reports failed:", error)
        await asyncio.sleep(config.REPORT_CHECK_MINUTES * 60)
