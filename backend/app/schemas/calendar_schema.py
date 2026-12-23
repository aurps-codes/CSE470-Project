from datetime import date, datetime
from typing import List, Literal, Optional

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class ScheduleRequest(BaseModel):
    """A teacher plans a weekly class with a student (F18). Times are Bangladesh time."""

    # Remove spaces from the start and end of every text field
    model_config = ConfigDict(str_strip_whitespace=True)

    student_email: EmailStr
    subject: str = Field(min_length=2, max_length=60)          # must be one of the teacher's verified subjects
    first_date: date                                           # the date of the first class
    start_time: str = Field(pattern=r"^([01]\d|2[0-3]):[0-5]\d$")   # "HH:MM", 24-hour clock
    duration_minutes: int = Field(ge=15, le=240)
    weeks: int = Field(default=1, ge=1, le=26)                 # 1 = one class only, 12 = same time for 12 weeks
    skip_holidays: bool = True                                 # leave out weeks that fall on a public holiday
    note: Optional[str] = Field(default=None, max_length=300)


class PlannedClass(BaseModel):
    """One week of a planned schedule, before it is saved."""

    week: int
    local_date: date
    weekday: str
    local_start: str
    local_end: str
    status: Literal["ok", "holiday", "conflict"]               # holiday = this week is left out
    holiday_name: Optional[str] = None                         # also filled when a kept class is on a holiday
    conflict: Optional[str] = None                             # who is already busy at this time


class SchedulePreviewResponse(BaseModel):
    classes: List[PlannedClass]
    ok_count: int
    holiday_count: int
    conflict_count: int
    holiday_source: str                                        # "nager", "saved" or "unavailable"
    can_save: bool


class HolidayItem(BaseModel):
    date: date
    name: str
    local_name: str


class HolidayListResponse(BaseModel):
    country: str
    year: int
    source: str
    holidays: List[HolidayItem]


class ClassSessionResponse(BaseModel):
    id: str
    series_id: str
    teacher_id: str
    teacher_name: str
    student_id: str
    student_name: str
    subject: str
    note: Optional[str] = None
    start_at: datetime                                         # UTC
    end_at: datetime
    local_date: date                                           # Bangladesh date and times
    local_start: str
    local_end: str
    duration_minutes: int
    class_number: int
    series_size: int
    status: str


class CreateScheduleResponse(BaseModel):
    message: str
    series_id: str
    classes: List[ClassSessionResponse]
    skipped_holidays: List[str]                                # e.g. ["2027-02-21 (Language Martyrs' Day)"]


class CalendarResponse(BaseModel):
    """Everything the calendar page needs for the dates it shows."""

    start: date
    end: date
    timezone: str
    classes: List[ClassSessionResponse]
    holidays: List[HolidayItem]
    holiday_country: str
    holiday_source: str