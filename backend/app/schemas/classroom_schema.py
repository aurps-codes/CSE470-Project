from datetime import datetime
from typing import List, Literal, Optional

from pydantic import BaseModel

from app.schemas.calendar_schema import ClassSessionResponse

AttendanceStatus = Literal["upcoming", "open", "completed", "incomplete", "missed"]


class AttendanceItem(BaseModel):
    """One class with its check-in / check-out times and what the viewer may do now."""

    lesson: ClassSessionResponse
    status: AttendanceStatus
    teacher_check_in: Optional[datetime] = None
    teacher_check_out: Optional[datetime] = None
    student_check_in: Optional[datetime] = None
    student_check_out: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    can_join: bool
    can_check_in: bool
    can_check_out: bool
    join_opens_at: datetime
    check_out_opens_at: datetime


class AttendanceSummary(BaseModel):
    completed: int
    incomplete: int
    missed: int
    upcoming: int


class AttendanceListResponse(BaseModel):
    summary: AttendanceSummary
    classes: List[AttendanceItem]


class RoomResponse(BaseModel):
    domain: str           # Jitsi server
    room_name: str
    display_name: str     # shown to the other person in the call
