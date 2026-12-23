from fastapi import Depends, Header

from app.exceptions import AppError
from app.services import auth_service


def get_token(authorization: str = Header(default="")):
    # Expected format:  Authorization: Bearer <token>
    parts = authorization.split(" ")
    if len(parts) != 2 or parts[0] != "Bearer":
        raise AppError("Please log in.", 401)
    return parts[1]


def get_current_user(token: str = Depends(get_token)):
    return auth_service.get_user_from_token(token)

def require_teacher(current_user=Depends(get_current_user)):
    if current_user["role"] != "teacher":
        raise AppError("Only teachers can do this.", 403)
    return current_user


def require_student(current_user=Depends(get_current_user)):
    if current_user["role"] != "student":
        raise AppError("Only students can do this.", 403)
    return current_user


def require_parent(current_user=Depends(get_current_user)):
    if current_user["role"] != "parent":
        raise AppError("Only parents can do this.", 403)
    return current_user


def require_student_or_teacher(current_user=Depends(get_current_user)):
    if current_user["role"] not in ("student", "teacher"):
        raise AppError("Only students and teachers can do this.", 403)
    return current_user


def require_admin(current_user=Depends(get_current_user)):
    if current_user["role"] != "admin":
        raise AppError("Only admins can do this.", 403)
    return current_user


def require_support_user(current_user=Depends(get_current_user)):
    if current_user["role"] not in ("student", "teacher", "parent"):
        raise AppError("Only students, teachers and parents can open support tickets.", 403)
    return current_user


def require_chat_user(current_user=Depends(get_current_user)):
    # The chatbot is for students, teachers and parents
    if current_user["role"] not in ("student", "teacher", "parent"):
        raise AppError("The chatbot is only for students, teachers and parents.", 403)
    return current_user
