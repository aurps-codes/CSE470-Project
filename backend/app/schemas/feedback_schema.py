from datetime import datetime
from typing import List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.review_schema import StarCount
from app.schemas.session_schema import ReliabilityResponse

FeedbackView = Literal["needs_check", "negative", "hidden", "all"]


class FeedbackCounts(BaseModel):
    all: int
    needs_check: int
    negative: int          # 1 or 2 stars
    hidden: int


class TeacherFeedbackRow(BaseModel):
    teacher_id: str
    teacher_name: str
    average_rating: Optional[float] = None
    review_count: int
    negative_count: int
    needs_check_count: int
    hidden_count: int
    low_average: bool
    reliability: ReliabilityResponse


class FeedbackSummaryResponse(BaseModel):
    average_rating: Optional[float] = None
    star_counts: List[StarCount]
    counts: FeedbackCounts
    teachers: List[TeacherFeedbackRow]


class ReportItem(BaseModel):
    reporter_name: str
    reporter_role: str
    reason: str
    details: Optional[str] = None
    status: Literal["open", "accepted", "rejected"]
    created_at: datetime


class OldVersion(BaseModel):
    rating: int
    comment: Optional[str] = None
    replaced_at: datetime


class AdminReviewResponse(BaseModel):
    """A review as only the admin sees it, with the student's name."""

    id: str
    student_name: str
    teacher_id: str
    teacher_name: str
    rating: int
    comment: Optional[str] = None
    created_at: datetime
    updated_at: Optional[datetime] = None
    history: List[OldVersion]                  # versions before the student edited it
    flags: List[str]                           # automatic warnings, as text
    reports: List[ReportItem]
    needs_check: bool
    is_hidden: bool
    hidden_reason: Optional[str] = None
    checked_at: Optional[datetime] = None


class DecisionRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    action: Literal["keep", "hide"]
    reason: Optional[str] = Field(default=None, max_length=300)   # needed for "hide"
    seen_updated_at: Optional[datetime] = None                    # the version the admin was looking at
