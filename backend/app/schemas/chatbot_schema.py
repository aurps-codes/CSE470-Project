from datetime import datetime
from typing import List

from pydantic import BaseModel, ConfigDict, Field


class ChatRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    message: str = Field(min_length=1, max_length=500)


class ChatMessageResponse(BaseModel):
    id: str
    question: str
    reply: str
    timestamp: datetime


ChatHistoryResponse = List[ChatMessageResponse]
