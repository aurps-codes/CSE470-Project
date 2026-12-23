from datetime import datetime
from typing import List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field

TicketCategory = Literal["website", "account", "payment", "class", "tutor", "other"]
TicketStatus = Literal["open", "in_progress", "resolved"]


class CreateTicketForm(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    category: TicketCategory
    subject: str = Field(min_length=5, max_length=120)
    description: str = Field(min_length=10, max_length=3000)


class ReplyRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    message: str = Field(min_length=1, max_length=2000)
    status: Optional[TicketStatus] = None


class UpdateStatusRequest(BaseModel):
    status: TicketStatus


class FileInfo(BaseModel):
    stored_name: str
    original_name: str


class TicketEntryResponse(BaseModel):
    id: str
    kind: Literal["reply", "status"]
    author_name: str
    author_role: str
    message: Optional[str] = None
    status: Optional[TicketStatus] = None
    created_at: datetime


class TicketSummaryResponse(BaseModel):
    id: str
    category: TicketCategory
    subject: str
    status: TicketStatus
    user_name: str
    user_role: str
    reply_count: int
    has_update: bool
    created_at: datetime
    updated_at: datetime


class TicketResponse(TicketSummaryResponse):
    user_email: Optional[str] = None
    description: str
    files: List[FileInfo]
    resolved_at: Optional[datetime] = None
    entries: List[TicketEntryResponse]


class TicketCounts(BaseModel):
    open: int
    in_progress: int
    resolved: int


class AdminTicketListResponse(BaseModel):
    counts: TicketCounts
    tickets: List[TicketSummaryResponse]


class UnreadCountResponse(BaseModel):
    count: int
