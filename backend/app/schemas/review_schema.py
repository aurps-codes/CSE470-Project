from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, ConfigDict, Field


class CreateReviewRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    teacher_id: str
    rating: int = Field(ge=1, le=5)                               # 1 to 5 stars
    comment: Optional[str] = Field(default=None, max_length=1000)


class UpdateReviewRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    rating: int = Field(ge=1, le=5)
    comment: Optional[str] = Field(default=None, max_length=1000)


class ReviewResponse(BaseModel):
    id: str
    student_id: str
    student_name: str
    teacher_id: str
    rating: int
    comment: Optional[str] = None
    created_at: datetime
    updated_at: Optional[datetime] = None
    is_mine: bool = False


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
    reviews: List[ReviewResponse]
    my_review: Optional[ReviewResponse] = None                    # the logged-in student's own review
    can_review: bool                                              # True when the student may write one
    review_rule: Optional[str] = None                             # why the student cannot review (yet)


class MyTeacherItem(BaseModel):
    """A teacher the student has had classes with."""

    teacher_id: str
    teacher_name: str
    subjects: List[str]
    classes_taken: int
    average_rating: Optional[float] = None
    review_count: int
    my_review: Optional[ReviewResponse] = None