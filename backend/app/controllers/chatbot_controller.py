import re

from app.models import chat_message as chat_message_model
from app.models import faq as faq_model
from app.models.chat_message import ChatMessage
from app.services import ai_service

HISTORY_LIMIT = 50

SUPPORT_REPLY = (
    "Sorry, I could not find an answer to that. "
    "Please open a ticket on the 'Help & support' page and the admin will help you."
)

# Words that say nothing about the topic, ignored when matching a question with the FAQs
STOP_WORDS = {
    "a", "an", "the", "i", "my", "me", "do", "does", "how", "what", "can", "to", "is", "are",
    "of", "in", "on", "for", "and", "or", "it", "you", "we", "this", "that", "with", "get",
}

WEBSITE_GUIDE = (
    "TutorNest is a website that connects students with tutors for online tuition. "
    "There are four kinds of users: students, teachers, parents and the admin. "
    "Everyone signs up and logs in with an email OTP. Each role has its own dashboard. "
    "Students post tuition requests; teachers (after the admin verifies a course) post teaching offers. "
    "Teachers assign homework and students submit it on the Homework page. "
    "Students, teachers and parents report problems to the admin on the 'Help & support' page "
    "by opening a support ticket; the admin replies there and marks it open, in progress or resolved. "
    "Students and teachers have a referral code on the 'Refer & earn' page; when a friend signs up with it "
    "and makes a first payment, both get a discount credit for future payments. "
    "Posts can be filtered by subject and by fee or budget. A student applies to a teacher's offer and the "
    "teacher accepts or declines; a verified teacher can accept a student's request for a verified subject. "
    "Matched posts leave the public list and appear only on the 'Matched tuitions' page of the two people. "
    "Teachers schedule weekly classes on the 'Schedule' page; students and parents see them in the calendar. "
    "Classes are held in a video room with screen sharing and chat, and teacher and student check in and out "
    "on the 'Attendance' page. Students rate a teacher from the teacher's profile after their first class. "
    "Parents read, download and email their child's twice-a-month reports on the 'Progress reports' page. "
    "The reports of this and last half-month show the latest data when the page is opened. "
    "Planned but not available yet: free trial classes, payments, teacher earnings, cancelling a single "
    "class and class reminders."
)


def _words(text):
    return {word for word in re.findall(r"[a-z0-9]+", text.lower()) if word not in STOP_WORDS}


def _build_prompt(user, faqs):
    faq_text = "\n".join(f"Q: {faq['question']}\nA: {faq['answer']}" for faq in faqs)
    return (
        "You are the helper chatbot of the TutorNest website. "
        f"You are talking to a {user['role']}.\n"
        "Answer only questions about using TutorNest, using the website guide and FAQs below. "
        "Keep the answer short (at most 4 sentences) and in plain text. "
        "Do not make up features. If the answer is not in the guide or FAQs, reply exactly with: "
        f"{SUPPORT_REPLY}\n\n"
        f"Website guide:\n{WEBSITE_GUIDE}\n\nFAQs:\n{faq_text}"
    )


def _answer_from_faqs(question, faqs):
    # Backup when the AI is not available: pick the FAQ that shares the most words with the question
    question_words = _words(question)
    best_faq = None
    best_count = 0
    for faq in faqs:
        count = len(question_words & _words(faq["question"]))
        if count > best_count:
            best_faq = faq
            best_count = count

    if best_faq is None:
        return SUPPORT_REPLY
    return best_faq["answer"]


def send_message(data, user):
    faqs = faq_model.find_all()

    reply = ai_service.ask_ai(_build_prompt(user, faqs), data.message)
    if reply is None:
        reply = _answer_from_faqs(data.message, faqs)

    message = ChatMessage(user["_id"], data.message, reply)
    message_id = chat_message_model.insert_message(message)
    return {"id": str(message_id), "question": message.question, "reply": message.reply, "timestamp": message.timestamp}


def get_history(user):
    messages = chat_message_model.find_recent_by_user(user["_id"], HISTORY_LIMIT)
    return [ChatMessage.to_public(message) for message in messages]


def clear_history(user):
    chat_message_model.delete_by_user(user["_id"])
    return {"message": "Chat history cleared."}
