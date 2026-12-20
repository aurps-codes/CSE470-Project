from datetime import datetime, timezone

from app.models.database import chat_messages_collection


class ChatMessage:
    """One question a user asked the chatbot and the reply they got."""

    def __init__(self, user_id, question, reply):
        self.user_id = user_id          # ObjectId of the user (users collection)
        self.question = question
        self.reply = reply
        self.timestamp = datetime.now(timezone.utc)

    def to_document(self):
        return {
            "user_id": self.user_id,
            "question": self.question,
            "reply": self.reply,
            "timestamp": self.timestamp,
        }

    @staticmethod
    def to_public(document):
        return {
            "id": str(document["_id"]),
            "question": document["question"],
            "reply": document["reply"],
            "timestamp": document["timestamp"],
        }


# Database operations for chat messages

def insert_message(message):
    result = chat_messages_collection.insert_one(message.to_document())
    return result.inserted_id


def find_recent_by_user(user_id, limit):
    # The latest `limit` messages, returned oldest first (the order a chat is shown in)
    cursor = chat_messages_collection.find({"user_id": user_id}).sort([("timestamp", -1), ("_id", -1)])
    return list(reversed(list(cursor.limit(limit))))


def delete_by_user(user_id):
    chat_messages_collection.delete_many({"user_id": user_id})
