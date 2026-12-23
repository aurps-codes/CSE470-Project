from app.services import attendance_service


def get_list(user):
    return attendance_service.get_list(user)


def get_one(user, class_id):
    return attendance_service.get_one(user, class_id)


def check_in(user, class_id):
    return attendance_service.check_in(user, class_id)


def check_out(user, class_id):
    return attendance_service.check_out(user, class_id)
