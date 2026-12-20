from typing import List

from fastapi import APIRouter, Depends

from app.controllers import chatbot_controller
from app.controllers.dependencies import require_chat_user
from app.schemas.auth_schema import MessageResponse
from app.schemas.chatbot_schema import ChatMessageResponse, ChatRequest

router = APIRouter(prefix="/api/chatbot", tags=["Chatbot"])


@router.post("/message", response_model=ChatMessageResponse)
def send_message(data: ChatRequest, current_user=Depends(require_chat_user)):
    return chatbot_controller.send_message(data, current_user)


@router.get("/history", response_model=List[ChatMessageResponse])
def get_history(current_user=Depends(require_chat_user)):
    return chatbot_controller.get_history(current_user)


@router.delete("/history", response_model=MessageResponse)
def clear_history(current_user=Depends(require_chat_user)):
    return chatbot_controller.clear_history(current_user)
