from typing import List

from fastapi import APIRouter, Depends, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse
from pydantic import ValidationError
from starlette.concurrency import run_in_threadpool

from app.controllers import homework_controller
from app.controllers.dependencies import get_current_user, require_student, require_teacher
from app.schemas.auth_schema import MessageResponse
from app.schemas.homework_schema import (
    CreateHomeworkRequest,
    HomeworkResponse,
    MarkHomeworkRequest,
    SubmitHomeworkRequest,
)

router = APIRouter(prefix="/api/homework", tags=["Homework"])


async def read_body(request, schema):
    """Read the request body as JSON (text only) or as multipart form data (text and files).
    Returns (data, files): `data` is checked with `schema`, `files` is a list of uploads."""
    if request.headers.get("content-type", "").startswith("application/json"):
        values, files = await request.json(), []
        if not isinstance(values, dict):
            values = {}
    else:
        form = await request.form()
        files = form.getlist("files")
        values = {key: value for key, value in form.items() if key != "files"}

    try:
        return schema(**values), files
    except ValidationError as error:
        # Same 422 answer FastAPI gives for a normal JSON body, so the frontend shows the same message
        errors = error.errors(include_url=False, include_context=False, include_input=False)
        for item in errors:
            item["loc"] = ("body",) + tuple(item["loc"])
        raise RequestValidationError(errors)


# The create and submit routes accept JSON or multipart. Reading the body is async,
# the rest (database work) runs in a thread, like the other routes.

@router.post("", response_model=HomeworkResponse, status_code=201)
async def create_homework(request: Request, teacher=Depends(require_teacher)):
    data, files = await read_body(request, CreateHomeworkRequest)
    return await run_in_threadpool(homework_controller.create_homework, data, teacher, files)


@router.get("", response_model=List[HomeworkResponse])
def list_homework(current_user=Depends(get_current_user)):
    return homework_controller.list_homework(current_user)


@router.get("/{homework_id}", response_model=HomeworkResponse)
def get_homework(homework_id: str, current_user=Depends(get_current_user)):
    return homework_controller.get_homework(homework_id, current_user)


@router.post("/{homework_id}/submit", response_model=HomeworkResponse)
async def submit_homework(homework_id: str, request: Request, student=Depends(require_student)):
    data, files = await read_body(request, SubmitHomeworkRequest)
    return await run_in_threadpool(homework_controller.submit_homework, homework_id, data, student, files)


@router.post("/{homework_id}/mark", response_model=HomeworkResponse)
def mark_homework(homework_id: str, data: MarkHomeworkRequest, teacher=Depends(require_teacher)):
    return homework_controller.mark_homework(homework_id, data, teacher)


@router.delete("/{homework_id}", response_model=MessageResponse)
def delete_homework(homework_id: str, teacher=Depends(require_teacher)):
    return homework_controller.delete_homework(homework_id, teacher)


# Attached files (the teacher who assigned it, the assigned student, and linked parents)

@router.get("/{homework_id}/files/{stored_name}")
def download_file(homework_id: str, stored_name: str, current_user=Depends(get_current_user)):
    path, original_name = homework_controller.get_file(homework_id, stored_name, current_user)
    return FileResponse(path, filename=original_name)
