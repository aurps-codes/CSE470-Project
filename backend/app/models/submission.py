from datetime import datetime, timezone

from pymongo.errors import DuplicateKeyError

from app.models.database import submissions_collection


class Submission:
    """A student's answer to one homework (F2). The teacher later adds a score and feedback."""

    def __init__(self, homework_id, student_id, answer, is_late, files=None):
        self.homework_id = homework_id      # ObjectId of the homework
        self.student_id = student_id        # ObjectId of the student
        self.answer = answer                # may be empty when the student only attached files
        self.files = files or []            # optional attachments: [{"stored_name", "original_name"}]
        self.is_late = is_late              # True when handed in after the due date
        self.submitted_at = datetime.now(timezone.utc)
        self.score = None                   # filled when the teacher marks it
        self.feedback = None
        self.marked_at = None

    def to_document(self):
        return {
            "homework_id": self.homework_id,
            "student_id": self.student_id,
            "answer": self.answer,
            "files": self.files,
            "is_late": self.is_late,
            "submitted_at": self.submitted_at,
            "score": self.score,
            "feedback": self.feedback,
            "marked_at": self.marked_at,
        }

    @staticmethod
    def to_public(document):
        return {
            "id": str(document["_id"]),
            "answer": document["answer"],
            "files": document.get("files", []),
            "is_late": document["is_late"],
            "submitted_at": document["submitted_at"],
            "score": document["score"],
            "feedback": document["feedback"],
            "marked_at": document["marked_at"],
        }


# Database operations for submissions

def insert_submission(submission):
    # Returns False when this homework already has a submission
    try:
        submissions_collection.insert_one(submission.to_document())
    except DuplicateKeyError:
        return False
    return True


def find_by_homework(homework_id):
    return submissions_collection.find_one({"homework_id": homework_id})


def find_by_homework_ids(homework_ids):
    # Returns {homework_id: submission} so a list of homework needs only one query
    cursor = submissions_collection.find({"homework_id": {"$in": homework_ids}})
    return {submission["homework_id"]: submission for submission in cursor}


def update_answer(submission_id, answer, files, is_late):
    submissions_collection.update_one(
        {"_id": submission_id},
        {
            "$set": {
                "answer": answer,
                "files": files,
                "is_late": is_late,
                "submitted_at": datetime.now(timezone.utc),
            }
        },
    )


def save_mark(submission_id, score, feedback):
    submissions_collection.update_one(
        {"_id": submission_id},
        {"$set": {"score": score, "feedback": feedback, "marked_at": datetime.now(timezone.utc)}},
    )


def delete_by_homework(homework_id):
    submissions_collection.delete_one({"homework_id": homework_id})
