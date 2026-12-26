"""Tests for reminders and the notification center (R19 / F19).

Run from the backend folder:
    python -m unittest discover tests -v
"""

import os
import unittest
from datetime import date, datetime, timedelta, timezone
from unittest.mock import patch

os.environ["DATABASE_NAME"] = "tutornest_test"

from bson import ObjectId  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app import config  # noqa: E402
from app.main import app  # noqa: E402
from app.models import course_verification as cv_model  # noqa: E402
from app.models import database  # noqa: E402
from app.models.class_session import ClassSession  # noqa: E402
from app.models.database import db  # noqa: E402
from app.services import email_service, notification_service  # noqa: E402
from app.services.auth_service import _create_session  # noqa: E402

assert db.name == "tutornest_test", "Tests must never run on the real database"


class NotificationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = TestClient(app)

    def setUp(self):
        for name in db.list_collection_names():
            db[name].delete_many({})
        database.create_indexes()
        self.teacher, self.teacher_h = self.make_user("Tina", "teacher")
        self.student, self.student_h = self.make_user("Sara", "student")
        self.admin, self.admin_h = self.make_user("Ada", "admin")

    def make_user(self, name, role):
        result = database.users_collection.insert_one(
            {
                "full_name": name,
                "email": f"{name.lower()}@test.com",
                "password_hash": "x",
                "role": role,
                "is_verified": True,
                "verified_subjects": [],
                "created_at": datetime.now(timezone.utc),
            }
        )
        user = database.users_collection.find_one({"_id": result.inserted_id})
        return user, {"Authorization": "Bearer " + _create_session(user)}

    def make_class(self, starts_in_minutes, status="scheduled"):
        start = datetime.now(timezone.utc) + timedelta(minutes=starts_in_minutes)
        lesson = ClassSession(ObjectId(), self.teacher, self.student, "Physics", None, start, 60, 1, 1)
        lesson.status = status
        database.class_sessions_collection.insert_one(lesson.to_document())

    def listed(self, headers):
        return self.client.get("/api/notifications", headers=headers).json()

    def test_both_people_are_reminded_once_per_stage(self):
        self.make_class(5 * 60)
        self.assertEqual(notification_service.create_class_reminders(), 2)
        self.assertEqual(notification_service.create_class_reminders(), 0)   # no duplicates
        later = datetime.now(timezone.utc) + timedelta(hours=4, minutes=30)
        self.assertEqual(notification_service.create_class_reminders(later), 2)   # one hour before
        titles = [item["title"] for item in self.listed(self.student_h)["items"]]
        self.assertEqual(titles, ["Class starting soon", "Upcoming class"])

    def test_no_reminder_for_far_past_or_cancelled_classes(self):
        self.make_class(48 * 60)
        self.make_class(-10)
        self.make_class(120, status="cancelled")
        self.assertEqual(notification_service.create_class_reminders(), 0)

    def test_admin_decision_notifies_the_teacher(self):
        for subject, action, body in (("Physics", "approve", None), ("Art", "reject", {"reason": "Blurry file"})):
            request = cv_model.CourseVerification(self.teacher["_id"], subject, [])
            request_id = cv_model.insert_request(request)
            url = f"/api/course-verifications/{request_id}/{action}"
            self.assertEqual(self.client.post(url, headers=self.admin_h, json=body).status_code, 200)
        items = self.listed(self.teacher_h)["items"]
        self.assertEqual([item["title"] for item in items], ["Course not approved", "Course approved"])
        self.assertIn("Blurry file", items[0]["message"])

    def test_payment_hook_reminds_once_per_due_date(self):
        due = date(2027, 1, 5)
        self.assertTrue(notification_service.remind_payment_due(self.student["_id"], "p1", 1500, due))
        self.assertFalse(notification_service.remind_payment_due(str(self.student["_id"]), "p1", 1500, due))
        self.assertTrue(notification_service.notify_payment_received(self.student["_id"], "p1", 1500))
        data = self.listed(self.student_h)
        self.assertEqual(data["unread"], 2)
        self.assertEqual({item["kind"] for item in data["items"]}, {"payment"})

    def test_users_only_see_and_change_their_own(self):
        notification_service.remind_payment_due(self.student["_id"], "p1", 100, date(2027, 1, 5))
        item_id = self.listed(self.student_h)["items"][0]["id"]
        self.assertEqual(self.listed(self.teacher_h)["items"], [])
        url = f"/api/notifications/{item_id}/read"
        self.assertEqual(self.client.post(url, headers=self.teacher_h).status_code, 404)
        self.assertEqual(self.client.post(url, headers=self.student_h).json()["count"], 0)
        self.assertEqual(self.client.get("/api/notifications").status_code, 401)

    def test_mark_all_as_read(self):
        for number in range(3):
            notification_service.remind_payment_due(self.student["_id"], f"p{number}", 100, date(2027, 1, 5))
        self.assertEqual(self.client.post("/api/notifications/read-all", headers=self.student_h).json()["count"], 0)

    def test_each_reminder_is_emailed_exactly_once(self):
        notification_service.remind_payment_due(self.student["_id"], "p1", 1500, date(2027, 1, 5))
        # A pretend mail server: nothing really leaves this computer
        with patch.object(config, "SMTP_USER", "app@test.com"), patch.object(config, "SMTP_PASSWORD", "x"):
            with patch.object(email_service.smtplib, "SMTP_SSL") as server:
                self.assertEqual(notification_service.send_pending_emails(), 1)
                self.assertEqual(notification_service.send_pending_emails(), 0)
        message = server.return_value.__enter__.return_value.send_message.call_args[0][0]
        self.assertEqual(message["To"], "sara@test.com")
        self.assertEqual(message["Subject"], "TutorNest: Payment due")
        self.assertIn("BDT 1500", message.get_content())


if __name__ == "__main__":
    unittest.main()
