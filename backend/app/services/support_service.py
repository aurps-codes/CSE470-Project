from datetime import datetime, timezone

from app.exceptions import AppError
from app.models import support_ticket as ticket_model
from app.models.support_ticket import STATUS_LABELS, SupportTicket, make_entry
from app.services import email_service, file_service

MAX_UNRESOLVED_TICKETS = 5


def _is_admin(user):
    return user["role"] == "admin"


def _get_ticket_for(ticket_id, user):
    ticket = ticket_model.find_by_id(ticket_id)
    if ticket is None or not (_is_admin(user) or ticket["user_id"] == user["_id"]):
        raise AppError("Ticket not found.", 404)
    return ticket


def _status_changes(ticket, new_status):
    if new_status == ticket["status"]:
        return {}
    resolved_at = datetime.now(timezone.utc) if new_status == "resolved" else None
    return {"status": new_status, "resolved_at": resolved_at}


def _seen_changes(by_admin):
    if by_admin:
        return {"seen_by_admin": True, "seen_by_user": False}
    return {"seen_by_admin": False, "seen_by_user": True}


def _notify_user(background_tasks, ticket, new_status, message):
    background_tasks.add_task(
        email_service.send_support_update_email,
        ticket["user_email"],
        ticket["user_name"],
        ticket["subject"],
        STATUS_LABELS[new_status],
        message,
    )


def create_ticket(user, data, files):
    if ticket_model.count_unresolved_by_user(user["_id"]) >= MAX_UNRESOLVED_TICKETS:
        raise AppError(
            f"You already have {MAX_UNRESOLVED_TICKETS} unresolved tickets. "
            "Please wait for the admin to answer them before opening a new one.",
            409,
        )

    saved_files = file_service.save_files(file_service.read_and_check_files(files))

    ticket = SupportTicket(user, data.category, data.subject, data.description, saved_files)
    ticket_id = ticket_model.insert_ticket(ticket)
    return ticket_model.find_by_id(str(ticket_id))


def list_my_tickets(user):
    return ticket_model.find_by_user(user["_id"])


def list_tickets_for_admin(status, category, search):
    search = search.strip() if search else None
    return ticket_model.count_by_status(), ticket_model.find_for_admin(status, category, search)


def get_ticket(ticket_id, user):
    ticket = _get_ticket_for(ticket_id, user)
    by_admin = _is_admin(user)
    ticket_model.mark_seen(ticket["_id"], by_admin)
    ticket["seen_by_admin" if by_admin else "seen_by_user"] = True
    return ticket


def add_reply(ticket_id, data, user, background_tasks):
    ticket = _get_ticket_for(ticket_id, user)
    by_admin = _is_admin(user)

    if by_admin:
        default_status = "in_progress" if ticket["status"] == "open" else ticket["status"]
        new_status = data.status or default_status
    else:
        if data.status is not None:
            raise AppError("Only the admin can change the status while replying.", 403)
        new_status = "open" if ticket["status"] == "resolved" else ticket["status"]

    changed_status = new_status if new_status != ticket["status"] else None
    entry = make_entry("reply", user, message=data.message, status=changed_status)
    ticket_model.add_entry(ticket["_id"], entry, {**_status_changes(ticket, new_status), **_seen_changes(by_admin)})

    if by_admin:
        _notify_user(background_tasks, ticket, new_status, data.message)
    return ticket_model.find_by_id(ticket_id)


def update_status(ticket_id, status, user, background_tasks):
    ticket = _get_ticket_for(ticket_id, user)
    by_admin = _is_admin(user)

    if not by_admin and status != "resolved":
        raise AppError("You can only mark your own ticket as resolved.", 403)
    if status == ticket["status"]:
        raise AppError(f"This ticket is already {STATUS_LABELS[status].lower()}.", 400)

    entry = make_entry("status", user, status=status)
    ticket_model.add_entry(ticket["_id"], entry, {**_status_changes(ticket, status), **_seen_changes(by_admin)})

    if by_admin:
        _notify_user(background_tasks, ticket, status, None)
    return ticket_model.find_by_id(ticket_id)


def get_unread_count(user):
    if _is_admin(user):
        return ticket_model.count_unseen_for_admin()
    return ticket_model.count_unseen_for_user(user["_id"])


def get_file_path(ticket_id, stored_name, user):
    ticket = _get_ticket_for(ticket_id, user)
    found = file_service.find_in(ticket["files"], stored_name)
    if found is None:
        raise AppError("File not found.", 404)
    return found
