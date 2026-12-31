from datetime import date, datetime
from typing import List, Literal, Optional

from pydantic import BaseModel


class GenerateReportRequest(BaseModel):
    student_id: str
    period: Literal["current", "previous"] = "current"   # this half-month, or the one before


class ReportSummary(BaseModel):
    classes_total: int
    classes_attended: int
    classes_missed: int
    classes_upcoming: int
    attendance_percent: Optional[int] = None             # None when no class has been held yet
    hours_attended: float
    subjects: List[str]
    homework_total: int
    homework_submitted: int
    homework_late: int
    homework_missing: int
    homework_marked: int
    average_score_percent: Optional[int] = None          # None when nothing is marked yet


class ReportClass(BaseModel):
    date: date
    start: str                                           # "HH:MM", Bangladesh time
    end: str
    subject: str
    teacher_name: str
    attendance: str                                      # "Attended", "Missed" or "Upcoming"
    note: Optional[str] = None


class ReportHomework(BaseModel):
    title: str
    teacher_name: str
    due_date: date
    status: str                                          # "Marked", "Submitted", "Not submitted" or "Pending"
    is_late: bool
    score: Optional[float] = None
    max_score: float
    feedback: Optional[str] = None


class ReportResponse(BaseModel):
    id: str
    student_id: str
    student_name: str
    period_start: date
    period_end: date
    summary: ReportSummary
    classes: List[ReportClass]
    homework: List[ReportHomework]
    generated_at: datetime


class ReportChild(BaseModel):
    id: str
    full_name: str


class ReportPeriod(BaseModel):
    start: date
    end: date


class ReportPeriods(BaseModel):
    current: ReportPeriod
    previous: ReportPeriod


class ReportListResponse(BaseModel):
    periods: ReportPeriods                               # the two periods that can be generated now
    children: List[ReportChild]
    reports: List[ReportResponse]


class SendReportResponse(BaseModel):
    message: str
    email_status: Literal["sent", "failed", "not_configured"]
    report: ReportResponse
