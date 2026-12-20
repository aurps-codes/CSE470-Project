"""Tests for homework (R2 / F2, with file attachments) and the chatbot (R12 / F12).

They use the separate database tutornest_test (emptied before every test), so the real
tutornest data is never touched. MongoDB must be running. The AI API is never called:
the tests replace it with a fake one.

Run from the backend folder:
    python -m unittest discover tests -v
"""

import os
import shutil
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from unittest import mock

os.environ["DATABASE_NAME"] = "tutornest_test"   # must be set before the app is imported

from fastapi.testclient import TestClient  # noqa: E402

from app.controllers import chatbot_controller  # noqa: E402
from app.main import app  # noqa: E402
from app.models import database  # noqa: E402
from app.models.database import db  # noqa: E402
from app.models.faq import seed_default_faqs  # noqa: E402
from app.services.auth_service import _create_session  # noqa: E402

assert db.name == "tutornest_test", "Tests must never run on the real database"


def in_days(days):
    return (datetime.now(timezone.utc).date() + timedelta(days=days)).isoformat()


class ApiTestCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = TestClient(app)

    def setUp(self):
        for name in db.list_collection_names():
            db[name].delete_many({})
        database.create_indexes()
        seed_default_faqs()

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


class HomeworkTests(ApiTestCase):
    def setUp(self):
        super().setUp()
        self.teacher, self.teacher_h = self.make_user("Tina", "teacher")
        self.student, self.student_h = self.make_user("Sara", "student")

    def assign(self, **changes):
        body = {
            "student_email": "sara@test.com",
            "title": "Chapter 3 problems",
            "description": "Solve questions 1 to 5.",
            "due_date": in_days(3),
            "max_score": 20,
        }
        body.update(changes)
        return self.client.post("/api/homework", json=body, headers=self.teacher_h)

    def test_teacher_assigns_and_student_sees_it(self):
        response = self.assign()
        self.assertEqual(response.status_code, 201)
        self.assertIsNone(response.json()["submission"])

        listed = self.client.get("/api/homework", headers=self.student_h).json()
        self.assertEqual([item["title"] for item in listed], ["Chapter 3 problems"])
        self.assertEqual(listed[0]["teacher_name"], "Tina")

    def test_only_teachers_can_assign(self):
        body = {"student_email": "sara@test.com", "title": "abc", "description": "abc", "due_date": in_days(2)}
        self.assertEqual(self.client.post("/api/homework", json=body, headers=self.student_h).status_code, 403)

    def test_assign_checks_student_and_due_date(self):
        self.assertEqual(self.assign(student_email="nobody@test.com").status_code, 404)
        self.assertEqual(self.assign(student_email="tina@test.com").status_code, 404)   # a teacher, not a student
        self.assertEqual(self.assign(due_date=in_days(-1)).status_code, 400)

    def test_submit_then_mark(self):
        homework_id = self.assign().json()["id"]

        response = self.client.post(
            f"/api/homework/{homework_id}/submit", json={"answer": "x = 4"}, headers=self.student_h
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["submission"]["answer"], "x = 4")
        self.assertFalse(response.json()["submission"]["is_late"])

        response = self.client.post(
            f"/api/homework/{homework_id}/mark", json={"score": 17.5, "feedback": "Good"}, headers=self.teacher_h
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["submission"]["score"], 17.5)
        self.assertEqual(response.json()["submission"]["feedback"], "Good")

        # after marking, the answer is locked
        response = self.client.post(
            f"/api/homework/{homework_id}/submit", json={"answer": "changed"}, headers=self.student_h
        )
        self.assertEqual(response.status_code, 400)

    def test_student_can_change_answer_until_marked(self):
        homework_id = self.assign().json()["id"]
        for answer in ("first", "second"):
            self.client.post(f"/api/homework/{homework_id}/submit", json={"answer": answer}, headers=self.student_h)
        self.assertEqual(database.submissions_collection.count_documents({}), 1)
        listed = self.client.get("/api/homework", headers=self.student_h).json()
        self.assertEqual(listed[0]["submission"]["answer"], "second")

    def test_late_submission_is_flagged(self):
        homework_id = self.assign().json()["id"]
        database.homework_collection.update_one({}, {"$set": {"due_date": in_days(-1)}})
        response = self.client.post(
            f"/api/homework/{homework_id}/submit", json={"answer": "sorry"}, headers=self.student_h
        )
        self.assertTrue(response.json()["submission"]["is_late"])

    def test_mark_rules(self):
        homework_id = self.assign().json()["id"]
        mark = lambda score, headers=self.teacher_h: self.client.post(  # noqa: E731
            f"/api/homework/{homework_id}/mark", json={"score": score}, headers=headers
        )
        self.assertEqual(mark(10).status_code, 400)   # nothing submitted yet

        self.client.post(f"/api/homework/{homework_id}/submit", json={"answer": "a"}, headers=self.student_h)
        self.assertEqual(mark(21).status_code, 400)   # above max_score (20)
        self.assertEqual(mark(-1).status_code, 422)   # negative
        self.assertEqual(mark(10, self.student_h).status_code, 403)   # students cannot mark

        _, other_teacher_h = self.make_user("Omar", "teacher")
        self.assertEqual(mark(10, other_teacher_h).status_code, 403)   # not their homework
        self.assertEqual(mark(10).status_code, 200)

    def test_other_students_cannot_see_or_submit(self):
        homework_id = self.assign().json()["id"]
        _, other_h = self.make_user("Sam", "student")
        self.assertEqual(self.client.get(f"/api/homework/{homework_id}", headers=other_h).status_code, 404)
        self.assertEqual(self.client.get("/api/homework", headers=other_h).json(), [])
        response = self.client.post(f"/api/homework/{homework_id}/submit", json={"answer": "a"}, headers=other_h)
        self.assertEqual(response.status_code, 403)

    def test_parent_sees_only_linked_children(self):
        parent, parent_h = self.make_user("Pam", "parent")
        _, other_student_h = self.make_user("Sam", "student")
        self.assign()
        self.assertEqual(self.client.get("/api/homework", headers=parent_h).json(), [])   # not linked yet

        database.parent_links_collection.insert_one(
            {"parent_id": parent["_id"], "student_id": self.student["_id"], "created_at": datetime.now(timezone.utc)}
        )
        self.assertEqual(len(self.client.get("/api/homework", headers=parent_h).json()), 1)

        # a parent can only read: no submitting, marking or assigning
        homework_id = self.client.get("/api/homework", headers=parent_h).json()[0]["id"]
        self.assertEqual(self.client.get(f"/api/homework/{homework_id}", headers=parent_h).status_code, 200)
        self.assertEqual(
            self.client.post(f"/api/homework/{homework_id}/submit", json={"answer": "a"}, headers=parent_h).status_code, 403
        )
        self.assertEqual(
            self.client.post(f"/api/homework/{homework_id}/mark", json={"score": 1}, headers=parent_h).status_code, 403
        )

    def test_teacher_deletes_own_homework(self):
        homework_id = self.assign().json()["id"]
        self.client.post(f"/api/homework/{homework_id}/submit", json={"answer": "a"}, headers=self.student_h)
        self.assertEqual(self.client.delete(f"/api/homework/{homework_id}", headers=self.student_h).status_code, 403)
        self.assertEqual(self.client.delete(f"/api/homework/{homework_id}", headers=self.teacher_h).status_code, 200)
        self.assertEqual(database.homework_collection.count_documents({}), 0)
        self.assertEqual(database.submissions_collection.count_documents({}), 0)

    def test_needs_login_and_valid_id(self):
        self.assertEqual(self.client.get("/api/homework").status_code, 401)
        self.assertEqual(self.client.get("/api/homework/not-an-id", headers=self.student_h).status_code, 404)


class HomeworkFileTests(ApiTestCase):
    """Optional PDF/PNG/JPG attachments on the teacher's assignment and the student's answer."""

    PDF = b"%PDF-1.4 question sheet"
    PNG = b"\x89PNG\r\n\x1a\n fake image"

    def setUp(self):
        super().setUp()
        # Uploaded files go to a temporary folder, never to the real backend/uploads
        self.upload_dir = tempfile.mkdtemp()
        patcher = mock.patch("app.config.UPLOAD_DIR", self.upload_dir)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.addCleanup(shutil.rmtree, self.upload_dir, True)

        self.teacher, self.teacher_h = self.make_user("Tina", "teacher")
        self.student, self.student_h = self.make_user("Sara", "student")
        self.parent, self.parent_h = self.make_user("Pam", "parent")
        database.parent_links_collection.insert_one(
            {"parent_id": self.parent["_id"], "student_id": self.student["_id"], "created_at": datetime.now(timezone.utc)}
        )
        self.stranger_student_h = self.make_user("Sam", "student")[1]
        self.stranger_teacher_h = self.make_user("Omar", "teacher")[1]
        self.stranger_parent_h = self.make_user("Paul", "parent")[1]

    def stored_files(self):
        return os.listdir(self.upload_dir)

    def assign(self, files=(), **changes):
        data = {
            "student_email": "sara@test.com",
            "title": "Worksheet 1",
            "description": "Solve the attached worksheet.",
            "due_date": in_days(3),
            "max_score": "20",
        }
        data.update(changes)
        parts = [("files", (name, content, "application/octet-stream")) for name, content in files]
        return self.client.post("/api/homework", data=data, files=parts or None, headers=self.teacher_h)

    def submit(self, homework_id, answer="", files=(), headers=None):
        parts = [("files", (name, content, "application/octet-stream")) for name, content in files]
        return self.client.post(
            f"/api/homework/{homework_id}/submit",
            data={"answer": answer},
            files=parts or None,
            headers=headers or self.student_h,
        )

    def download(self, homework_id, stored_name, headers):
        return self.client.get(f"/api/homework/{homework_id}/files/{stored_name}", headers=headers)

    # ----- teacher attachments -----

    def test_teacher_attaches_files(self):
        response = self.assign(files=[("sheet.pdf", self.PDF), ("diagram.PNG", self.PNG)])
        self.assertEqual(response.status_code, 201)
        files = response.json()["files"]
        self.assertEqual([f["original_name"] for f in files], ["sheet.pdf", "diagram.PNG"])
        self.assertEqual(len(self.stored_files()), 2)
        # saved under a random name, not the name the teacher chose
        self.assertNotIn("sheet.pdf", self.stored_files())

        listed = self.client.get("/api/homework", headers=self.student_h).json()
        self.assertEqual(len(listed[0]["files"]), 2)

    def test_assign_without_files_still_works(self):
        for response in (
            self.assign(),   # multipart form, no file
            self.client.post(   # plain JSON
                "/api/homework",
                json={"student_email": "sara@test.com", "title": "Plain", "description": "Text only", "due_date": in_days(2)},
                headers=self.teacher_h,
            ),
        ):
            self.assertEqual(response.status_code, 201)
            self.assertEqual(response.json()["files"], [])
        self.assertEqual(self.stored_files(), [])

    def test_form_validation_errors_look_like_normal_ones(self):
        response = self.assign(title="x")   # too short
        self.assertEqual(response.status_code, 422)
        self.assertEqual(response.json()["detail"][0]["loc"][-1], "title")

    # ----- student attachments -----

    def test_student_attaches_files_with_text(self):
        homework_id = self.assign().json()["id"]
        response = self.submit(homework_id, "See my photo", [("answer.jpg", self.PNG), ("work.pdf", self.PDF)])
        self.assertEqual(response.status_code, 200)
        submission = response.json()["submission"]
        self.assertEqual(submission["answer"], "See my photo")
        self.assertEqual([f["original_name"] for f in submission["files"]], ["answer.jpg", "work.pdf"])

    def test_file_only_submission_is_allowed(self):
        homework_id = self.assign().json()["id"]
        response = self.submit(homework_id, "", [("answer.pdf", self.PDF)])
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["submission"]["answer"], "")
        self.assertEqual(len(response.json()["submission"]["files"]), 1)

    def test_empty_submission_is_rejected(self):
        homework_id = self.assign().json()["id"]
        self.assertEqual(self.submit(homework_id, "").status_code, 400)   # form, nothing
        self.assertEqual(self.submit(homework_id, "   ").status_code, 400)   # only spaces
        json_response = self.client.post(f"/api/homework/{homework_id}/submit", json={"answer": ""}, headers=self.student_h)
        self.assertEqual(json_response.status_code, 400)
        self.assertEqual(database.submissions_collection.count_documents({}), 0)

    def test_changing_the_answer_keeps_or_replaces_files(self):
        homework_id = self.assign().json()["id"]
        first = self.submit(homework_id, "v1", [("a.pdf", self.PDF)]).json()["submission"]["files"]

        # text-only change: the old file stays
        second = self.submit(homework_id, "v2").json()["submission"]
        self.assertEqual(second["answer"], "v2")
        self.assertEqual(second["files"], first)
        self.assertEqual(len(self.stored_files()), 1)

        # new file: it replaces the old one, which is removed from the disk
        third = self.submit(homework_id, "v3", [("b.png", self.PNG)]).json()["submission"]
        self.assertEqual([f["original_name"] for f in third["files"]], ["b.png"])
        self.assertEqual(self.stored_files(), [third["files"][0]["stored_name"]])

    def test_marked_homework_cannot_get_new_files(self):
        homework_id = self.assign().json()["id"]
        self.submit(homework_id, "done")
        self.client.post(f"/api/homework/{homework_id}/mark", json={"score": 5}, headers=self.teacher_h)
        self.assertEqual(self.submit(homework_id, "late edit", [("x.pdf", self.PDF)]).status_code, 400)
        self.assertEqual(self.stored_files(), [])

    # ----- invalid files -----

    def test_wrong_type_is_rejected_and_nothing_is_saved(self):
        response = self.assign(files=[("ok.pdf", self.PDF), ("virus.exe", b"MZ data")])
        self.assertEqual(response.status_code, 400)
        self.assertIn("PDF, PNG and JPG", response.json()["detail"])
        self.assertEqual(database.homework_collection.count_documents({}), 0)
        self.assertEqual(self.stored_files(), [])

        homework_id = self.assign().json()["id"]
        self.assertEqual(self.submit(homework_id, "x", [("notes.docx", b"data")]).status_code, 400)
        self.assertEqual(self.stored_files(), [])

    def test_too_big_too_many_and_empty_files_are_rejected(self):
        too_big = b"0" * (5 * 1024 * 1024 + 1)
        self.assertEqual(self.assign(files=[("big.pdf", too_big)]).status_code, 400)
        exactly_5mb = b"0" * (5 * 1024 * 1024)
        self.assertEqual(self.assign(files=[("fits.pdf", exactly_5mb)]).status_code, 201)

        six = [(f"f{i}.pdf", self.PDF) for i in range(6)]
        self.assertEqual(self.assign(files=six).status_code, 400)
        five = [(f"f{i}.pdf", self.PDF) for i in range(5)]
        self.assertEqual(self.assign(files=five).status_code, 201)

        self.assertEqual(self.assign(files=[("empty.pdf", b"")]).status_code, 400)

        homework_id = self.assign().json()["id"]
        self.assertEqual(self.submit(homework_id, "x", [("big.png", too_big)]).status_code, 400)
        self.assertEqual(self.submit(homework_id, "x", six).status_code, 400)

    # ----- who can download -----

    def test_download_permissions(self):
        homework = self.assign(files=[("question.pdf", self.PDF)]).json()
        homework_id = homework["id"]
        question = homework["files"][0]["stored_name"]
        answer = self.submit(homework_id, "see file", [("answer.png", self.PNG)]).json()["submission"]["files"][0]["stored_name"]

        # the assigning teacher, the assigned student and a linked parent can open both files
        for headers in (self.teacher_h, self.student_h, self.parent_h):
            response = self.download(homework_id, question, headers)
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.content, self.PDF)
            self.assertIn("question.pdf", response.headers["content-disposition"])
            response = self.download(homework_id, answer, headers)
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.content, self.PNG)

        # everybody else is refused, for both files
        for headers in (self.stranger_student_h, self.stranger_teacher_h, self.stranger_parent_h):
            self.assertEqual(self.download(homework_id, question, headers).status_code, 404)
            self.assertEqual(self.download(homework_id, answer, headers).status_code, 404)

        # not logged in
        self.assertEqual(self.client.get(f"/api/homework/{homework_id}/files/{question}").status_code, 401)

    def test_only_saved_file_names_can_be_downloaded(self):
        homework_id = self.assign(files=[("question.pdf", self.PDF)]).json()["id"]
        other_id = self.assign(files=[("other.pdf", self.PDF)]).json()["id"]
        other_file = self.client.get(f"/api/homework/{other_id}", headers=self.teacher_h).json()["files"][0]["stored_name"]

        for name in ("nothing.pdf", "..%2Fapp%2Fconfig.py", other_file):   # unknown, path trick, another homework's file
            self.assertEqual(self.download(homework_id, name, self.teacher_h).status_code, 404, name)
        self.assertEqual(self.download("not-an-id", "x.pdf", self.teacher_h).status_code, 404)

    def test_parent_cannot_upload(self):
        homework_id = self.assign().json()["id"]
        self.assertEqual(self.submit(homework_id, "hi", [("a.pdf", self.PDF)], self.parent_h).status_code, 403)
        self.assertEqual(self.stored_files(), [])

    def test_deleting_homework_removes_its_files(self):
        homework_id = self.assign(files=[("q.pdf", self.PDF)]).json()["id"]
        self.submit(homework_id, "", [("a.pdf", self.PDF)])
        self.assertEqual(len(self.stored_files()), 2)
        self.client.delete(f"/api/homework/{homework_id}", headers=self.teacher_h)
        self.assertEqual(self.stored_files(), [])

    # ----- Verify a Course still behaves the same (it shares the file helper) -----

    def test_course_verification_uploads_still_work(self):
        def send(files):
            parts = [("files", (name, content, "application/octet-stream")) for name, content in files]
            return self.client.post(
                "/api/course-verifications", data={"subject": "Physics"}, files=parts or None, headers=self.teacher_h
            )

        self.assertEqual(send([]).status_code, 422)   # the files field is required there
        self.assertEqual(send([("virus.exe", b"MZ")]).status_code, 400)
        self.assertEqual(send([("empty.pdf", b"")]).status_code, 400)
        response = send([("cert.pdf", self.PDF)])
        self.assertEqual(response.status_code, 201)

        stored = response.json()["files"][0]["stored_name"]
        request_id = response.json()["id"]
        url = f"/api/course-verifications/{request_id}/files/{stored}"
        self.assertEqual(self.client.get(url, headers=self.teacher_h).content, self.PDF)
        self.assertEqual(self.client.get(url, headers=self.stranger_teacher_h).status_code, 403)


class ChatbotTests(ApiTestCase):
    def setUp(self):
        super().setUp()
        self.student, self.student_h = self.make_user("Sara", "student")

    def ask(self, message, headers=None):
        return self.client.post("/api/chatbot/message", json={"message": message}, headers=headers or self.student_h)

    def test_defaults_faqs_are_seeded_once(self):
        count = database.faqs_collection.count_documents({})
        self.assertGreater(count, 0)
        seed_default_faqs()
        self.assertEqual(database.faqs_collection.count_documents({}), count)

    @mock.patch("app.services.ai_service.ask_ai", return_value="Click Register.")
    def test_ai_reply_is_returned_and_saved(self, fake_ai):
        response = self.ask("How do I sign up?")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["reply"], "Click Register.")

        prompt = fake_ai.call_args[0][0]
        self.assertIn("How do I register?", prompt)   # the FAQs are given to the AI as context
        self.assertIn("student", prompt)

        history = self.client.get("/api/chatbot/history", headers=self.student_h).json()
        self.assertEqual([(m["question"], m["reply"]) for m in history], [("How do I sign up?", "Click Register.")])

    @mock.patch("app.services.ai_service.ask_ai", return_value=None)
    def test_faq_backup_when_ai_is_unavailable(self, _):
        reply = self.ask("How do I post a tuition request?").json()["reply"]
        self.assertIn("New request", reply)

    @mock.patch("app.services.ai_service.ask_ai", return_value=None)
    def test_unknown_question_suggests_support(self, _):
        reply = self.ask("What is the weather on Mars?").json()["reply"]
        self.assertEqual(reply, chatbot_controller.SUPPORT_REPLY)

    def test_without_api_key_the_ai_is_skipped(self):
        with mock.patch("app.config.GEMINI_API_KEY", ""), mock.patch("app.config.GROQ_API_KEY", ""):
            from app.services import ai_service
            self.assertIsNone(ai_service.ask_ai("prompt", "question"))

    def test_failing_ai_call_returns_none(self):
        from app.services import ai_service
        with mock.patch("app.config.GEMINI_API_KEY", "key"), mock.patch("app.config.AI_PROVIDER", "gemini"), \
                mock.patch("app.services.ai_service._post_json", side_effect=OSError("network down")):
            self.assertIsNone(ai_service.ask_ai("prompt", "question"))

    def test_gemini_and_groq_replies_are_read(self):
        from app.services import ai_service
        gemini = {"candidates": [{"content": {"parts": [{"text": " Hi from Gemini "}]}}]}
        groq = {"choices": [{"message": {"content": "Hi from Groq"}}]}
        with mock.patch("app.config.GEMINI_API_KEY", "key"), mock.patch("app.config.GROQ_API_KEY", "key"):
            with mock.patch("app.config.AI_PROVIDER", "gemini"), mock.patch("app.services.ai_service._post_json", return_value=gemini):
                self.assertEqual(ai_service.ask_ai("p", "q"), "Hi from Gemini")
            with mock.patch("app.config.AI_PROVIDER", "groq"), mock.patch("app.services.ai_service._post_json", return_value=groq):
                self.assertEqual(ai_service.ask_ai("p", "q"), "Hi from Groq")

    @mock.patch("app.services.ai_service.ask_ai", return_value="ok")
    def test_roles_and_validation(self, _):
        for role in ("teacher", "parent"):
            _, headers = self.make_user(role.title(), role)
            self.assertEqual(self.ask("hello", headers).status_code, 200, role)
        _, admin_h = self.make_user("Root", "admin")
        self.assertEqual(self.ask("hello", admin_h).status_code, 403)
        self.assertEqual(self.client.post("/api/chatbot/message", json={"message": "hi"}).status_code, 401)
        self.assertEqual(self.ask("").status_code, 422)
        self.assertEqual(self.ask("x" * 501).status_code, 422)

    @mock.patch("app.services.ai_service.ask_ai", return_value="ok")
    def test_history_is_private_and_can_be_cleared(self, _):
        _, other_h = self.make_user("Sam", "student")
        self.ask("one")
        self.ask("two", other_h)
        mine = self.client.get("/api/chatbot/history", headers=self.student_h).json()
        self.assertEqual([m["question"] for m in mine], ["one"])

        self.client.delete("/api/chatbot/history", headers=self.student_h)
        self.assertEqual(self.client.get("/api/chatbot/history", headers=self.student_h).json(), [])
        self.assertEqual(len(self.client.get("/api/chatbot/history", headers=other_h).json()), 1)


if __name__ == "__main__":
    unittest.main()
