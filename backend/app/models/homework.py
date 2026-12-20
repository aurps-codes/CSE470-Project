from datetime import datetime, timezone

from bson import ObjectId
from bson.errors import InvalidId

from app.models.database import homework_collection


class Homework:
    """An assignment a teacher gives to one student (F2)."""

    def __init__(
        self, teacher_id, teacher_name, student_id, student_name, title, description, due_date, max_score, files=None
    ):
        self.teacher_id = teacher_id        # ObjectId of the teacher (users collection)
        self.teacher_name = teacher_name    # saved here so lists need no extra lookup
        self.student_id = student_id        # ObjectId of the student (users collection)
        self.student_name = student_name
        self.title = title
        self.description = description
        self.due_date = due_date            # "YYYY-MM-DD" text
        self.max_score = max_score          # the teacher's score must be between 0 and this
        self.files = files or []            # optional question sheets: [{"stored_name", "original_name"}]
        self.created_at = datetime.now(timezone.utc)

    def to_document(self):
        return {
            "teacher_id": self.teacher_id,
            "teacher_name": self.teacher_name,
            "student_id": self.student_id,
            "student_name": self.student_name,
            "title": self.title,
            "description": self.description,
            "due_date": self.due_date,
            "max_score": self.max_score,
            "files": self.files,
            "created_at": self.created_at,
        }

    @staticmethod
    def to_public(document):
        return {
            "id": str(document["_id"]),
            "teacher_id": str(document["teacher_id"]),
            "teacher_name": document["teacher_name"],
            "student_id": str(document["student_id"]),
            "student_name": document["student_name"],
            "title": document["title"],
            "description": document["description"],
            "due_date": document["due_date"],
            "max_score": document["max_score"],
            "files": document.get("files", []),   # homework saved before attachments existed has none
            "created_at": document["created_at"],
        }


# Database operations for homework

def insert_homework(homework):
    result = homework_collection.insert_one(homework.to_document())
    return result.inserted_id


def find_by_id(homework_id):
    try:
        object_id = ObjectId(homework_id)
    except (InvalidId, TypeError):
        return None   # the id in the URL is not a valid MongoDB id
    return homework_collection.find_one({"_id": object_id})


def find_by_teacher(teacher_id):
    cursor = homework_collection.find({"teacher_id": teacher_id})
    return list(cursor.sort([("created_at", -1), ("_id", -1)]))   # newest first


def find_by_students(student_ids):
    # One student, or all the children of a parent
    cursor = homework_collection.find({"student_id": {"$in": student_ids}})
    return list(cursor.sort([("created_at", -1), ("_id", -1)]))


def delete_by_id(homework_id):
    result = homework_collection.delete_one({"_id": homework_id})
    return result.deleted_count == 1
