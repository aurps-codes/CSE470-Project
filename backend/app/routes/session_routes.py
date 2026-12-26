from fastapi import APIRouter, BackgroundTasks, Depends

from app.controllers import session_controller
from app.controllers.dependencies import require_student_or_teacher
from app.schemas.session_schema import (
    AnswerRequest,
    CancelClassRequest,
    RescheduleRequest,
    SessionChangeResponse,
    SessionOptionsResponse,
    SessionOverviewResponse,
)

# Cancel or reschedule a class, with notice rules - R16 / F16
# ("session" = a class session; the login sessions are in auth_routes)
router = APIRouter(prefix="/api/sessions", tags=["Class changes"])


@router.get("/overview", response_model=SessionOverviewResponse)
def get_overview(user=Depends(require_student_or_teacher)):
    return session_controller.get_overview(user)


@router.get("/{class_id}/options", response_model=SessionOptionsResponse)
def get_options(class_id: str, user=Depends(require_student_or_teacher)):
    return session_controller.get_options(class_id, user)


@router.post("/{class_id}/cancel", response_model=SessionChangeResponse)
def cancel_class(
    class_id: str,
    data: CancelClassRequest,
    background_tasks: BackgroundTasks,
    user=Depends(require_student_or_teacher),
):
    return session_controller.cancel_class(class_id, data, user, background_tasks)


@router.post("/{class_id}/reschedule", response_model=SessionChangeResponse, status_code=201)
def request_reschedule(
    class_id: str,
    data: RescheduleRequest,
    background_tasks: BackgroundTasks,
    user=Depends(require_student_or_teacher),
):
    return session_controller.request_reschedule(class_id, data, user, background_tasks)


@router.post("/{class_id}/reschedule/answer", response_model=SessionChangeResponse)
def answer_request(
    class_id: str,
    data: AnswerRequest,
    background_tasks: BackgroundTasks,
    user=Depends(require_student_or_teacher),
):
    return session_controller.answer_request(class_id, data, user, background_tasks)


@router.delete("/{class_id}/reschedule", response_model=SessionChangeResponse)
def withdraw_request(class_id: str, user=Depends(require_student_or_teacher)):
    return session_controller.withdraw_request(class_id, user)
