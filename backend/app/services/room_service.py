"""Video room of a class (R9 / F9). The call itself (video, screen sharing and in-room
chat) is provided by Jitsi, the third-party API of this feature. Our backend decides
who may join, and when."""

from app import config
from app.exceptions import AppError
from app.models import class_room as room_model
from app.services import attendance_service


def join_room(user, class_id):
    lesson = attendance_service.find_lesson(class_id, user)
    state = attendance_service.get_one(user, class_id)
    if not state["can_join"]:
        raise AppError(
            f"The room is open from {config.CLASS_JOIN_EARLY_MINUTES} minutes before the class "
            f"until {config.CLASS_JOIN_LATE_MINUTES} minutes after it.",
            400,
        )
    room = room_model.find_or_create(lesson["_id"])
    return {"domain": config.JITSI_DOMAIN, "room_name": room["room_name"], "display_name": user["full_name"]}
