from fastapi import APIRouter, Depends

from app.controllers import dashboard_controller
from app.controllers.dependencies import require_parent, require_student, require_teacher
from app.schemas.auth_schema import MessageResponse
from app.schemas.dashboard_schema import (
    LinkParentRequest,
    ParentDashboardResponse,
    StudentDashboardResponse,
    TeacherDashboardResponse,
)

router = APIRouter(prefix="/api/dashboard", tags=["Dashboards"])


# Each dashboard can only be opened by its own role (checked by the require_* dependency)

@router.get("/student", response_model=StudentDashboardResponse)
def student_dashboard(current_user=Depends(require_student)):
    return dashboard_controller.get_student_dashboard(current_user)


@router.post("/student/parents", response_model=MessageResponse, status_code=201)
def link_parent(data: LinkParentRequest, current_user=Depends(require_student)):
    return dashboard_controller.link_parent(current_user, data)


@router.delete("/student/parents/{parent_id}", response_model=MessageResponse)
def unlink_parent(parent_id: str, current_user=Depends(require_student)):
    return dashboard_controller.unlink_parent(current_user, parent_id)


@router.get("/teacher", response_model=TeacherDashboardResponse)
def teacher_dashboard(current_user=Depends(require_teacher)):
    return dashboard_controller.get_teacher_dashboard(current_user)


@router.get("/parent", response_model=ParentDashboardResponse)
def parent_dashboard(current_user=Depends(require_parent)):
    return dashboard_controller.get_parent_dashboard(current_user)
