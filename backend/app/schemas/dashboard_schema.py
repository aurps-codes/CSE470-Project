from typing import List

from pydantic import BaseModel, ConfigDict, EmailStr

from app.schemas.post_schema import PostResponse


class PersonSummary(BaseModel):
    # A short, safe view of another user (shown on a dashboard)
    id: str
    full_name: str
    email: str


class LinkParentRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    parent_email: EmailStr


# ----- Student dashboard -----

class StudentStats(BaseModel):
    my_requests: int
    linked_parents: int


class StudentDashboardResponse(BaseModel):
    full_name: str
    stats: StudentStats
    my_recent_requests: List[PostResponse]
    matching_offers: List[PostResponse]     # teacher offers for the subjects the student asked for
    parents: List[PersonSummary]


# ----- Teacher dashboard -----

class TeacherStats(BaseModel):
    my_offers: int
    verified_subjects: int
    pending_verifications: int
    rejected_verifications: int


class TeacherDashboardResponse(BaseModel):
    full_name: str
    stats: TeacherStats
    verified_subjects: List[str]
    my_recent_offers: List[PostResponse]
    matching_requests: List[PostResponse]   # student requests for the teacher's verified subjects


# ----- Parent dashboard -----

class ChildSummary(BaseModel):
    id: str
    full_name: str
    email: str
    total_requests: int
    recent_requests: List[PostResponse]


class ParentDashboardResponse(BaseModel):
    full_name: str
    children: List[ChildSummary]
