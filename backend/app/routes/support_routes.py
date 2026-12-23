from typing import Annotated, List, Optional

from fastapi import APIRouter, BackgroundTasks, Depends, File, Form, UploadFile
from fastapi.responses import FileResponse

from app.controllers import support_controller
from app.controllers.dependencies import get_current_user, require_admin, require_support_user
from app.schemas.support_schema import (
    AdminTicketListResponse,
    CreateTicketForm,
    ReplyRequest,
    TicketCategory,
    TicketResponse,
    TicketStatus,
    TicketSummaryResponse,
    UnreadCountResponse,
    UpdateStatusRequest,
)

router = APIRouter(prefix="/api/support", tags=["Support"])


@router.post("/tickets", response_model=TicketResponse, status_code=201)
def create_ticket(
    data: Annotated[CreateTicketForm, Form()],
    files: List[UploadFile] = File(default=[]),
    user=Depends(require_support_user),
):
    return support_controller.create_ticket(user, data, files)


@router.get("/tickets/mine", response_model=List[TicketSummaryResponse])
def list_my_tickets(user=Depends(require_support_user)):
    return support_controller.list_my_tickets(user)


@router.get("/tickets/unread-count", response_model=UnreadCountResponse)
def get_unread_count(user=Depends(get_current_user)):
    return support_controller.get_unread_count(user)


@router.get("/tickets", response_model=AdminTicketListResponse)
def list_tickets_for_admin(
    status: Optional[TicketStatus] = None,
    category: Optional[TicketCategory] = None,
    search: Optional[str] = None,
    admin=Depends(require_admin),
):
    return support_controller.list_tickets_for_admin(status, category, search)


@router.get("/tickets/{ticket_id}", response_model=TicketResponse)
def get_ticket(ticket_id: str, user=Depends(get_current_user)):
    return support_controller.get_ticket(ticket_id, user)


@router.post("/tickets/{ticket_id}/replies", response_model=TicketResponse)
def add_reply(
    ticket_id: str,
    data: ReplyRequest,
    background_tasks: BackgroundTasks,
    user=Depends(get_current_user),
):
    return support_controller.add_reply(ticket_id, data, user, background_tasks)


@router.patch("/tickets/{ticket_id}/status", response_model=TicketResponse)
def update_status(
    ticket_id: str,
    data: UpdateStatusRequest,
    background_tasks: BackgroundTasks,
    user=Depends(get_current_user),
):
    return support_controller.update_status(ticket_id, data, user, background_tasks)


@router.get("/tickets/{ticket_id}/files/{stored_name}")
def download_file(ticket_id: str, stored_name: str, user=Depends(get_current_user)):
    path, original_name = support_controller.get_file(ticket_id, stored_name, user)
    return FileResponse(path, filename=original_name)
