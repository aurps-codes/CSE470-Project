from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, ConfigDict, EmailStr

from app.schemas.post_schema import PostResponse


# ----- Shared pieces -----

class PersonSummary(BaseModel):
    # A short, safe view of another user (never the password hash)
    id: str
    full_name: str
    email: str


class LinkParentRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    parent_email: EmailStr


class MatchItem(BaseModel):
    post: PostResponse
    score: Optional[int] = None     # 0-100, None when there is nothing to compare with yet
    reasons: List[str]              # e.g. ["Same subject", "Within budget"]
    is_saved: bool


class ChecklistItem(BaseModel):
    key: str                        # the frontend uses this to choose the link
    label: str
    done: bool


class ActivityItem(BaseModel):
    kind: str                       # post, parent, verification, approved, rejected
    text: str
    at: datetime


class PriceInsight(BaseModel):
    subject: str
    count: int                      # how many posts the numbers are based on
    avg_honorarium: int
    min_honorarium: int
    max_honorarium: int
    my_average: Optional[int] = None


class SubjectCount(BaseModel):
    subject: str
    count: int
    avg_honorarium: int
    is_mine: bool                   # teacher dashboard: the teacher is verified in it


# ----- Student dashboard -----

class StudentStats(BaseModel):
    my_requests: int
    matching_offers: int
    saved_offers: int
    linked_parents: int


class StudentDashboardResponse(BaseModel):
    full_name: str
    member_since: datetime
    stats: StudentStats
    checklist: List[ChecklistItem]
    matches: List[MatchItem]                # best-fitting teacher offers first
    my_recent_requests: List[PostResponse]
    fee_insights: List[PriceInsight]        # what teachers charge for the student's subjects
    saved_posts: List[PostResponse]
    parents: List[PersonSummary]
    activity: List[ActivityItem]


# ----- Teacher dashboard -----

class TeacherStats(BaseModel):
    my_offers: int
    verified_subjects: int
    pending_verifications: int
    matching_requests: int


class VerificationItem(BaseModel):
    id: str
    subject: str
    status: str
    rejection_reason: Optional[str] = None
    created_at: datetime
    reviewed_at: Optional[datetime] = None


class TeacherDashboardResponse(BaseModel):
    full_name: str
    member_since: datetime
    stats: TeacherStats
    checklist: List[ChecklistItem]
    verified_subjects: List[str]
    verifications: List[VerificationItem]
    matches: List[MatchItem]                # best-fitting student requests first
    my_recent_offers: List[PostResponse]
    subject_demand: List[SubjectCount]      # most requested subjects in the last 30 days
    budget_insights: List[PriceInsight]     # what students budget for the teacher's subjects
    saved_posts: List[PostResponse]
    activity: List[ActivityItem]


# ----- Parent dashboard -----

class ChildSummary(BaseModel):
    id: str
    full_name: str
    email: str
    linked_at: datetime
    total_requests: int
    subjects: List[str]
    matching_offers: int
    last_request_at: Optional[datetime] = None
    recent_requests: List[PostResponse]
    top_matches: List[MatchItem]


class ParentStats(BaseModel):
    children: int
    total_requests: int
    matching_offers: int


class ParentDashboardResponse(BaseModel):
    full_name: str
    member_since: datetime
    stats: ParentStats
    children: List[ChildSummary]


# ----- Admin dashboard -----

class AdminStats(BaseModel):
    total_users: int
    students: int
    teachers: int
    parents: int
    admins: int
    requests: int
    offers: int
    pending_verifications: int
    approved_verifications: int
    rejected_verifications: int
    parent_links: int
    open_tickets: int
    in_progress_tickets: int
    resolved_tickets: int


class WeeklyCount(BaseModel):
    start: datetime                 # first moment of the 7-day window
    count: int


class WeeklyPosts(BaseModel):
    start: datetime
    requests: int
    offers: int


class RecentUser(BaseModel):
    id: str
    full_name: str
    email: str
    role: str
    created_at: datetime


class PendingVerification(BaseModel):
    id: str
    subject: str
    teacher_name: str
    files: int
    created_at: datetime


class SupportQueueItem(BaseModel):
    id: str
    subject: str
    category: str
    status: str
    user_name: str
    has_update: bool
    updated_at: datetime


class AdminDashboardResponse(BaseModel):
    full_name: str
    member_since: datetime
    stats: AdminStats
    signups_by_week: List[WeeklyCount]
    posts_by_week: List[WeeklyPosts]
    top_subjects: List[SubjectCount]
    recent_users: List[RecentUser]
    pending_queue: List[PendingVerification]
    support_queue: List[SupportQueueItem]
