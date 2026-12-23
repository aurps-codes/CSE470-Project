"""Tests for the support ticket system (R7 / F7).

Run from the backend folder:
    python -m unittest discover tests -v
"""

import os
import shutil
import tempfile
import unittest
from datetime import datetime, timezone
from unittest import mock

os.environ["DATABASE_NAME"] = "tutornest_test"

from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402
from app.models import database  # noqa: E402
from app.models.database import db  # noqa: E402
from app.services.auth_service import _create_session  # noqa: E402

assert db.name == "tutornest_test", "Tests must never run on the real database"


class SupportTestCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = TestClient(app)

    def setUp(self):
        for name in db.list_collection_names():
            db[name].delete_many({})
        database.create_indexes()

        self.upload_dir = tempfile.mkdtemp()
        patcher = mock.patch("app.config.UPLOAD_DIR", self.upload_dir)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.addCleanup(shutil.rmtree, self.upload_dir, True)

        email_patcher = mock.patch("app.services.email_service.send_support_update_email")
        self.sent_email = email_patcher.start()
        self.addCleanup(email_patcher.stop)

        self.student, self.student_h = self.make_user("Sara", "student")
        self.teacher, self.teacher_h = self.make_user("Tina", "teacher")
        self.admin, self.admin_h = self.make_user("Adam", "admin")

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

    def open_ticket(self, headers=None, files=None, **changes):
        form = {
            "category": "payment",
            "subject": "Payment page keeps loading",
            "description": "I tried to pay my tutor but the page never finishes loading.",
        }
        form.update(changes)
        return self.client.post(
            "/api/support/tickets", data=form, files=files or [], headers=headers or self.student_h
        )

    def unread(self, headers):
        return self.client.get("/api/support/tickets/unread-count", headers=headers).json()["count"]


class CreateTicketTests(SupportTestCase):
    def test_user_opens_ticket_and_sees_it_in_their_list(self):
        response = self.open_ticket()
        self.assertEqual(response.status_code, 201)
        ticket = response.json()
        self.assertEqual(ticket["status"], "open")
        self.assertEqual(ticket["category"], "payment")
        self.assertEqual(ticket["entries"], [])
        self.assertIsNone(ticket["user_email"])

        mine = self.client.get("/api/support/tickets/mine", headers=self.student_h).json()
        self.assertEqual([item["subject"] for item in mine], ["Payment page keeps loading"])

        self.assertEqual(self.client.get("/api/support/tickets/mine", headers=self.teacher_h).json(), [])

    def test_admin_cannot_open_a_ticket(self):
        self.assertEqual(self.open_ticket(headers=self.admin_h).status_code, 403)

    def test_form_is_validated(self):
        self.assertEqual(self.open_ticket(category="weather").status_code, 422)
        self.assertEqual(self.open_ticket(subject="Hi").status_code, 422)
        self.assertEqual(self.open_ticket(description="short").status_code, 422)

    def test_screenshot_is_attached_and_only_owner_and_admin_can_open_it(self):
        files = [("files", ("screen.png", b"\x89PNG fake image", "image/png"))]
        ticket = self.open_ticket(files=files).json()
        self.assertEqual(len(ticket["files"]), 1)
        stored = ticket["files"][0]["stored_name"]
        url = f"/api/support/tickets/{ticket['id']}/files/{stored}"

        self.assertEqual(self.client.get(url, headers=self.student_h).status_code, 200)
        self.assertEqual(self.client.get(url, headers=self.admin_h).status_code, 200)
        self.assertEqual(self.client.get(url, headers=self.teacher_h).status_code, 404)
        self.assertEqual(
            self.client.get(f"/api/support/tickets/{ticket['id']}/files/other.png", headers=self.admin_h).status_code,
            404,
        )

    def test_wrong_file_type_is_rejected(self):
        files = [("files", ("virus.exe", b"MZ", "application/octet-stream"))]
        self.assertEqual(self.open_ticket(files=files).status_code, 400)

    def test_limit_on_unresolved_tickets(self):
        for _ in range(5):
            self.assertEqual(self.open_ticket().status_code, 201)
        self.assertEqual(self.open_ticket().status_code, 409)
        self.assertEqual(self.open_ticket(headers=self.teacher_h).status_code, 201)


class AccessTests(SupportTestCase):
    def test_other_users_cannot_see_or_reply(self):
        ticket_id = self.open_ticket().json()["id"]
        url = f"/api/support/tickets/{ticket_id}"

        self.assertEqual(self.client.get(url, headers=self.teacher_h).status_code, 404)
        self.assertEqual(
            self.client.post(url + "/replies", json={"message": "Me too"}, headers=self.teacher_h).status_code, 404
        )
        self.assertEqual(self.client.get("/api/support/tickets/not-an-id", headers=self.admin_h).status_code, 404)

    def test_only_admin_lists_all_tickets(self):
        self.assertEqual(self.client.get("/api/support/tickets", headers=self.student_h).status_code, 403)


class ConversationTests(SupportTestCase):
    def test_admin_reply_moves_ticket_in_progress_and_notifies_user(self):
        ticket_id = self.open_ticket().json()["id"]
        self.assertEqual(self.unread(self.admin_h), 1)

        admin_view = self.client.get(f"/api/support/tickets/{ticket_id}", headers=self.admin_h).json()
        self.assertEqual(admin_view["user_email"], "sara@test.com")
        self.assertEqual(self.unread(self.admin_h), 0)

        response = self.client.post(
            f"/api/support/tickets/{ticket_id}/replies",
            json={"message": "We are checking the payment gateway."},
            headers=self.admin_h,
        )
        self.assertEqual(response.status_code, 200)
        ticket = response.json()
        self.assertEqual(ticket["status"], "in_progress")
        self.assertEqual(ticket["reply_count"], 1)
        self.assertEqual(ticket["entries"][0]["author_role"], "admin")
        self.assertEqual(ticket["entries"][0]["status"], "in_progress")

        self.sent_email.assert_called_once_with(
            "sara@test.com", "Sara", "Payment page keeps loading", "In progress", "We are checking the payment gateway."
        )

        self.assertEqual(self.unread(self.student_h), 1)
        mine = self.client.get("/api/support/tickets/mine", headers=self.student_h).json()
        self.assertTrue(mine[0]["has_update"])
        self.client.get(f"/api/support/tickets/{ticket_id}", headers=self.student_h)
        self.assertEqual(self.unread(self.student_h), 0)

    def test_admin_can_resolve_while_replying(self):
        ticket_id = self.open_ticket().json()["id"]
        ticket = self.client.post(
            f"/api/support/tickets/{ticket_id}/replies",
            json={"message": "Fixed now, please try again.", "status": "resolved"},
            headers=self.admin_h,
        ).json()
        self.assertEqual(ticket["status"], "resolved")
        self.assertIsNotNone(ticket["resolved_at"])

    def test_user_reply_reopens_a_resolved_ticket(self):
        ticket_id = self.open_ticket().json()["id"]
        self.client.patch(f"/api/support/tickets/{ticket_id}/status", json={"status": "resolved"}, headers=self.admin_h)

        ticket = self.client.post(
            f"/api/support/tickets/{ticket_id}/replies",
            json={"message": "It is broken again."},
            headers=self.student_h,
        ).json()
        self.assertEqual(ticket["status"], "open")
        self.assertIsNone(ticket["resolved_at"])
        self.assertEqual(self.unread(self.admin_h), 1)

    def test_user_cannot_set_status_while_replying(self):
        ticket_id = self.open_ticket().json()["id"]
        response = self.client.post(
            f"/api/support/tickets/{ticket_id}/replies",
            json={"message": "Please hurry", "status": "in_progress"},
            headers=self.student_h,
        )
        self.assertEqual(response.status_code, 403)

    def test_empty_reply_is_rejected(self):
        ticket_id = self.open_ticket().json()["id"]
        response = self.client.post(
            f"/api/support/tickets/{ticket_id}/replies", json={"message": "   "}, headers=self.admin_h
        )
        self.assertEqual(response.status_code, 422)


class StatusTests(SupportTestCase):
    def test_admin_updates_status_and_user_is_notified(self):
        ticket_id = self.open_ticket().json()["id"]
        url = f"/api/support/tickets/{ticket_id}/status"

        ticket = self.client.patch(url, json={"status": "in_progress"}, headers=self.admin_h).json()
        self.assertEqual(ticket["status"], "in_progress")
        self.assertEqual(ticket["entries"][0]["kind"], "status")
        self.sent_email.assert_called_once()

        self.assertEqual(self.client.patch(url, json={"status": "in_progress"}, headers=self.admin_h).status_code, 400)
        self.assertEqual(self.client.patch(url, json={"status": "closed"}, headers=self.admin_h).status_code, 422)

    def test_user_can_only_mark_own_ticket_resolved(self):
        ticket_id = self.open_ticket().json()["id"]
        url = f"/api/support/tickets/{ticket_id}/status"

        self.assertEqual(self.client.patch(url, json={"status": "in_progress"}, headers=self.student_h).status_code, 403)
        response = self.client.patch(url, json={"status": "resolved"}, headers=self.student_h)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["status"], "resolved")
        self.sent_email.assert_not_called()
        self.assertEqual(self.unread(self.admin_h), 1)

    def test_resolving_frees_a_slot_for_a_new_ticket(self):
        ids = [self.open_ticket().json()["id"] for _ in range(5)]
        self.client.patch(f"/api/support/tickets/{ids[0]}/status", json={"status": "resolved"}, headers=self.student_h)
        self.assertEqual(self.open_ticket().status_code, 201)


class AdminListTests(SupportTestCase):
    def test_filters_counts_and_search(self):
        first = self.open_ticket().json()["id"]
        self.open_ticket(headers=self.teacher_h, category="tutor", subject="Student did not join class")
        self.client.patch(f"/api/support/tickets/{first}/status", json={"status": "resolved"}, headers=self.admin_h)

        data = self.client.get("/api/support/tickets", headers=self.admin_h).json()
        self.assertEqual(data["counts"], {"open": 1, "in_progress": 0, "resolved": 1})
        self.assertEqual(len(data["tickets"]), 2)

        open_only = self.client.get("/api/support/tickets?status=open", headers=self.admin_h).json()["tickets"]
        self.assertEqual([t["user_name"] for t in open_only], ["Tina"])

        by_category = self.client.get("/api/support/tickets?category=payment", headers=self.admin_h).json()["tickets"]
        self.assertEqual([t["id"] for t in by_category], [first])

        searched = self.client.get("/api/support/tickets?search=join", headers=self.admin_h).json()["tickets"]
        self.assertEqual([t["subject"] for t in searched], ["Student did not join class"])

        by_email = self.client.get("/api/support/tickets?search=sara@", headers=self.admin_h).json()["tickets"]
        self.assertEqual([t["id"] for t in by_email], [first])

        special = self.client.get("/api/support/tickets?search=(", headers=self.admin_h)
        self.assertEqual(special.status_code, 200)

    def test_admin_dashboard_shows_ticket_numbers_and_queue(self):
        self.open_ticket()
        data = self.client.get("/api/dashboard/admin", headers=self.admin_h).json()
        self.assertEqual(data["stats"]["open_tickets"], 1)
        self.assertEqual(data["support_queue"][0]["subject"], "Payment page keeps loading")
        self.assertTrue(data["support_queue"][0]["has_update"])


if __name__ == "__main__":
    unittest.main()
