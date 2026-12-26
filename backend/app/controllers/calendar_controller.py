from app import config
from app.models.class_session import ClassSession
from app.services import calendar_service, holiday_service


def preview_schedule(data, teacher):
    # Shows every planned week with "ok", "holiday" or "conflict". Nothing is saved.
    return calendar_service.preview_schedule(data, teacher)


def create_schedule(data, teacher, background_tasks):
    series_id, classes, skipped = calendar_service.create_schedule(data, teacher, background_tasks)
    message = f"Request for {len(classes)} class{'es' if len(classes) != 1 else ''} sent to {classes[0]['student_name']}."
    if skipped:
        message += f" {len(skipped)} public holiday{'s' if len(skipped) != 1 else ''} left out."
    return {
        "message": message,
        "series_id": str(series_id),
        "classes": [ClassSession.to_public(item) for item in classes],
        "skipped_holidays": skipped,
    }


def get_calendar(user, start, end):
    data = calendar_service.get_calendar(user, start, end)
    data["classes"] = [ClassSession.to_public(item) for item in data["classes"]]
    return data


def delete_schedule(series_id, teacher):
    removed = calendar_service.delete_schedule(series_id, teacher)
    return {"message": f"Removed ({removed} class{'es' if removed != 1 else ''})."}


def answer_schedule(series_id, data, student, background_tasks):
    count = calendar_service.answer_schedule(series_id, data.accept, data.reason or None, student, background_tasks)
    classes = f"{count} class{'es' if count != 1 else ''}"
    return {"message": f"{classes} added to your calendar." if data.accept else f"You declined {classes}."}


def get_holidays(year):
    holidays, source = holiday_service.get_holidays(year)
    return {"country": config.HOLIDAY_COUNTRY.upper(), "year": year, "source": source, "holidays": holidays}


def export_ics(user):
    return calendar_service.export_ics(user)