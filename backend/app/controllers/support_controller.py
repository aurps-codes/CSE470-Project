from app.models.support_ticket import SupportTicket
from app.services import support_service


def create_ticket(user, data, files):
    ticket = support_service.create_ticket(user, data, files)
    return SupportTicket.to_public(ticket, viewer_is_admin=False)


def list_my_tickets(user):
    tickets = support_service.list_my_tickets(user)
    return [SupportTicket.to_summary(ticket, viewer_is_admin=False) for ticket in tickets]


def list_tickets_for_admin(status, category, search):
    counts, tickets = support_service.list_tickets_for_admin(status, category, search)
    return {
        "counts": counts,
        "tickets": [SupportTicket.to_summary(ticket, viewer_is_admin=True) for ticket in tickets],
    }


def get_ticket(ticket_id, user):
    ticket = support_service.get_ticket(ticket_id, user)
    return SupportTicket.to_public(ticket, viewer_is_admin=user["role"] == "admin")


def add_reply(ticket_id, data, user, background_tasks):
    ticket = support_service.add_reply(ticket_id, data, user, background_tasks)
    return SupportTicket.to_public(ticket, viewer_is_admin=user["role"] == "admin")


def update_status(ticket_id, data, user, background_tasks):
    ticket = support_service.update_status(ticket_id, data.status, user, background_tasks)
    return SupportTicket.to_public(ticket, viewer_is_admin=user["role"] == "admin")


def get_unread_count(user):
    return {"count": support_service.get_unread_count(user)}


def get_file(ticket_id, stored_name, user):
    return support_service.get_file_path(ticket_id, stored_name, user)
