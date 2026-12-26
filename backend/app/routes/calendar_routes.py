from datetime import date
from typing import Optional

from fastapi import APIRouter, BackgroundTasks, Depends, Query
from fastapi.responses import Response

from app.controllers import calendar_controller
from app.controllers.dependencies import get_current_user, require_student, require_teacher
from app.schemas.auth_schema import MessageResponse
from app.schemas.calendar_schema import (
    AnswerScheduleRequest,
    CalendarResponse,
    CreateScheduleResponse,
    HolidayListResponse,
    SchedulePreviewResponse,
    ScheduleRequest,
)

# Conflict-free scheduling with public holidays from NagerAPI - R18 / F18
router = APIRouter(prefix="/api/calendar", tags=["Calendar"])


@router.get("", response_model=CalendarResponse)
def get_calendar(
    start: Optional[date] = Query(default=None, description="First Bangladesh date, e.g. 2027-01-01"),
    end: Optional[date] = Query(default=None, description="Last Bangladesh date (included)"),
    current_user=Depends(get_current_user),
):
    return calendar_controller.get_calendar(current_user, start, end)


@router.post("/schedules/check", response_model=SchedulePreviewResponse)
def check_schedule(data: ScheduleRequest, teacher=Depends(require_teacher)):
    return calendar_controller.preview_schedule(data, teacher)


@router.post("/schedules", response_model=CreateScheduleResponse, status_code=201)
def create_schedule(data: ScheduleRequest, background_tasks: BackgroundTasks, teacher=Depends(require_teacher)):
    # The classes are "pending" until the student accepts them
    return calendar_controller.create_schedule(data, teacher, background_tasks)


@router.post("/schedules/{series_id}/answer", response_model=MessageResponse)
def answer_schedule(
    series_id: str,
    data: AnswerScheduleRequest,
    background_tasks: BackgroundTasks,
    student=Depends(require_student),
):
    return calendar_controller.answer_schedule(series_id, data, student, background_tasks)


@router.delete("/schedules/{series_id}", response_model=MessageResponse)
def delete_schedule(series_id: str, teacher=Depends(require_teacher)):
    return calendar_controller.delete_schedule(series_id, teacher)


@router.get("/holidays", response_model=HolidayListResponse)
def get_holidays(year: int = Query(ge=2000, le=2100), current_user=Depends(get_current_user)):
    return calendar_controller.get_holidays(year)


@router.get("/export.ics")
def export_ics(current_user=Depends(get_current_user)):
    # A calendar file that Google Calendar, Outlook or a phone can import
    content = calendar_controller.export_ics(current_user)
    return Response(
        content=content,
        media_type="text/calendar",
        headers={"Content-Disposition": 'attachment; filename="tutornest-classes.ics"'},
    )