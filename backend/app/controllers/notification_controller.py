from app.services import notification_service


def get_list(user):
    return notification_service.get_list(user)


def get_unread_count(user):
    return notification_service.get_unread_count(user)


def mark_read(user, notification_id):
    return notification_service.mark_read(user, notification_id)


def mark_all_read(user):
    return notification_service.mark_all_read(user)
