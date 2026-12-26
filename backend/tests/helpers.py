"""Shared by Aurpita's tests: test users, classes and a fake NagerAPI.

The tests use the separate database tutornest_test (emptied before every test), so the real
tutornest data is never touched. MongoDB must be running. NagerAPI is never called.
"""

import os
import unittest
from datetime import datetime, timedelta, timezone
from unittest import mock

os.environ["DATABASE_NAME"] = "tutornest_test"   # must be set before the app is imported

from bson import ObjectId  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402
from app.models import database  # noqa: E402
from app.models.class_session import LOCAL_TIMEZONE, ClassSession  # noqa: E402
from app.models.database import db  # noqa: E402
from app.services import holiday_service  # noqa: E402
from app.services.auth_service import _create_session  # noqa: E402

assert db.name == "tutornest_test", "Tests must never run on the real database"


def local_day(days_from_today):
    """A Bangladesh date, days from today."""
    return datetime.now(LOCAL_TIMEZONE).date() + timedelta(days=days_from_today)


class ApiTestCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = TestClient(app)

    def setUp(self):
        for name in db.list_collection_names():
            db[name].delete_many({})
        database.create_indexes()
        holiday_service._last_failure.clear()   # forget NagerAPI failures from earlier tests
        # A fake NagerAPI with no holidays; a test can change self.fake_holidays
        self.fake_holidays = []
        self.nager_calls = 0

        def fake_nager(year, country):
            self.nager_calls += 1
            return [h for h in self.fake_holidays if h["date"].startswith(str(year))]

        patcher = mock.patch.object(holiday_service, "_ask_nager", side_effect=fake_nager)
        patcher.start()
        self.addCleanup(patcher.stop)

    def make_user(self, name, role, subjects=None):
        result = database.users_collection.insert_one(
            {
                "full_name": name,
                "email": f"{name.lower()}@test.com",
                "password_hash": "x",
                "role": role,
                "is_verified": True,
                "verified_subjects": subjects or [],
                "created_at": datetime.now(timezone.utc) - timedelta(days=30),   # not a new account
            }
        )
        user = database.users_collection.find_one({"_id": result.inserted_id})
        return user, {"Authorization": "Bearer " + _create_session(user)}

    def make_class(self, teacher, student, starts_in_hours, booked_days_ago=30, minutes=60):
        """Put a class straight into the database, so it can also be in the past."""
        now = datetime.now(timezone.utc).replace(microsecond=0)
        lesson = ClassSession(
            ObjectId(), teacher, student, "Physics", None, now + timedelta(hours=starts_in_hours), minutes, 1, 1
        )
        lesson.created_at = now - timedelta(days=booked_days_ago)
        return database.class_sessions_collection.insert_one(lesson.to_document()).inserted_id

    def attended_class(self, teacher, student, starts_in_hours=-48, who=("teacher", "student")):
        """A past class. who = the people who checked in and out."""
        class_id = self.make_class(teacher, student, starts_in_hours)
        moment = datetime.now(timezone.utc) + timedelta(hours=starts_in_hours)
        record = {"class_id": class_id, "teacher_id": teacher["_id"], "student_id": student["_id"], "created_at": moment}
        for role in ("teacher", "student"):
            record[role + "_check_in"] = moment if role in who else None
            record[role + "_check_out"] = moment if role in who else None
        record["completed_at"] = moment if len(who) == 2 else None
        database.attendance_collection.insert_one(record)
        return class_id
