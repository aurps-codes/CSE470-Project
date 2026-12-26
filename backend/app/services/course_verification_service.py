from app.exceptions import AppError
from app.models import course_verification as cv_model
from app.models import user as user_model
from app.models.course_verification import CourseVerification
from app.services import file_service, notification_service


def _get_request_or_404(request_id):
    request = cv_model.find_by_id(request_id)
    if request is None:
        raise AppError("Verification request not found.", 404)
    return request


# ---------- Teacher ----------

def submit_request(teacher, subject, files):
    subject = " ".join(subject.split())   # trim and remove extra spaces inside
    if len(subject) < 2 or len(subject) > 60:
        raise AppError("Subject must be between 2 and 60 characters.", 400)

    if cv_model.find_active_for_subject(teacher["_id"], subject.lower()) is not None:
        raise AppError("You already have a pending or verified request for this subject.", 409)

    # Check everything first, and only then save, so a bad file leaves nothing behind
    checked_files = file_service.read_and_check_files(files)
    if len(checked_files) == 0:
        raise AppError("Please upload at least one document.", 400)
    saved_files = file_service.save_files(checked_files)

    request = CourseVerification(teacher["_id"], subject, saved_files)
    request_id = cv_model.insert_request(request)
    return cv_model.find_by_id(str(request_id))


def list_my_requests(teacher):
    return cv_model.find_by_teacher(teacher["_id"])


def get_verified_subjects(teacher):
    return teacher.get("verified_subjects", [])


# ---------- Admin ----------

def list_requests_for_admin(status):
    requests = cv_model.find_by_status(status)
    # Attach each teacher's name and email so the admin knows who sent it
    return [(request, user_model.find_by_id(request["teacher_id"])) for request in requests]


def approve_request(request_id, admin):
    request = _get_request_or_404(request_id)

    if not cv_model.mark_reviewed(request["_id"], "approved", None, admin["_id"]):
        raise AppError("This request has already been reviewed.", 409)

    # The course is now saved for the teacher
    user_model.add_verified_subject(request["teacher_id"], request["subject"])
    notification_service.notify_course_review(request, approved=True)


def reject_request(request_id, reason, admin):
    request = _get_request_or_404(request_id)

    if not cv_model.mark_reviewed(request["_id"], "rejected", reason.strip(), admin["_id"]):
        raise AppError("This request has already been reviewed.", 409)
    notification_service.notify_course_review(request, approved=False, reason=reason.strip())


# ---------- Files ----------

def get_file_path(request_id, stored_name, user):
    request = _get_request_or_404(request_id)

    # Only the admin or the teacher who uploaded the file may open it
    is_owner = request["teacher_id"] == user["_id"]
    if user["role"] != "admin" and not is_owner:
        raise AppError("You are not allowed to open this file.", 403)

    # Only serve names saved in this request (so nobody can ask for any file on the disk)
    found = file_service.find_in(request["files"], stored_name)
    if found is None:
        raise AppError("File not found.", 404)
    return found
