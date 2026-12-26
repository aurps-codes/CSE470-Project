from datetime import datetime
from typing import List, Literal

from pydantic import BaseModel


class NotificationResponse(BaseModel):
    id: str
    kind: Literal["session", "payment", "approval"]
    title: str
    message: str
    link: str
    is_read: bool
    created_at: datetime


class NotificationListResponse(BaseModel):
    unread: int
    items: List[NotificationResponse]


class UnreadCountResponse(BaseModel):
    count: int
