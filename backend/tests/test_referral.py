"""Tests for referral codes and discount credits (R15 / F15).

Run from the backend folder:
    python -m unittest discover tests -v
"""

import os
import unittest
from datetime import datetime, timezone
from unittest import mock

os.environ["DATABASE_NAME"] = "tutornest_test"

from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402
from app.models import database  # noqa: E402
from app.models.database import db  # noqa: E402
from app.services import referral_service  # noqa: E402
from app.services.auth_service import _create_session  # noqa: E402

assert db.name == "tutornest_test", "Tests must never run on the real database"


class ReferralTestCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = TestClient(app)

    def setUp(self):
        for name in db.list_collection_names():
            db[name].delete_many({})
        database.create_indexes()

        self.sent_codes = {}
        patcher = mock.patch(
            "app.services.email_service.send_otp_email",
            side_effect=lambda email, code, purpose: self.sent_codes.__setitem__(email, code),
        )
        patcher.start()
        self.addCleanup(patcher.stop)

        self.referrer, self.referrer_h = self.make_user("Rajesh Saha", "teacher")

    def make_user(self, name, role):
        result = database.users_collection.insert_one(
            {
                "full_name": name,
                "email": f"{name.split()[0].lower()}@test.com",
                "password_hash": "x",
                "role": role,
                "is_verified": True,
                "verified_subjects": [],
                "created_at": datetime.now(timezone.utc),
            }
        )
        user = database.users_collection.find_one({"_id": result.inserted_id})
        return user, {"Authorization": "Bearer " + _create_session(user)}

    def code_of(self, headers):
        return self.client.get("/api/referrals/me", headers=headers).json()["code"]

    def sign_up(self, email, role="student", referral_code=None):
        body = {"full_name": "Sara Khan", "email": email, "password": "password123", "role": role}
        if referral_code is not None:
            body["referral_code"] = referral_code
        response = self.client.post("/api/auth/signup", json=body)
        if response.status_code != 201:
            return response, None
        verified = self.client.post(
            "/api/auth/verify-otp", json={"email": email, "otp": self.sent_codes[email], "purpose": "signup"}
        )
        return response, {"Authorization": "Bearer " + verified.json()["token"]}

    def user_id(self, email):
        return database.users_collection.find_one({"email": email})["_id"]


class CodeTests(ReferralTestCase):
    def test_every_student_and_teacher_gets_one_stable_code(self):
        first = self.client.get("/api/referrals/me", headers=self.referrer_h).json()
        self.assertRegex(first["code"], r"^RAJE[A-Z2-9]{4}$")
        self.assertTrue(first["share_link"].endswith("/register?ref=" + first["code"]))
        self.assertEqual(first["balance"], 0)
        self.assertEqual(first["referrals"], [])
        self.assertIsNone(first["referred_by"])
        self.assertEqual(self.code_of(self.referrer_h), first["code"])

    def test_parents_and_admins_have_no_referral_page(self):
        _, parent_h = self.make_user("Mona Parent", "parent")
        _, admin_h = self.make_user("Adam Admin", "admin")
        self.assertEqual(self.client.get("/api/referrals/me", headers=parent_h).status_code, 403)
        self.assertEqual(self.client.get("/api/referrals/me", headers=admin_h).status_code, 403)

    def test_code_check_is_case_insensitive_and_shows_first_name(self):
        code = self.code_of(self.referrer_h)
        response = self.client.get(f"/api/referrals/codes/{code.lower()}")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"code": code, "referrer_name": "Rajesh", "credit_amount": 200})
        self.assertEqual(self.client.get("/api/referrals/codes/NOPE1234").status_code, 404)

    def test_name_without_latin_letters_still_gets_a_code(self):
        user, headers = self.make_user("রাজেশ", "student")
        self.assertRegex(self.code_of(headers), r"^TN[A-Z2-9]{4}$")


class SignupTests(ReferralTestCase):
    def test_signup_with_code_creates_a_pending_referral(self):
        code = self.code_of(self.referrer_h)
        response, sara_h = self.sign_up("sara@test.com", referral_code=" " + code.lower() + " ")
        self.assertEqual(response.status_code, 201)

        mine = self.client.get("/api/referrals/me", headers=self.referrer_h).json()
        self.assertEqual(mine["invited"], 1)
        self.assertEqual(mine["pending"], 1)
        self.assertEqual(mine["referrals"][0]["referred_name"], "Sara Khan")
        self.assertEqual(mine["referrals"][0]["status"], "pending")

        sara = self.client.get("/api/referrals/me", headers=sara_h).json()
        self.assertEqual(sara["referred_by"], {"name": "Rajesh Saha", "status": "pending"})

    def test_referral_is_only_recorded_after_the_email_is_verified(self):
        code = self.code_of(self.referrer_h)
        body = {"full_name": "Sara Khan", "email": "sara@test.com", "password": "password123",
                "role": "student", "referral_code": code}
        self.assertEqual(self.client.post("/api/auth/signup", json=body).status_code, 201)
        self.assertEqual(self.client.get("/api/referrals/me", headers=self.referrer_h).json()["invited"], 0)

    def test_signup_with_unknown_code_is_rejected(self):
        response, _ = self.sign_up("sara@test.com", referral_code="WRONG123")
        self.assertEqual(response.status_code, 404)
        self.assertIsNone(database.users_collection.find_one({"email": "sara@test.com"}))

    def test_parent_cannot_use_a_code(self):
        response, _ = self.sign_up("mona@test.com", role="parent", referral_code=self.code_of(self.referrer_h))
        self.assertEqual(response.status_code, 400)

    def test_signup_without_code_still_works(self):
        response, headers = self.sign_up("sara@test.com")
        self.assertEqual(response.status_code, 201)
        self.assertIsNone(self.client.get("/api/referrals/me", headers=headers).json()["referred_by"])

    def test_code_of_an_unverified_account_is_not_valid(self):
        code = self.code_of(self.referrer_h)
        database.users_collection.update_one({"_id": self.referrer["_id"]}, {"$set": {"is_verified": False}})
        self.assertEqual(self.client.get(f"/api/referrals/codes/{code}").status_code, 404)


class RewardTests(ReferralTestCase):
    def setUp(self):
        super().setUp()
        _, self.sara_h = self.sign_up("sara@test.com", referral_code=self.code_of(self.referrer_h))
        self.sara_id = self.user_id("sara@test.com")

    def test_first_payment_gives_both_users_a_credit_once(self):
        self.assertTrue(referral_service.reward_first_payment(self.sara_id))
        self.assertFalse(referral_service.reward_first_payment(self.sara_id))

        rajesh = self.client.get("/api/referrals/me", headers=self.referrer_h).json()
        self.assertEqual(rajesh["balance"], 200)
        self.assertEqual(rajesh["rewarded"], 1)
        self.assertEqual(rajesh["referrals"][0]["status"], "rewarded")
        self.assertEqual(rajesh["referrals"][0]["credit_amount"], 200)
        self.assertIn("Sara Khan", rajesh["credits"][0]["description"])

        sara = self.client.get("/api/referrals/me", headers=self.sara_h).json()
        self.assertEqual(sara["balance"], 200)
        self.assertEqual(sara["referred_by"]["status"], "rewarded")
        self.assertIn("Rajesh Saha", sara["credits"][0]["description"])

    def test_payment_by_a_user_without_referral_gives_nothing(self):
        self.assertFalse(referral_service.reward_first_payment(self.referrer["_id"]))

    def test_credit_is_used_oldest_first_and_never_below_zero(self):
        referral_service.reward_first_payment(self.sara_id)
        database.discount_credits_collection.insert_one(
            {"user_id": self.sara_id, "amount": 50, "remaining": 50, "description": "Extra",
             "referral_id": None, "created_at": datetime.now(timezone.utc), "last_used_at": None}
        )

        self.assertEqual(referral_service.apply_credit(self.sara_id, 120), 120)
        self.assertEqual(referral_service.apply_credit(self.sara_id, 500), 130)
        self.assertEqual(referral_service.apply_credit(self.sara_id, 100), 0)

        sara = self.client.get("/api/referrals/me", headers=self.sara_h).json()
        self.assertEqual(sara["balance"], 0)
        self.assertEqual(sara["total_earned"], 250)

    def test_demo_first_payment_only_when_enabled(self):
        url = "/api/referrals/demo/first-payment"
        with mock.patch("app.config.DEMO_TOOLS_ENABLED", False):
            self.assertEqual(self.client.post(url, headers=self.sara_h).status_code, 404)

        with mock.patch("app.config.DEMO_TOOLS_ENABLED", True):
            response = self.client.post(url, headers=self.sara_h)
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.json()["balance"], 200)
            self.assertEqual(self.client.post(url, headers=self.sara_h).status_code, 400)
            self.assertEqual(self.client.post(url, headers=self.referrer_h).status_code, 400)


if __name__ == "__main__":
    unittest.main()
