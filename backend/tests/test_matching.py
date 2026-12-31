"""Tests for filtering listings and tuition matching (R6 / F6).

They use the separate database tutornest_test (emptied before every test), so the real
tutornest data is never touched. MongoDB must be running.

Run from the backend folder:
    python -m unittest discover tests -v
"""

import os
import unittest
from datetime import datetime, timezone

os.environ["DATABASE_NAME"] = "tutornest_test"   # must be set before the app is imported

from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402
from app.models import database  # noqa: E402
from app.models.database import db  # noqa: E402
from app.services.auth_service import _create_session  # noqa: E402


class MatchingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = TestClient(app)

    def setUp(self):
        for name in db.list_collection_names():
            db[name].delete_many({})
        database.create_indexes()
        self.sara, self.sara_headers = self.make_user("Sara", "student")
        self.rafi, self.rafi_headers = self.make_user("Rafi", "student")
        self.tariq, self.tariq_headers = self.make_user("Tariq", "teacher", ["Physics"])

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

    def make_post(self, author, post_type, subject="Physics", honorarium=8000):
        # No "status" field on purpose: this is how posts saved before F6 look
        return str(database.posts_collection.insert_one(
            {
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
                "honorarium": honorarium,
                "preferred_days": ["Saturday"],
                "preferred_time": "Evening",
                "start_date": None,
                "description": None,
                "qualification": "BSc" if post_type == "teacher" else None,
                "experience_years": 2 if post_type == "teacher" else None,
                "created_at": datetime.now(timezone.utc),
            }
        ).inserted_id)

    def act(self, post_id, action, headers):
        return self.client.post(f"/api/posts/{post_id}/{action}", headers=headers)

    def see(self, post_id, headers):
        return self.client.get(f"/api/posts/{post_id}", headers=headers).json()

    def listed(self, query):
        response = self.client.get("/api/posts?" + query, headers=self.sara_headers)
        self.assertEqual(response.status_code, 200, response.text)
        return {post["id"] for post in response.json()}

    # ----- filtering -----

    def test_filter_by_subject_and_amount(self):
        math = self.make_post(self.sara, "student", "Higher Math", 5000)
        physics = self.make_post(self.tariq, "teacher", "Physics", 9000)

        self.assertEqual(self.listed("subject=math"), {math})
        self.assertEqual(self.listed("min_amount=6000"), {physics})
        self.assertEqual(self.listed("max_amount=5000"), {math})
        self.assertEqual(self.listed("subject=physics&max_amount=8000"), set())
        self.assertEqual(self.listed("subject=.*"), set())   # plain text, not a pattern
        self.assertEqual(self.listed("post_type=teacher&min_amount=1"), {physics})

    def test_minimum_above_maximum_is_refused(self):
        response = self.client.get("/api/posts?min_amount=9&max_amount=1", headers=self.sara_headers)
        self.assertEqual(response.status_code, 400)

    # ----- a student applies to an offer -----

    def test_apply_then_accept(self):
        offer = self.make_post(self.tariq, "teacher")

        response = self.act(offer, "apply", self.sara_headers)
        self.assertEqual(response.json()["my_status"], "pending")
        self.assertIsNone(response.json()["matched_email"])          # not shared before accepting
        self.assertEqual(self.see(offer, self.tariq_headers)["matched_name"], "Sara")
        self.assertEqual(self.act(offer, "apply", self.rafi_headers).status_code, 409)   # reserved

        response = self.act(offer, "accept", self.tariq_headers)
        self.assertEqual(response.json()["status"], "accepted")
        self.assertEqual(response.json()["matched_email"], "sara@test.com")
        self.assertEqual(self.see(offer, self.sara_headers)["matched_email"], "tariq@test.com")

        outsider = self.see(offer, self.rafi_headers)
        self.assertEqual(outsider["status"], "accepted")
        self.assertIsNone(outsider["matched_name"])
        self.assertIsNone(outsider["matched_email"])

    def test_declined_offer_opens_again_for_others(self):
        offer = self.make_post(self.tariq, "teacher")
        self.act(offer, "apply", self.sara_headers)

        self.assertEqual(self.act(offer, "decline", self.tariq_headers).status_code, 200)
        self.assertEqual(self.see(offer, self.sara_headers)["my_status"], "rejected")
        self.assertEqual(self.act(offer, "apply", self.sara_headers).status_code, 409)
        self.assertEqual(self.act(offer, "apply", self.rafi_headers).status_code, 200)

    def test_only_the_owner_answers_an_application(self):
        offer = self.make_post(self.tariq, "teacher")
        self.act(offer, "apply", self.sara_headers)
        _, other_headers = self.make_user("Mitu", "teacher", ["Physics"])
        self.assertEqual(self.act(offer, "accept", other_headers).status_code, 403)

    # ----- a teacher answers a request -----

    def test_verified_teacher_accepts_matching_request(self):
        request = self.make_post(self.sara, "student", "physics")   # other capital letters

        response = self.act(request, "accept", self.tariq_headers)
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json()["matched_email"], "sara@test.com")
        self.assertEqual(self.see(request, self.sara_headers)["matched_name"], "Tariq")

    def test_unverified_teacher_is_blocked(self):
        request = self.make_post(self.sara, "student")
        _, headers = self.make_user("New", "teacher")

        response = self.act(request, "accept", headers)
        self.assertEqual(response.status_code, 403)
        self.assertIn("not verified", response.json()["detail"])
        self.assertEqual(self.see(request, self.sara_headers)["status"], "open")

    def test_wrong_subject_is_blocked(self):
        request = self.make_post(self.sara, "student", "Chemistry")

        response = self.act(request, "accept", self.tariq_headers)
        self.assertEqual(response.status_code, 403)
        self.assertIn('"Chemistry"', response.json()["detail"])
        self.assertIn("Physics", response.json()["detail"])

    def test_one_teacher_declining_keeps_request_open(self):
        request = self.make_post(self.sara, "student")
        _, other_headers = self.make_user("Mitu", "teacher", ["Physics"])

        self.assertEqual(self.act(request, "decline", self.tariq_headers).status_code, 200)
        self.assertEqual(self.see(request, self.tariq_headers)["my_status"], "rejected")
        self.assertEqual(self.act(request, "accept", self.tariq_headers).status_code, 409)
        self.assertEqual(self.act(request, "accept", other_headers).status_code, 200)

    def test_a_taken_request_cannot_be_accepted_again(self):
        request = self.make_post(self.sara, "student")
        _, other_headers = self.make_user("Mitu", "teacher", ["Physics"])
        self.act(request, "accept", self.tariq_headers)
        self.assertEqual(self.act(request, "accept", other_headers).status_code, 409)

    # ----- matched tuitions and the public list -----

    def matched(self, headers):
        response = self.client.get("/api/posts/matched", headers=headers)
        self.assertEqual(response.status_code, 200, response.text)
        return response.json()

    def test_matched_posts_leave_the_public_list_for_everyone(self):
        offer = self.make_post(self.tariq, "teacher")
        request = self.make_post(self.sara, "student")

        self.act(offer, "apply", self.rafi_headers)
        self.assertEqual(self.listed("limit=50"), {offer, request})    # pending is not matched yet
        self.act(offer, "accept", self.tariq_headers)
        self.act(request, "accept", self.tariq_headers)

        for headers in (self.sara_headers, self.rafi_headers, self.tariq_headers):
            for query in ("", "?involved=true", "?subject=physics"):
                self.assertEqual(self.client.get("/api/posts" + query, headers=headers).json(), [])

    def test_only_the_two_matched_people_see_a_matched_tuition(self):
        offer = self.make_post(self.tariq, "teacher")        # Rafi takes the offer
        request = self.make_post(self.sara, "student")       # Tariq takes Sara's request
        self.make_post(self.sara, "student")                 # stays open
        self.act(offer, "apply", self.rafi_headers)
        self.assertEqual(self.matched(self.rafi_headers), [])          # still pending
        self.act(offer, "accept", self.tariq_headers)
        self.act(request, "accept", self.tariq_headers)

        self.assertEqual({post["id"] for post in self.matched(self.tariq_headers)}, {offer, request})

        [sara] = self.matched(self.sara_headers)
        self.assertEqual(
            (sara["id"], sara["matched_name"], sara["matched_email"]), (request, "Tariq", "tariq@test.com")
        )
        [rafi] = self.matched(self.rafi_headers)
        self.assertEqual((rafi["id"], rafi["matched_email"]), (offer, "tariq@test.com"))

        _, other_headers = self.make_user("Mitu", "teacher", ["Physics"])
        self.assertEqual(self.matched(other_headers), [])
        _, parent_headers = self.make_user("Pina", "parent")
        self.assertEqual(self.client.get("/api/posts/matched", headers=parent_headers).status_code, 403)

    # ----- roles and "my applications" -----

    def test_each_action_is_only_for_its_role(self):
        offer = self.make_post(self.tariq, "teacher")
        request = self.make_post(self.sara, "student")
        self.assertEqual(self.act(offer, "apply", self.tariq_headers).status_code, 403)
        self.assertEqual(self.act(request, "accept", self.rafi_headers).status_code, 403)
        self.assertEqual(self.act(request, "apply", self.rafi_headers).status_code, 400)

    def test_involved_shows_only_my_matches(self):
        offer = self.make_post(self.tariq, "teacher")
        self.make_post(self.rafi, "student")
        self.act(offer, "apply", self.sara_headers)
        self.assertEqual(self.listed("involved=true"), {offer})


if __name__ == "__main__":
    unittest.main()
