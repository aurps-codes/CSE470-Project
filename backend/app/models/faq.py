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
        "Open 'Find tutors' (students) or 'Find students' (teachers) to browse all posts. You can filter "
        "them by subject and by fee or budget. Your dashboard also shows the best matching posts for you.",
    ),
    FAQ(
        "How do I apply to an offer or accept a request?",
        "Students press 'Apply' on a teacher's offer and the teacher accepts or declines it. Teachers press "
        "'Accept' or 'Decline' on a student's request. To accept, a teacher needs a verified subject that "
        "matches. A matched post leaves the public list; both people find it, with each other's email, on the "
        "'Matched tuitions' page.",
    ),
    FAQ(
        "How are classes scheduled?",
        "The teacher opens 'Schedule', enters the student's email and picks a verified subject, date, time "
        "and number of weeks. Clashing times are refused. Students see the classes under 'My classes' and "
        "can add them to Google Calendar.",
    ),
    FAQ(
        "How do I join a video class?",
        "Open 'Attendance' and press 'Join class'. The room opens 10 minutes before the class and stays open "
        "for 15 minutes after it. Screen sharing and chat are in the toolbar of the call.",
    ),
    FAQ(
        "How does attendance work?",
        "The teacher and the student each check in and check out for a class. The class is marked completed "
        "when both have done both. Check-in opens 10 minutes before the class.",
    ),
    FAQ(
        "How do I rate a teacher?",
        "After your first class with a teacher, open their profile by clicking their name on an offer, then "
        "give 1 to 5 stars and write a review.",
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
        "The parent can then see the child's requests and homework, and opens 'Progress reports' for a report "
        "twice a month that can be downloaded as a PDF or emailed.",
    ),
    FAQ(
        "How do payments work?",
        "Online payments (SSLCommerz or Stripe) and payment history are planned features and are not "
        "available yet. Referral credits you earn now are saved and will be taken off your future payments.",
    ),
    FAQ(
        "How does the referral program work?",
        "Students and teachers can open 'Refer & earn' to find their personal referral code and sign-up link. "
        "When a friend signs up with your code and makes their first payment, you both get a discount credit "
        "that is taken off future payments.",
    ),
    FAQ(
        "How do I get a free trial class?",
        "Free trial (demo) classes are a planned feature and are not available yet. "
        "Once it is ready, a student will be able to request one demo session with a teacher.",
    ),
    FAQ(
        "How can I contact support?",
        "Open 'Help & support' from the menu, choose what the problem is about (website, account, "
        "payment, class, tutor or other), describe it and attach screenshots if you like. The admin "
        "replies on the ticket and you also get an email. You can reply back, and mark the ticket "
        "resolved once your problem is fixed.",
    ),
]


# Database operations for FAQs

def find_all():
    return list(faqs_collection.find().sort("_id", 1))


OUTDATED_ANSWERS = {
    "How do I apply to an offer or accept a request?": (
        "Students press 'Apply' on a teacher's offer and the teacher accepts or declines it. Teachers press "
        "'Accept' or 'Decline' on a student's request. To accept, a teacher needs a verified subject that "
        "matches. After a match, both people see each other's email."
    ),
    "How do I find a tutor or a student?": (
        "Open 'Find tutors' (students) or 'Find students' (teachers) to browse all posts. "
        "Your dashboard also shows the best matching posts for you."
    ),
    "How can a parent follow their child's progress?": (
        "The student adds the parent's email on the student dashboard (the parent must have a parent account). "
        "The parent can then see the child's requests and homework on their own dashboard."
    ),
    "How can I contact support?": (
        "Support tickets are planned and not available yet. For now, please contact the TutorNest admin."
    ),
    "How do payments work?": (
        "Online payments (SSLCommerz or Stripe), payment history and referral discounts are planned "
        "features and are not available yet."
    ),
}


def seed_default_faqs():
    if faqs_collection.count_documents({}) == 0:
        faqs_collection.insert_many([faq.to_document() for faq in DEFAULT_FAQS])
        return

    for faq in DEFAULT_FAQS:
        if faq.question in OUTDATED_ANSWERS:
            faqs_collection.update_one(
                {"question": faq.question, "answer": OUTDATED_ANSWERS[faq.question]},
                {"$set": {"answer": faq.answer}},
            )
        if faqs_collection.count_documents({"question": faq.question}, limit=1) == 0:
            faqs_collection.insert_one(faq.to_document())
