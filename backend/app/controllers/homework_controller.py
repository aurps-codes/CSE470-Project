from datetime import datetime, timezone

from app.exceptions import AppError
from app.models import homework as homework_model
from app.models import parent_link as parent_link_model
from app.models import submission as submission_model
from app.models import user as user_model
from app.models.homework import Homework
from app.models.submission import Submission
from app.services import file_service


def _get_homework_or_404(homework_id):
    homework = homework_model.find_by_id(homework_id)
    if homework is None:
        raise AppError("Homework not found.", 404)
    return homework


def _is_late(homework):
    # Late means handed in after the due date (dates are compared in UTC)
    return datetime.now(timezone.utc).date().isoformat() > homework["due_date"]


def _to_response(homework, submission):
    data = Homework.to_public(homework)
    data["submission"] = Submission.to_public(submission) if submission is not None else None
    return data


def _linked_student_ids(parent):
    return [link["student_id"] for link in parent_link_model.find_by_parent(parent["_id"])]


def _can_view(homework, user):
    if user["role"] == "teacher":
        return homework["teacher_id"] == user["_id"]
    if user["role"] == "student":
        return homework["student_id"] == user["_id"]
    if user["role"] == "parent":
        return homework["student_id"] in _linked_student_ids(user)
    return False


def create_homework(data, teacher, files=None):
    student = user_model.find_by_email(data.student_email.lower())
    if student is None or student["role"] != "student" or not student["is_verified"]:
        raise AppError("No student found with this email.", 404)

    if data.due_date < datetime.now(timezone.utc).date():
        raise AppError("Due date cannot be in the past.", 400)

    # Check the files first, and only then save, so a bad file leaves nothing behind
    saved_files = file_service.save_files(file_service.read_and_check_files(files or []))

    homework = Homework(
        teacher_id=teacher["_id"],
        teacher_name=teacher["full_name"],
        student_id=student["_id"],
        student_name=student["full_name"],
        title=" ".join(data.title.split()),
        description=data.description,
        due_date=data.due_date.isoformat(),
        max_score=data.max_score,
        files=saved_files,
    )
    homework_id = homework_model.insert_homework(homework)
    return _to_response(homework_model.find_by_id(str(homework_id)), None)


def list_homework(user):
    # Each role sees its own homework: a teacher the homework they assigned,
    # a student their own, a parent the homework of the children linked to them
    if user["role"] == "teacher":
        homework_list = homework_model.find_by_teacher(user["_id"])
    elif user["role"] == "student":
        homework_list = homework_model.find_by_students([user["_id"]])
    elif user["role"] == "parent":
        homework_list = homework_model.find_by_students(_linked_student_ids(user))
    else:
        raise AppError("Homework is only for students, teachers and parents.", 403)

    submissions = submission_model.find_by_homework_ids([item["_id"] for item in homework_list])
    return [_to_response(item, submissions.get(item["_id"])) for item in homework_list]


def get_homework(homework_id, user):
    homework = _get_homework_or_404(homework_id)
    if not _can_view(homework, user):
        raise AppError("Homework not found.", 404)   # same message, so ids are not revealed
    return _to_response(homework, submission_model.find_by_homework(homework["_id"]))


def submit_homework(homework_id, data, student, files=None):
    homework = _get_homework_or_404(homework_id)
    if homework["student_id"] != student["_id"]:
        raise AppError("This homework is not assigned to you.", 403)

    existing = submission_model.find_by_homework(homework["_id"])
    if existing is not None and existing["marked_at"] is not None:
        raise AppError("This homework is already marked, so it cannot be changed.", 400)

    checked_files = file_service.read_and_check_files(files or [])
    old_files = existing.get("files", []) if existing is not None else []

    # A new answer needs text, files, or both. When the student changes an answer without
    # choosing new files, the files they attached before are kept.
    if data.answer == "" and len(checked_files) == 0 and len(old_files) == 0:
        raise AppError("Please write an answer or attach a file.", 400)

    is_late = _is_late(homework)
    new_files = file_service.save_files(checked_files)

    if existing is None:
        submission = Submission(homework["_id"], student["_id"], data.answer, is_late, new_files)
        if not submission_model.insert_submission(submission):
            file_service.delete_files(new_files)
            raise AppError("You have already submitted this homework.", 409)   # double click
    else:
        # The student may change the answer until the teacher marks it
        keep_files = new_files if new_files else old_files
        submission_model.update_answer(existing["_id"], data.answer, keep_files, is_late)
        if new_files:
            file_service.delete_files(old_files)   # the new files replace the old ones

    return _to_response(homework, submission_model.find_by_homework(homework["_id"]))


def mark_homework(homework_id, data, teacher):
    homework = _get_homework_or_404(homework_id)
    if homework["teacher_id"] != teacher["_id"]:
        raise AppError("You can only mark homework you assigned.", 403)

    submission = submission_model.find_by_homework(homework["_id"])
    if submission is None:
        raise AppError("The student has not submitted this homework yet.", 400)

    if data.score > homework["max_score"]:
        raise AppError(f"Score cannot be more than {homework['max_score']}.", 400)

    feedback = data.feedback if data.feedback else None   # empty text becomes "no feedback"
    submission_model.save_mark(submission["_id"], round(data.score, 2), feedback)
    return _to_response(homework, submission_model.find_by_homework(homework["_id"]))


def delete_homework(homework_id, teacher):
    homework = _get_homework_or_404(homework_id)
    if homework["teacher_id"] != teacher["_id"]:
        raise AppError("You can only delete homework you assigned.", 403)

    submission = submission_model.find_by_homework(homework["_id"])
    submission_model.delete_by_homework(homework["_id"])
    homework_model.delete_by_id(homework["_id"])

    file_service.delete_files(homework.get("files", []))
    if submission is not None:
        file_service.delete_files(submission.get("files", []))
    return {"message": "Homework deleted."}


def get_file(homework_id, stored_name, user):
    """Path of an attached file. Only the teacher who assigned the homework, the student it
    is assigned to, and the parents linked to that student may open it."""
    homework = _get_homework_or_404(homework_id)
    if not _can_view(homework, user):
        raise AppError("File not found.", 404)

    # The file is either one of the teacher's attachments or one of the student's
    submission = submission_model.find_by_homework(homework["_id"])
    all_files = homework.get("files", []) + (submission.get("files", []) if submission else [])

    found = file_service.find_in(all_files, stored_name)
    if found is None:
        raise AppError("File not found.", 404)
    return found
