from fastapi import APIRouter, Depends

from app.controllers import attendance_controller
from app.controllers.dependencies import get_current_user, require_student_or_teacher
from app.schemas.classroom_schema import AttendanceItem, AttendanceListResponse

# Check-in and check-out by teacher and student - R20 / F20
router = APIRouter(prefix="/api/attendance", tags=["Attendance"])


@router.get("", response_model=AttendanceListResponse)
def list_attendance(current_user=Depends(get_current_user)):
    return attendance_controller.get_list(current_user)


@router.get("/{class_id}", response_model=AttendanceItem)
def class_attendance(class_id: str, current_user=Depends(get_current_user)):
    return attendance_controller.get_one(current_user, class_id)


@router.post("/{class_id}/check-in", response_model=AttendanceItem)
def check_in(class_id: str, current_user=Depends(require_student_or_teacher)):
    return attendance_controller.check_in(current_user, class_id)


@router.post("/{class_id}/check-out", response_model=AttendanceItem)
def check_out(class_id: str, current_user=Depends(require_student_or_teacher)):
    return attendance_controller.check_out(current_user, class_id)
