from fastapi import APIRouter, Depends

from app.controllers import room_controller
from app.controllers.dependencies import require_student_or_teacher
from app.schemas.classroom_schema import RoomResponse

# Video room with screen sharing and in-room chat (Jitsi) - R9 / F9
router = APIRouter(prefix="/api/rooms", tags=["Video rooms"])


@router.post("/{class_id}/join", response_model=RoomResponse)
def join_room(class_id: str, current_user=Depends(require_student_or_teacher)):
    return room_controller.join_room(current_user, class_id)
