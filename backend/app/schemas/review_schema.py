from datetime import datetime
from typing import List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.session_schema import ReliabilityResponse


class UpdateReviewRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    rating: int = Field(ge=1, le=5)                               # 1 to 5 stars
    comment: Optional[str] = Field(default=None, max_length=1000)


class CreateReviewRequest(UpdateReviewRequest):
    teacher_id: str


class ReportReviewRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    reason: Literal["fake", "abusive", "personal_info", "wrong_teacher", "other"]
    details: Optional[str] = Field(default=None, max_length=500)


class PublicReviewResponse(BaseModel):
    """A review as everyone sees it. It has no student id, name or exact date on purpose."""

    id: str                                                       # random id
    rating: int
    comment: Optional[str] = None
    month: str                                                    # e.g. "December 2026"
    my_report: Optional[str] = None                               # the viewer's own report: open or rejected


class MyReviewResponse(BaseModel):
    """A review as the student who wrote it sees it."""

    id: str
    rating: int
    comment: Optional[str] = None
    month: str
    created_at: datetime
    updated_at: Optional[datetime] = None
    is_hidden: bool                                               # the admin removed it
    hidden_reason: Optional[str] = None


class StarCount(BaseModel):
    stars: int            # 5, 4, 3, 2, 1
    count: int


class TeacherReviewsResponse(BaseModel):
    """A teacher's public profile with all reviews (the tutor profile page)."""

    teacher_id: str
    teacher_name: str
    verified_subjects: List[str]
    average_rating: Optional[float] = None                        # None until the first review
    review_count: int
    star_counts: List[StarCount]
    reviews: List[PublicReviewResponse]                           # without the viewer's own review
    my_review: Optional[MyReviewResponse] = None                  # the logged-in student's own review
    can_review: bool                                              # True when the student may write one
    review_rule: Optional[str] = None                             # why the student cannot review (yet)
    easy_to_guess: bool                                           # the teacher has very few students
    reliability: ReliabilityResponse                              # F16: does the teacher keep to the schedule?


class MyTeacherItem(BaseModel):
    """A teacher the student has had classes with."""

    teacher_id: str
    teacher_name: str
    subjects: List[str]
    classes_taken: int
    average_rating: Optional[float] = None
    review_count: int
    my_review: Optional[MyReviewResponse] = None
    can_review: bool
