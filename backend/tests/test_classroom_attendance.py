"""Tests for the video room (R9 / F9) and attendance check-in / check-out (R20 / F20).

Run from the backend folder:
    python -m unittest discover tests -v
"""

import os
import unittest
from datetime import datetime, timedelta, timezone

os.environ["DATABASE_NAME"] = "tutornest_test"

from bson import ObjectId  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402
from app.models import database  # noqa: E402
from app.models.class_session import ClassSession  # noqa: E402
from app.models.database import db  # noqa: E402
from app.services.auth_service import _create_session  # noqa: E402

assert db.name == "tutornest_test", "Tests must never run on the real database"


class ClassroomTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = TestClient(app)

    def setUp(self):
        for name in db.list_collection_names():
            db[name].delete_many({})
        database.create_indexes()
        self.teacher, self.teacher_h = self.make_user("Tina", "teacher")
        self.student, self.student_h = self.make_user("Sara", "student")
        self.stranger, self.stranger_h = self.make_user("Sam", "student")
        self.parent, self.parent_h = self.make_user("Pat", "parent")
        database.parent_links_collection.insert_one(
            {"parent_id": self.parent["_id"], "student_id": self.student["_id"], "created_at": datetime.now(timezone.utc)}
        )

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

    def make_class(self, starts_in_minutes, length=30):
        start = datetime.now(timezone.utc) + timedelta(minutes=starts_in_minutes)
        lesson = ClassSession(ObjectId(), self.teacher, self.student, "Physics", None, start, length, 1, 1)
        return str(database.class_sessions_collection.insert_one(lesson.to_document()).inserted_id)

    def post(self, class_id, action, headers):
        return self.client.post(f"/api/attendance/{class_id}/{action}", headers=headers)

    def test_teacher_and_student_get_the_same_hidden_room(self):
        class_id = self.make_class(0)
        first = self.client.post(f"/api/rooms/{class_id}/join", headers=self.teacher_h).json()
        second = self.client.post(f"/api/rooms/{class_id}/join", headers=self.student_h).json()
        self.assertEqual(first["room_name"], second["room_name"])
        self.assertTrue(first["room_name"].startswith("TutorNest-"))
        self.assertNotIn(class_id, first["room_name"])

    def test_only_the_people_in_the_class_can_join(self):
        class_id = self.make_class(0)
        url = f"/api/rooms/{class_id}/join"
        self.assertEqual(self.client.post(url, headers=self.stranger_h).status_code, 404)
        self.assertEqual(self.client.post(url, headers=self.parent_h).status_code, 403)
        self.assertEqual(self.client.post(url).status_code, 401)
        self.assertEqual(self.client.post("/api/rooms/bad-id/join", headers=self.student_h).status_code, 404)

    def test_room_is_closed_long_before_and_after_the_class(self):
        for minutes in (120, -120):
            response = self.client.post(f"/api/rooms/{self.make_class(minutes)}/join", headers=self.student_h)
            self.assertEqual(response.status_code, 400)

    def test_class_is_completed_only_when_both_check_in_and_out(self):
        class_id = self.make_class(-25)   # ends in 5 minutes, so check-out is open
        self.assertEqual(self.post(class_id, "check-in", self.teacher_h).status_code, 200)
        self.assertEqual(self.post(class_id, "check-out", self.teacher_h).status_code, 200)
        half = self.post(class_id, "check-in", self.student_h).json()
        self.assertIsNone(half["completed_at"])
        done = self.post(class_id, "check-out", self.student_h).json()
        self.assertEqual(done["status"], "completed")
        self.assertIsNotNone(done["completed_at"])
        # the class itself stays "scheduled", so the calendar and reviews are unaffected
        self.assertEqual(database.class_sessions_collection.find_one()["status"], "scheduled")

    def test_check_out_needs_check_in_and_the_end_of_class(self):
        ending = self.make_class(-25)
        self.assertEqual(self.post(ending, "check-out", self.student_h).status_code, 400)
        database.class_sessions_collection.delete_many({})
        just_started = self.make_class(0)
        self.assertEqual(self.post(just_started, "check-in", self.student_h).status_code, 200)
        self.assertEqual(self.post(just_started, "check-out", self.student_h).status_code, 400)

    def test_cannot_check_in_twice_or_outside_the_time(self):
        class_id = self.make_class(0)
        self.assertEqual(self.post(class_id, "check-in", self.student_h).status_code, 200)
        self.assertEqual(self.post(class_id, "check-in", self.student_h).status_code, 400)
        database.class_sessions_collection.delete_many({})
        self.assertEqual(self.post(self.make_class(60), "check-in", self.student_h).status_code, 400)

    def test_parent_can_see_but_not_change_attendance(self):
        class_id = self.make_class(0)
        self.post(class_id, "check-in", self.student_h)
        listed = self.client.get("/api/attendance", headers=self.parent_h).json()
        self.assertIsNotNone(listed["classes"][0]["student_check_in"])
        self.assertFalse(listed["classes"][0]["can_check_in"])
        self.assertEqual(self.post(class_id, "check-in", self.parent_h).status_code, 403)
        self.assertEqual(self.client.get("/api/attendance", headers=self.stranger_h).json()["classes"], [])

    def test_past_classes_are_missed_or_incomplete(self):
        self.make_class(-600)
        data = self.client.get("/api/attendance", headers=self.teacher_h).json()
        self.assertEqual(data["summary"]["missed"], 1)


if __name__ == "__main__":
    unittest.main()
