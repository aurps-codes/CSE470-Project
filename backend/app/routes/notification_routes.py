from fastapi import APIRouter, Depends

from app.controllers import notification_controller
from app.controllers.dependencies import get_current_user
from app.schemas.notification_schema import NotificationListResponse, UnreadCountResponse

# Notification center: reminders for classes, payments and approvals - R19 / F19
router = APIRouter(prefix="/api/notifications", tags=["Notifications"])


@router.get("", response_model=NotificationListResponse)
def list_notifications(current_user=Depends(get_current_user)):
    return notification_controller.get_list(current_user)


@router.get("/unread-count", response_model=UnreadCountResponse)
def unread_count(current_user=Depends(get_current_user)):
    return notification_controller.get_unread_count(current_user)


@router.post("/read-all", response_model=UnreadCountResponse)
def mark_all_read(current_user=Depends(get_current_user)):
    return notification_controller.mark_all_read(current_user)


@router.post("/{notification_id}/read", response_model=UnreadCountResponse)
def mark_read(notification_id: str, current_user=Depends(get_current_user)):
    return notification_controller.mark_read(current_user, notification_id)
