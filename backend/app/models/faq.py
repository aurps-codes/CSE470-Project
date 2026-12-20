from app.models.database import faqs_collection


class FAQ:
    """A frequently asked question and its answer. The chatbot gives these to the AI as context."""

    def __init__(self, question, answer):
        self.question = question
        self.answer = answer

    def to_document(self):
        return {"question": self.question, "answer": self.answer}


# Starting FAQs, saved once when the faqs collection is empty.
# You can change or add FAQs later directly in MongoDB (collection "faqs").
DEFAULT_FAQS = [
    FAQ(
        "How do I register?",
        "Click Register, enter your name, email and password, and choose your role (student, "
        "teacher or parent). We email you a 6-digit OTP code. Enter it to finish creating your account.",
    ),
    FAQ(
        "How does OTP login work?",
        "After you enter your email and password, TutorNest emails you a one-time password (OTP). "
        "It is valid for 5 minutes. Enter it on the verification page to log in. "
        "You stay logged in for a limited time and are then signed out automatically.",
    ),
    FAQ(
        "I did not receive the OTP. What should I do?",
        "Check your spam folder first. The code expires after 5 minutes, so if it has expired, "
        "log in or sign up again to get a new one.",
    ),
    FAQ(
        "How do I post a tuition request?",
        "Students: open 'New request' from the dashboard, fill in the subject, class level, number of "
        "classes, honorarium and preferred days, then post it. You can see and delete your posts in 'My requests'.",
    ),
    FAQ(
        "How do teachers post an offer?",
        "Teachers must first get a course verified: open 'Verify a course', upload your certificates, "
        "and wait for the admin to approve. After that you can post teaching offers for your verified subjects.",
    ),
    FAQ(
        "How do I find a tutor or a student?",
        "Open 'Find tutors' (students) or 'Find students' (teachers) to browse all posts. "
        "Your dashboard also shows the best matching posts for you.",
    ),
    FAQ(
        "How does homework work?",
        "A teacher assigns homework to a student with a due date. The student opens the Homework page, "
        "writes an answer and submits it. The teacher then marks it and gives a score. Parents who are "
        "linked to the student can see the homework and scores.",
    ),
    FAQ(
        "How can a parent follow their child's progress?",
        "The student adds the parent's email on the student dashboard (the parent must have a parent account). "
        "The parent can then see the child's requests and homework on their own dashboard.",
    ),
    FAQ(
        "How do payments work?",
        "Online payments (SSLCommerz or Stripe), payment history and referral discounts are planned "
        "features and are not available yet.",
    ),
    FAQ(
        "How do I get a free trial class?",
        "Free trial (demo) classes are a planned feature and are not available yet. "
        "Once it is ready, a student will be able to request one demo session with a teacher.",
    ),
    FAQ(
        "How can I contact support?",
        "Support tickets are planned and not available yet. For now, please contact the TutorNest admin.",
    ),
]


# Database operations for FAQs

def find_all():
    return list(faqs_collection.find().sort("_id", 1))


def seed_default_faqs():
    if faqs_collection.count_documents({}) == 0:
        faqs_collection.insert_many([faq.to_document() for faq in DEFAULT_FAQS])
