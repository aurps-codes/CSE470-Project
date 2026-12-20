from pymongo import MongoClient, ASCENDING
from app import config

# tz_aware=True makes MongoDB return timezone-aware datetimes,
# so we can safely compare them with datetime.now(timezone.utc)
client = MongoClient(config.MONGODB_URI, tz_aware=True)
db = client[config.DATABASE_NAME]

users_collection = db["users"]
otps_collection = db["otps"]
sessions_collection = db["sessions"]
course_verifications_collection = db["course_verifications"]
posts_collection = db["posts"]
parent_links_collection = db["parent_links"]
saved_posts_collection = db["saved_posts"]
homework_collection = db["homework"]
submissions_collection = db["submissions"]
faqs_collection = db["faqs"]
chat_messages_collection = db["chat_messages"]


def create_indexes():
    users_collection.create_index("email", unique=True)

    otps_collection.create_index(
        [("email", ASCENDING), ("purpose", ASCENDING)], unique=True
    )
    # TTL index: MongoDB deletes the document after expires_at passes
    otps_collection.create_index("expires_at", expireAfterSeconds=0)

    sessions_collection.create_index("token", unique=True)
    sessions_collection.create_index("expires_at", expireAfterSeconds=0)

    course_verifications_collection.create_index("teacher_id")
    course_verifications_collection.create_index("status")

    # Posts: newest first (all posts, and posts of one type), and "my posts"
    posts_collection.create_index([("created_at", -1)])
    posts_collection.create_index([("post_type", ASCENDING), ("created_at", -1)])
    posts_collection.create_index("author_id")
    posts_collection.create_index([("subject_key", ASCENDING), ("created_at", -1)])

    # Parent dashboard: one link per parent-student pair
    parent_links_collection.create_index(
        [("parent_id", ASCENDING), ("student_id", ASCENDING)], unique=True
    )
    parent_links_collection.create_index("student_id")

    # Dashboard: a user saves a post only once; the admin charts group users by sign-up date
    saved_posts_collection.create_index(
        [("user_id", ASCENDING), ("post_id", ASCENDING)], unique=True
    )
    saved_posts_collection.create_index([("user_id", ASCENDING), ("created_at", -1)])
    users_collection.create_index([("created_at", -1)])

    # Homework (F2): lists for a teacher and for a student, newest first
    homework_collection.create_index([("teacher_id", ASCENDING), ("created_at", -1)])
    homework_collection.create_index([("student_id", ASCENDING), ("created_at", -1)])
    # A student submits only once per homework
    submissions_collection.create_index("homework_id", unique=True)

    # Chatbot (F12): a user's chat history in time order
    chat_messages_collection.create_index([("user_id", ASCENDING), ("timestamp", ASCENDING)])
