from datetime import date, datetime
from typing import List, Optional

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class FileInfo(BaseModel):
    stored_name: str
    original_name: str


class CreateHomeworkRequest(BaseModel):
    # Remove spaces from the start and end of every text field
    model_config = ConfigDict(str_strip_whitespace=True)

    student_email: EmailStr                              # the teacher gives the student's email
    title: str = Field(min_length=3, max_length=100)
    description: str = Field(min_length=3, max_length=2000)
    due_date: date
    max_score: int = Field(default=100, ge=1, le=1000)


class SubmitHomeworkRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    # Can be empty when the student attaches files instead (the controller rejects "no text and no file")
    answer: str = Field(default="", max_length=5000)


class MarkHomeworkRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    score: float = Field(ge=0, le=1000)                  # also checked against the homework's max_score
    feedback: Optional[str] = Field(default=None, max_length=1000)


class SubmissionResponse(BaseModel):
    id: str
    answer: str
    files: List[FileInfo] = []
    is_late: bool
    submitted_at: datetime
    score: Optional[float] = None                        # None until the teacher marks it
    feedback: Optional[str] = None
    marked_at: Optional[datetime] = None


class HomeworkResponse(BaseModel):
    id: str
    teacher_id: str
    teacher_name: str
    student_id: str
    student_name: str
    title: str
    description: str
    due_date: date
    max_score: int
    files: List[FileInfo] = []
    created_at: datetime
    submission: Optional[SubmissionResponse] = None      # None until the student submits


HomeworkListResponse = List[HomeworkResponse]
