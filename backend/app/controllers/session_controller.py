from app.models.class_session import ClassSession
from app.services import session_service


def get_overview(user):
    data = session_service.get_overview(user)
    data["requests"] = [ClassSession.to_public(lesson) for lesson in data["requests"]]
    return data


def get_options(class_id, user):
    data = session_service.get_options(class_id, user)
    data["lesson"] = ClassSession.to_public(data["lesson"])
    return data


def cancel_class(class_id, data, user, background_tasks):
    lesson, late = session_service.cancel_class(class_id, data.reason, user, background_tasks)
    message = "Class cancelled."
    if late:
        message += " It was a late cancellation, so your reliability score went down."
    return {"message": message, "lesson": ClassSession.to_public(lesson)}


def request_reschedule(class_id, data, user, background_tasks):
    lesson = session_service.request_reschedule(class_id, data, user, background_tasks)
    other_name = lesson["student_name"] if user["role"] == "teacher" else lesson["teacher_name"]
    return {
        "message": f"Request sent. The class keeps its old time until {other_name} accepts.",
        "lesson": ClassSession.to_public(lesson),
    }


def answer_request(class_id, data, user, background_tasks):
    lesson, message = session_service.answer_request(class_id, data.accept, user, background_tasks)
    return {"message": message, "lesson": ClassSession.to_public(lesson)}


def withdraw_request(class_id, user):
    lesson = session_service.withdraw_request(class_id, user)
    return {"message": "Request taken back.", "lesson": ClassSession.to_public(lesson)}
