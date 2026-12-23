"""The video room of one class (R9 / F9)."""

import secrets
from datetime import datetime, timezone

from pymongo.errors import DuplicateKeyError

from app.models.database import class_rooms_collection


class ClassRoom:
    """Every class gets its own Jitsi room. The name is random, so nobody can guess it
    and walk into another student's class."""

    def __init__(self, class_id):
        self.class_id = class_id                                  # ObjectId (class_sessions)
        self.room_name = "TutorNest-" + secrets.token_hex(16)
        self.created_at = datetime.now(timezone.utc)

    def to_document(self):
        return {"class_id": self.class_id, "room_name": self.room_name, "created_at": self.created_at}


# Database operations for class rooms

def find_or_create(class_id):
    room = class_rooms_collection.find_one({"class_id": class_id})
    if room is None:
        try:
            class_rooms_collection.insert_one(ClassRoom(class_id).to_document())
        except DuplicateKeyError:
            pass   # the other person opened the room at the same moment
        room = class_rooms_collection.find_one({"class_id": class_id})
    return room
