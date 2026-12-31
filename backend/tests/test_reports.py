"""Tests for the parent progress reports (R17 / F17).

They use the separate database tutornest_test (emptied before every test), so the real
tutornest data is never touched. MongoDB must be running. No email is really sent:
the tests replace the sending function with a fake one.

Run from the backend folder:
    python -m unittest discover tests -v
"""

import os
import unittest
from datetime import date, datetime, time, timedelta, timezone
from unittest import mock

os.environ["DATABASE_NAME"] = "tutornest_test"

from bson import ObjectId  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.controllers import report_controller  # noqa: E402
from app.main import app  # noqa: E402
from app.models import database  # noqa: E402
from app.models.class_session import LOCAL_TIMEZONE  # noqa: E402
from app.models.database import db  # noqa: E402
from app.services.auth_service import _create_session  # noqa: E402

assert db.name == "tutornest_test", "Tests must never run on the real database"

TODAY = date(2026, 12, 30)   # "today" in these tests: the period is 16-31 December


def moment(day, hour=10):
    return datetime.combine(day, time(hour), LOCAL_TIMEZONE).astimezone(timezone.utc)


class ReportTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = TestClient(app)

    def setUp(self):
        for name in db.list_collection_names():
            db[name].delete_many({})
        database.create_indexes()

        today = mock.patch("app.controllers.report_controller._local_today", return_value=TODAY)
        today.start()
        self.addCleanup(today.stop)
        email = mock.patch("app.services.email_service.send_progress_report_email", return_value="sent")
        self.send = email.start()
        self.addCleanup(email.stop)

        self.parent, self.parent_h = self.make_user("Pina", "parent")
        self.student, self.student_h = self.make_user("Sara", "student")
        self.teacher, _ = self.make_user("Tariq", "teacher")
        self.link(self.parent, self.student)

    # ----- helpers -----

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

    def link(self, parent, student, on=date(2026, 12, 1)):
        database.parent_links_collection.insert_one(
            {"parent_id": parent["_id"], "student_id": student["_id"], "created_at": moment(on)}
        )

    def make_class(self, day, checked_in):
        start = moment(day)
        class_id = database.class_sessions_collection.insert_one(
            {
                "series_id": ObjectId(), "teacher_id": self.teacher["_id"], "teacher_name": "Tariq",
                "student_id": self.student["_id"], "student_name": "Sara", "subject": "Physics",
                "note": None, "start_at": start, "end_at": start + timedelta(minutes=90),
                "duration_minutes": 90, "class_number": 1, "series_size": 1, "status": "scheduled",
                "created_at": start,
            }
        ).inserted_id
        if checked_in:
            database.attendance_collection.insert_one(
                {"class_id": class_id, "student_check_in": start, "completed_at": None}
            )

    def make_homework(self, title, due, score=None, submitted_on=None):
        homework_id = database.homework_collection.insert_one(
            {
                "teacher_id": self.teacher["_id"], "teacher_name": "Tariq",
                "student_id": self.student["_id"], "student_name": "Sara", "title": title,
                "description": "Do it", "due_date": due.isoformat(), "max_score": 20, "files": [],
                "created_at": moment(due - timedelta(days=2)),
            }
        ).inserted_id
        if submitted_on:
            database.submissions_collection.insert_one(
                {
                    "homework_id": homework_id, "student_id": self.student["_id"], "answer": "done",
                    "files": [], "is_late": submitted_on > due, "submitted_at": moment(submitted_on),
                    "score": score, "feedback": "Good \u2013 \u09ad\u09be\u09b2\u09cb" if score else None,
                    "marked_at": moment(submitted_on) if score else None,
                }
            )

    def generate(self, headers=None, period="current", student=None):
        return self.client.post(
            "/api/reports/generate",
            json={"student_id": str((student or self.student)["_id"]), "period": period},
            headers=headers or self.parent_h,
        )

    # ----- content -----

    def test_report_collects_the_period(self):
        self.make_class(date(2026, 12, 17), checked_in=True)
        self.make_class(date(2026, 12, 18), checked_in=False)
        self.make_class(date(2026, 12, 10), checked_in=True)                  # earlier period
        self.make_homework("Waves", date(2026, 12, 20), score=15, submitted_on=date(2026, 12, 21))
        self.make_homework("Optics", date(2026, 12, 22))                      # never handed in
        self.make_homework("Old", date(2026, 12, 8), score=20, submitted_on=date(2026, 12, 8))

        response = self.generate()
        self.assertEqual(response.status_code, 200, response.text)
        report = response.json()["report"]
        self.assertEqual((report["period_start"], report["period_end"]), ("2026-12-16", "2026-12-31"))
        summary = report["summary"]
        self.assertEqual(
            (summary["classes_total"], summary["classes_attended"], summary["classes_missed"]), (2, 1, 1)
        )
        self.assertEqual(summary["attendance_percent"], 50)
        self.assertEqual(summary["hours_attended"], 1.5)
        self.assertEqual(
            (summary["homework_total"], summary["homework_late"], summary["homework_missing"]), (2, 1, 1)
        )
        self.assertEqual(summary["average_score_percent"], 75)
        self.assertEqual([h["title"] for h in report["homework"]], ["Waves", "Optics"])

    def test_previous_period_and_empty_report(self):
        report = self.generate(period="previous").json()["report"]
        self.assertEqual((report["period_start"], report["period_end"]), ("2026-12-01", "2026-12-15"))
        self.assertIsNone(report["summary"]["attendance_percent"])
        self.assertIsNone(report["summary"]["average_score_percent"])

    def test_generating_again_updates_the_same_report(self):
        first = self.generate().json()["report"]
        self.make_class(date(2026, 12, 17), checked_in=True)
        second = self.generate().json()["report"]
        self.assertEqual(first["id"], second["id"])
        self.assertEqual(second["summary"]["classes_total"], 1)
        self.assertEqual(db["reports"].count_documents({}), 1)

    def test_list_tells_which_periods_can_be_generated(self):
        periods = self.client.get("/api/reports", headers=self.parent_h).json()["periods"]
        self.assertEqual(periods["current"], {"start": "2026-12-16", "end": "2026-12-31"})
        self.assertEqual(periods["previous"], {"start": "2026-12-01", "end": "2026-12-15"})

    def test_opening_the_page_shows_the_latest_data_without_email(self):
        def listed():
            reports = self.client.get("/api/reports", headers=self.parent_h).json()["reports"]
            return {report["period_start"]: report["summary"] for report in reports}

        self.assertEqual(sorted(listed()), ["2026-12-01", "2026-12-16"])
        self.make_class(date(2026, 12, 17), checked_in=True)
        # Homework of the last half-month that is marked later
        self.make_homework("Waves", date(2026, 12, 14), score=15, submitted_on=date(2026, 12, 18))
        latest = listed()
        self.assertEqual(latest["2026-12-16"]["classes_total"], 1)
        self.assertEqual(latest["2026-12-01"]["average_score_percent"], 75)
        self.assertEqual(db["reports"].count_documents({}), 2)   # updated, not added
        self.send.assert_not_called()

    def test_opening_the_page_leaves_older_reports_as_saved(self):
        self.client.get("/api/reports", headers=self.parent_h)
        with mock.patch("app.controllers.report_controller._local_today", return_value=date(2027, 1, 2)):
            self.make_class(date(2026, 12, 10), checked_in=True)   # in what is now an older period
            reports = self.client.get("/api/reports", headers=self.parent_h).json()["reports"]
        older = next(r for r in reports if r["period_start"] == "2026-12-01")
        self.assertEqual(older["summary"]["classes_total"], 0)

    # ----- email and PDF -----

    def test_generate_emails_the_parent_with_a_pdf(self):
        self.make_homework("Waves", date(2026, 12, 20), score=15, submitted_on=date(2026, 12, 19))
        response = self.generate()
        self.assertEqual(response.json()["email_status"], "sent")
        to_email, subject, _, pdf, name = self.send.call_args.args
        self.assertEqual(to_email, "pina@test.com")
        self.assertIn("Sara", subject)
        self.assertTrue(pdf.startswith(b"%PDF"))
        self.assertTrue(name.endswith(".pdf"))

    def test_failed_email_is_reported_but_report_is_kept(self):
        self.send.return_value = "failed"
        response = self.generate()
        self.assertEqual(response.json()["email_status"], "failed")
        self.assertEqual(db["reports"].count_documents({}), 1)

    def test_download_and_email_again(self):
        report_id = self.generate().json()["report"]["id"]
        download = self.client.get(f"/api/reports/{report_id}/pdf", headers=self.parent_h)
        self.assertEqual(download.headers["content-type"], "application/pdf")
        self.assertTrue(download.content.startswith(b"%PDF"))
        again = self.client.post(f"/api/reports/{report_id}/email", headers=self.parent_h)
        self.assertEqual(again.status_code, 200)
        self.assertEqual(self.send.call_count, 2)

    # ----- access -----

    def test_only_the_linked_parent_sees_a_report(self):
        report_id = self.generate().json()["report"]["id"]
        _, other_h = self.make_user("Omar", "parent")
        self.assertEqual(self.client.get("/api/reports", headers=other_h).json()["reports"], [])
        self.assertEqual(self.client.get(f"/api/reports/{report_id}/pdf", headers=other_h).status_code, 404)
        self.assertEqual(self.client.post(f"/api/reports/{report_id}/email", headers=other_h).status_code, 404)
        self.assertEqual(self.generate(headers=other_h).status_code, 404)
        self.assertEqual(self.client.get("/api/reports", headers=self.student_h).status_code, 403)

    def test_unlinking_removes_access(self):
        report_id = self.generate().json()["report"]["id"]
        database.parent_links_collection.delete_many({})
        self.assertEqual(self.client.get(f"/api/reports/{report_id}/pdf", headers=self.parent_h).status_code, 404)

    # ----- automatic reports -----

    def test_automatic_report_is_sent_once_per_parent(self):
        second, _ = self.make_user("Paul", "parent")
        self.link(second, self.student)

        self.assertEqual(report_controller.send_due_reports(), 2)
        self.assertEqual(report_controller.send_due_reports(), 0)
        self.assertEqual(self.send.call_count, 2)
        stored = db["reports"].find_one()
        self.assertEqual(stored["period_start"], "2026-12-01")   # the last finished period

    def test_automatic_report_is_retried_after_a_failure(self):
        self.send.return_value = "failed"
        self.assertEqual(report_controller.send_due_reports(), 0)
        self.send.return_value = "sent"
        self.assertEqual(report_controller.send_due_reports(), 1)

    def test_no_automatic_report_for_a_period_before_the_link(self):
        database.parent_links_collection.delete_many({})
        self.link(self.parent, self.student, on=date(2026, 12, 20))
        self.assertEqual(report_controller.send_due_reports(), 0)
        self.send.assert_not_called()

    def test_periods(self):
        period = report_controller._period_of
        self.assertEqual(period(date(2027, 2, 16)), (date(2027, 2, 16), date(2027, 2, 28)))
        self.assertEqual(
            report_controller._previous_period(date(2027, 1, 1)), (date(2026, 12, 16), date(2026, 12, 31))
        )


if __name__ == "__main__":
    unittest.main()
