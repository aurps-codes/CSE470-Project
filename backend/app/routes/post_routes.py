from typing import List, Literal, Optional

from fastapi import APIRouter, Depends, Query

from app.controllers import post_controller
from app.controllers.dependencies import (
    get_current_user,
    require_student,
    require_student_or_teacher,
    require_teacher,
)
from app.schemas.auth_schema import MessageResponse
from app.schemas.post_schema import CreatePostRequest, PostOptionsResponse, PostResponse

router = APIRouter(prefix="/api/posts", tags=["Posts"])


# Fixed paths ("/options", "/mine", "/matched") must come before "/{post_id}",
# otherwise FastAPI would treat the word "mine" as a post id.

@router.get("/options", response_model=PostOptionsResponse)
def get_options(current_user=Depends(get_current_user)):
    return post_controller.get_options()


@router.get("/mine", response_model=List[PostResponse])
def list_my_posts(current_user=Depends(get_current_user)):
    return post_controller.list_my_posts(current_user)


# Matched tuitions (F6): only those where the user is one of the two people
@router.get("/matched", response_model=List[PostResponse])
def list_matched_posts(current_user=Depends(require_student_or_teacher)):
    return post_controller.list_matched_posts(current_user)


@router.post("", response_model=PostResponse, status_code=201)
def create_post(data: CreatePostRequest, current_user=Depends(get_current_user)):
    return post_controller.create_post(data, current_user)


@router.get("", response_model=List[PostResponse])
def list_posts(
    post_type: Optional[Literal["student", "teacher"]] = None,   # leave empty to get both
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=50),
    subject: Optional[str] = Query(default=None, max_length=60),   # part of the subject name
    min_amount: Optional[int] = Query(default=None, ge=0),         # teacher's fee or student's budget
    max_amount: Optional[int] = Query(default=None, ge=0),
    involved: bool = False,                                        # only open posts I applied to / answered
    current_user=Depends(get_current_user),
):
    return post_controller.list_posts(
        current_user, post_type, skip, limit, subject, min_amount, max_amount, involved
    )


@router.get("/{post_id}", response_model=PostResponse)
def get_post(post_id: str, current_user=Depends(get_current_user)):
    return post_controller.get_post(post_id, current_user)


# Matching (F6)
@router.post("/{post_id}/apply", response_model=PostResponse)
def apply_to_offer(post_id: str, student=Depends(require_student)):
    return post_controller.apply_to_offer(post_id, student)


@router.post("/{post_id}/accept", response_model=PostResponse)
def accept_post(post_id: str, teacher=Depends(require_teacher)):
    return post_controller.accept_post(post_id, teacher)


@router.post("/{post_id}/decline", response_model=PostResponse)
def decline_post(post_id: str, teacher=Depends(require_teacher)):
    return post_controller.decline_post(post_id, teacher)


@router.delete("/{post_id}", response_model=MessageResponse)
def delete_post(post_id: str, current_user=Depends(get_current_user)):
    return post_controller.delete_post(post_id, current_user)
