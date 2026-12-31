from datetime import datetime, timezone

from pymongo.errors import DuplicateKeyError

from app.models.database import parent_links_collection


class ParentLink:
    """Connects a parent to a student (their child).

    The student creates the link by entering the parent's email, so a parent
    can only see the students who chose to share their progress with them."""

    def __init__(self, parent_id, student_id):
        self.parent_id = parent_id      # ObjectId of the parent (users collection)
        self.student_id = student_id    # ObjectId of the student (users collection)
        self.created_at = datetime.now(timezone.utc)

    def to_document(self):
        return {
            "parent_id": self.parent_id,
            "student_id": self.student_id,
            "created_at": self.created_at,
        }


# Database operations for parent links

def insert_link(link):
    # Returns False when this parent is already linked to this student
    try:
        parent_links_collection.insert_one(link.to_document())
    except DuplicateKeyError:
        return False
    return True


def find_all():
    # Used by the automatic progress reports (F17)
    return list(parent_links_collection.find().sort("created_at", 1))


def find_by_parent(parent_id):
    cursor = parent_links_collection.find({"parent_id": parent_id})
    return list(cursor.sort("created_at", 1))


def find_by_student(student_id):
    cursor = parent_links_collection.find({"student_id": student_id})
    return list(cursor.sort("created_at", 1))


def count_by_student(student_id):
    return parent_links_collection.count_documents({"student_id": student_id})


def delete_link(parent_id, student_id):
    result = parent_links_collection.delete_one(
        {"parent_id": parent_id, "student_id": student_id}
    )
    return result.deleted_count == 1
