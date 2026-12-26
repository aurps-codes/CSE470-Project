from typing import List

from fastapi import APIRouter, Depends

from app.controllers import review_controller
from app.controllers.dependencies import get_current_user, require_student
from app.schemas.auth_schema import MessageResponse
from app.schemas.review_schema import (
    CreateReviewRequest,
    MyReviewResponse,
    MyTeacherItem,
    ReportReviewRequest,
    TeacherReviewsResponse,
    UpdateReviewRequest,
)

# Students rate teachers - R10 / F10
router = APIRouter(prefix="/api/reviews", tags=["Reviews"])


@router.get("/teachers/{teacher_id}", response_model=TeacherReviewsResponse)
def get_teacher_reviews(teacher_id: str, current_user=Depends(get_current_user)):
    # Anyone who is logged in can read a teacher's rating and (anonymous) reviews
    return review_controller.get_teacher_reviews(teacher_id, current_user)


@router.get("/my-teachers", response_model=List[MyTeacherItem])
def list_my_teachers(student=Depends(require_student)):
    return review_controller.list_my_teachers(student)


@router.post("", response_model=MyReviewResponse, status_code=201)
def create_review(data: CreateReviewRequest, student=Depends(require_student)):
    return review_controller.create_review(data, student)


@router.put("/{review_id}", response_model=MyReviewResponse)
def update_review(review_id: str, data: UpdateReviewRequest, student=Depends(require_student)):
    return review_controller.update_review(review_id, data, student)


@router.delete("/{review_id}", response_model=MessageResponse)
def delete_review(review_id: str, student=Depends(require_student)):
    return review_controller.delete_review(review_id, student)


@router.post("/{review_id}/reports", response_model=MessageResponse, status_code=201)
def report_review(review_id: str, data: ReportReviewRequest, user=Depends(get_current_user)):
    return review_controller.report_review(review_id, data, user)
