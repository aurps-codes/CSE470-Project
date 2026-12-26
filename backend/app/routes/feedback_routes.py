from typing import List, Optional

from fastapi import APIRouter, Depends

from app.controllers import feedback_controller
from app.controllers.dependencies import require_admin
from app.schemas.feedback_schema import (
    AdminReviewResponse,
    DecisionRequest,
    FeedbackSummaryResponse,
    FeedbackView,
)

# The admin monitors feedback quality - R14 / F14
router = APIRouter(prefix="/api/admin/feedback", tags=["Admin feedback"])


@router.get("/summary", response_model=FeedbackSummaryResponse)
def get_summary(admin=Depends(require_admin)):
    return feedback_controller.get_summary()


@router.get("/reviews", response_model=List[AdminReviewResponse])
def list_reviews(view: FeedbackView = "needs_check", teacher_id: Optional[str] = None, admin=Depends(require_admin)):
    return feedback_controller.list_reviews(view, teacher_id)


@router.post("/reviews/{review_id}/decision", response_model=AdminReviewResponse)
def decide(review_id: str, data: DecisionRequest, admin=Depends(require_admin)):
    return feedback_controller.decide(review_id, data)
