from datetime import date, datetime
from typing import List, Optional

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.calendar_schema import ClassSessionResponse, ScheduleRequestItem


class CancelClassRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    reason: str = Field(min_length=5, max_length=300)              # the other person will see it


class RescheduleRequest(BaseModel):
    """Ask to move a class. Date and time are Bangladesh time; the length stays the same."""

    model_config = ConfigDict(str_strip_whitespace=True)

    new_date: date
    new_time: str = Field(pattern=r"^([01]\d|2[0-3]):[0-5]\d$")   # "HH:MM", 24-hour clock
    reason: str = Field(min_length=5, max_length=300)


class AnswerRequest(BaseModel):
    accept: bool                                                   # True = accept, False = decline


class ReliabilityResponse(BaseModel):
    score: int                                                     # 0 to 100
    label: str                                                     # Excellent, Good, Fair or Low
    late_cancellations: int
    no_shows: int
    days: int                                                      # how many days back are counted


class SessionOptionsResponse(BaseModel):
    """Everything the "Cancel or reschedule" page needs."""

    lesson: ClassSessionResponse
    notice_hours: int
    deadline: datetime                                             # last moment for a free change (UTC)
    can_cancel: bool
    why_not_cancel: Optional[str] = None
    is_late: bool                                                  # cancelling now would cost points
    penalty: int
    why_not_reschedule: Optional[str] = None                       # None = the class can be moved
    reliability: ReliabilityResponse


class SessionOverviewResponse(BaseModel):
    reliability: ReliabilityResponse
    notice_hours: int
    requests: List[ClassSessionResponse]                           # classes with a waiting request
    schedule_requests: List[ScheduleRequestItem]                   # schedules the student has not accepted


class SessionChangeResponse(BaseModel):
    message: str
    lesson: ClassSessionResponse
