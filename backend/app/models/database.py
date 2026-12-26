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
# Aurpita, sprint 2. "sessions" above holds login sessions, so classes get their own name.
class_sessions_collection = db["class_sessions"]      # F18: one document per scheduled class
public_holidays_collection = db["public_holidays"]    # F18: NagerAPI answers, saved per country and year
reviews_collection = db["reviews"]                    # F10: a student's rating of a teacher
review_reports_collection = db["review_reports"]      # F10: "this review looks fake" (sprint 3)
support_tickets_collection = db["support_tickets"]
referrals_collection = db["referrals"]
discount_credits_collection = db["discount_credits"]


# Asir, sprint 2
class_rooms_collection = db["class_rooms"]      # F9: the video room of a class
attendance_collection = db["attendance"]       # F20: check-in / check-out of a class


def create_indexes():
    # Video rooms (F9) and attendance (F20): one of each per class
    class_rooms_collection.create_index("class_id", unique=True)
    attendance_collection.create_index("class_id", unique=True)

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

    # Class schedule (F18). These two indexes also make "my classes in time order" fast.
    # They are the last guard against double booking (e.g. a double click): a teacher or a
    # student cannot have two scheduled classes that start at the same moment. Only
    # "scheduled" classes count, so a cancelled class (F16, sprint 3) frees its time again.
    class_sessions_collection.create_index("series_id")
    only_scheduled = {"status": "scheduled"}
    class_sessions_collection.create_index(
        [("teacher_id", ASCENDING), ("start_at", ASCENDING)],
        unique=True, partialFilterExpression=only_scheduled, name="one_class_per_teacher_slot",
    )
    class_sessions_collection.create_index(
        [("student_id", ASCENDING), ("start_at", ASCENDING)],
        unique=True, partialFilterExpression=only_scheduled, name="one_class_per_student_slot",
    )

    # NagerAPI holidays (F18): one saved answer per country and year
    public_holidays_collection.create_index(
        [("country", ASCENDING), ("year", ASCENDING)], unique=True
    )

    # Reviews (F10): one review per student per teacher; a teacher's reviews newest first
    reviews_collection.create_index(
        [("student_id", ASCENDING), ("teacher_id", ASCENDING)], unique=True
    )
    reviews_collection.create_index([("teacher_id", ASCENDING), ("created_at", -1)])
    reviews_collection.create_index(
        "public_id", unique=True, partialFilterExpression={"public_id": {"$type": "string"}}
    )
    reviews_collection.create_index("needs_check")        # the admin's list (F14)
    # Review reports (F10): one report per user per review
    review_reports_collection.create_index(
        [("review_id", ASCENDING), ("reporter_id", ASCENDING)], unique=True
    )
    review_reports_collection.create_index("reporter_id")
    # Support tickets (F7)
    support_tickets_collection.create_index([("user_id", ASCENDING), ("updated_at", -1)])
    support_tickets_collection.create_index([("status", ASCENDING), ("updated_at", -1)])
    support_tickets_collection.create_index("seen_by_admin")

    # Referrals (F15): one code per user, one referrer per new user
    users_collection.create_index(
        "referral_code", unique=True, partialFilterExpression={"referral_code": {"$type": "string"}}
    )
    referrals_collection.create_index("referred_id", unique=True)
    referrals_collection.create_index([("referrer_id", ASCENDING), ("created_at", -1)])
    discount_credits_collection.create_index([("user_id", ASCENDING), ("created_at", ASCENDING)])
