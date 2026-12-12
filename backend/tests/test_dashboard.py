"""Tests for the role-based dashboards (R3 / F3).

They use a separate database (tutornest_test) that is emptied before every test,
so the real tutornest data is never touched. MongoDB must be running.

Run from the backend folder:
    python -m unittest discover tests -v
(FastAPI's TestClient needs the httpx package: pip install httpx)
"""

import os
import unittest
from datetime import datetime, timedelta, timezone

os.environ["DATABASE_NAME"] = "tutornest_test"   # must be set before the app is imported

from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402
from app.models import database  # noqa: E402
from app.models.database import db  # noqa: E402
from app.services import match_service  # noqa: E402
from app.services.auth_service import _create_session  # noqa: E402

assert db.name == "tutornest_test", "Tests must never run on the real database"


def make_post(**changes):
    # A valid post document; tests change only the fields they care about
    post = {
        "subject_key": "physics",
        "class_level": "HSC (Class 11-12)",
        "preferred_days": ["Saturday", "Monday"],
        "preferred_time": "Evening",
        "honorarium": 8000,
        "created_at": datetime.now(timezone.utc),
    }
    post.update(changes)
    return post


class MatchScoreTests(unittest.TestCase):
    def test_perfect_match_scores_100(self):
        score, reasons = match_service.score_pair(make_post(), make_post())
        self.assertEqual(score, 100)
        self.assertIn("Within budget", reasons)

    def test_partial_days_and_budget(self):
        request = make_post(preferred_days=["Saturday", "Monday"], honorarium=8000)
        offer = make_post(preferred_days=["Saturday"], honorarium=9000)   # 12.5% over budget
        score, reasons = match_service.score_pair(request, offer)
        self.assertEqual(score, 40 + 20 + 10 + 10 + 5)
        self.assertIn("1 of 2 days match", reasons)
        self.assertIn("Slightly over budget", reasons)

    def test_flexible_time_always_fits(self):
        score, _ = match_service.score_pair(make_post(preferred_time="Morning"), make_post(preferred_time="Flexible"))
        self.assertEqual(score, 100)

    def test_different_subject_loses_subject_points(self):
        score, reasons = match_service.score_pair(make_post(), make_post(subject_key="chemistry"))
        self.assertEqual(score, 60)
        self.assertNotIn("Same subject", reasons)

    def test_teacher_without_offers_scored_on_subject(self):
        score, _ = match_service.best_score_for_request(make_post(), [], ["physics"])
        self.assertEqual(score, 40)

    def test_rank_puts_best_score_first(self):
        good = make_post(name="good")
        weak = make_post(name="weak", class_level="Class 6-8")
        ranked = match_service.rank_by_score([weak, good], lambda p: match_service.score_pair(make_post(), p), 5)
        self.assertEqual([item[0]["name"] for item in ranked], ["good", "weak"])


class DashboardApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = TestClient(app)

    def setUp(self):
        for name in db.list_collection_names():
            db[name].delete_many({})
        database.create_indexes()

    # ----- helpers -----

    def make_user(self, name, role, verified_subjects=None):
        result = database.users_collection.insert_one(
            {
                "full_name": name,
                "email": f"{name.lower()}@test.com",
                "password_hash": "x",
                "role": role,
                "is_verified": True,
                "verified_subjects": verified_subjects or [],
                "created_at": datetime.now(timezone.utc),
            }
        )
        user = database.users_collection.find_one({"_id": result.inserted_id})
        return user, {"Authorization": "Bearer " + _create_session(user)}

    def make_db_post(self, author, post_type, subject="Physics", **changes):
        post = {
            "author_id": author["_id"],
            "author_name": author["full_name"],
            "post_type": post_type,
            "title": f"{subject} tuition",
            "subject": subject,
            "subject_key": subject.lower(),
            "class_level": "HSC (Class 11-12)",
            "number_of_classes": 12,
            "classes_per_week": 3,
            "total_hours": 18,
            "honorarium": 8000,
            "preferred_days": ["Saturday", "Monday"],
            "preferred_time": "Evening",
            "start_date": None,
            "description": None,
            "qualification": "BSc" if post_type == "teacher" else None,
            "experience_years": 2 if post_type == "teacher" else None,
            "created_at": datetime.now(timezone.utc),
        }
        post.update(changes)
        return database.posts_collection.insert_one(post).inserted_id

    # ----- access control -----

    def test_each_dashboard_is_only_for_its_role(self):
        _, student_headers = self.make_user("Sara", "student")
        self.assertEqual(self.client.get("/api/dashboard/student", headers=student_headers).status_code, 200)
        for role in ("teacher", "parent", "admin"):
            response = self.client.get(f"/api/dashboard/{role}", headers=student_headers)
            self.assertEqual(response.status_code, 403, role)

    def test_dashboard_needs_login(self):
        self.assertEqual(self.client.get("/api/dashboard/student").status_code, 401)

    # ----- student -----

    def test_student_sees_best_matching_offer_first(self):
        student, headers = self.make_user("Sara", "student")
        teacher, _ = self.make_user("Tariq", "teacher", ["Physics"])
        self.make_db_post(student, "student")
        weak = self.make_db_post(teacher, "teacher", class_level="Class 6-8", honorarium=20000)
        strong = self.make_db_post(teacher, "teacher")

        data = self.client.get("/api/dashboard/student", headers=headers).json()
        self.assertEqual(data["stats"]["my_requests"], 1)
        self.assertEqual(data["stats"]["matching_offers"], 2)
        self.assertEqual(data["matches"][0]["post"]["id"], str(strong))
        self.assertEqual(data["matches"][0]["score"], 100)
        self.assertEqual(data["matches"][1]["post"]["id"], str(weak))
        self.assertEqual(data["fee_insights"][0]["avg_honorarium"], 14000)
        self.assertEqual(data["fee_insights"][0]["my_average"], 8000)
        self.assertTrue(data["checklist"][0]["done"])

    def test_student_without_requests_sees_newest_offers_unscored(self):
        _, headers = self.make_user("Sara", "student")
        teacher, _ = self.make_user("Tariq", "teacher", ["Physics"])
        self.make_db_post(teacher, "teacher")

        data = self.client.get("/api/dashboard/student", headers=headers).json()
        self.assertEqual(len(data["matches"]), 1)
        self.assertIsNone(data["matches"][0]["score"])

    def test_save_and_unsave_offer(self):
        _, headers = self.make_user("Sara", "student")
        teacher, _ = self.make_user("Tariq", "teacher", ["Physics"])
        offer = str(self.make_db_post(teacher, "teacher"))

        self.assertEqual(self.client.post(f"/api/dashboard/saved/{offer}", headers=headers).status_code, 201)
        self.assertEqual(self.client.post(f"/api/dashboard/saved/{offer}", headers=headers).status_code, 400)
        saved = self.client.get("/api/dashboard/saved", headers=headers).json()
        self.assertEqual([post["id"] for post in saved], [offer])

        self.assertEqual(self.client.delete(f"/api/dashboard/saved/{offer}", headers=headers).status_code, 200)
        self.assertEqual(self.client.get("/api/dashboard/saved", headers=headers).json(), [])

    def test_student_cannot_save_a_student_request(self):
        _, headers = self.make_user("Sara", "student")
        other, _ = self.make_user("Rafi", "student")
        request = str(self.make_db_post(other, "student"))
        response = self.client.post(f"/api/dashboard/saved/{request}", headers=headers)
        self.assertEqual(response.status_code, 400)

    def test_saving_a_missing_post_returns_404(self):
        _, headers = self.make_user("Sara", "student")
        self.assertEqual(self.client.post("/api/dashboard/saved/not-an-id", headers=headers).status_code, 404)

    # ----- teacher -----

    def test_teacher_only_sees_requests_for_verified_subjects(self):
        teacher, headers = self.make_user("Tariq", "teacher", ["Physics"])
        student, _ = self.make_user("Sara", "student")
        physics = self.make_db_post(student, "student", "Physics")
        self.make_db_post(student, "student", "Biology")

        data = self.client.get("/api/dashboard/teacher", headers=headers).json()
        self.assertEqual([m["post"]["id"] for m in data["matches"]], [str(physics)])
        self.assertEqual(data["stats"]["matching_requests"], 1)
        demand = {row["subject"]: row["is_mine"] for row in data["subject_demand"]}
        self.assertEqual(demand, {"Physics": True, "Biology": False})

    # ----- parent -----

    def test_parent_sees_linked_child(self):
        student, student_headers = self.make_user("Sara", "student")
        _, parent_headers = self.make_user("Mona", "parent")
        teacher, _ = self.make_user("Tariq", "teacher", ["Physics"])
        self.make_db_post(student, "student")
        self.make_db_post(teacher, "teacher")

        response = self.client.post(
            "/api/dashboard/student/parents", json={"parent_email": "mona@test.com"}, headers=student_headers
        )
        self.assertEqual(response.status_code, 201)

        data = self.client.get("/api/dashboard/parent", headers=parent_headers).json()
        self.assertEqual(data["stats"]["children"], 1)
        child = data["children"][0]
        self.assertEqual(child["full_name"], "Sara")
        self.assertEqual(child["matching_offers"], 1)
        self.assertEqual(child["top_matches"][0]["score"], 100)

    # ----- admin -----

    def test_admin_totals_and_weekly_charts(self):
        _, headers = self.make_user("Admin", "admin")
        student, _ = self.make_user("Sara", "student")
        teacher, _ = self.make_user("Tariq", "teacher", ["Physics"])
        self.make_db_post(student, "student")
        self.make_db_post(teacher, "teacher")
        old = datetime.now(timezone.utc) - timedelta(days=20)
        self.make_db_post(student, "student", "Chemistry", created_at=old)

        data = self.client.get("/api/dashboard/admin", headers=headers).json()
        self.assertEqual(data["stats"]["total_users"], 3)
        self.assertEqual(data["stats"]["requests"], 2)
        self.assertEqual(len(data["signups_by_week"]), 8)
        self.assertEqual(data["signups_by_week"][-1]["count"], 3)
        self.assertEqual(data["posts_by_week"][-1], {**data["posts_by_week"][-1], "requests": 1, "offers": 1})
        self.assertEqual(sum(week["requests"] for week in data["posts_by_week"]), 2)


def tearDownModule():
    database.client.close()


if __name__ == "__main__":
    unittest.main()
