from app.services import room_service


def join_room(user, class_id):
    return room_service.join_room(user, class_id)
