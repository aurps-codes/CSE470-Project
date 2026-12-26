"""Tests for anonymous reviews and reports (R10 / F10) and admin feedback (R14 / F14).

Run from the backend folder:
    python -m unittest tests.test_reviews -v
"""

import unittest
from datetime import datetime, timedelta, timezone

from tests.helpers import ApiTestCase

from app.models import database
from app.models.review import upgrade_old_reviews


class ReviewTestCase(ApiTestCase):
    def setUp(self):
        super().setUp()
        self.teacher, self.teacher_h = self.make_user("Tina", "teacher", ["Physics"])
        self.teacher2, self.teacher2_h = self.make_user("Tom", "teacher", ["Chemistry"])
        self.student, self.student_h = self.make_user("Sara", "student")
        self.student2, self.student2_h = self.make_user("Rafi", "student")
        self.admin, self.admin_h = self.make_user("Adam", "admin")

    def review(self, headers, rating=5, comment="Explains very clearly.", teacher=None):
        teacher = teacher or self.teacher
        body = {"teacher_id": str(teacher["_id"]), "rating": rating, "comment": comment}
        return self.client.post("/api/reviews", json=body, headers=headers)

    def profile(self, headers, teacher=None):
        teacher = teacher or self.teacher
        response = self.client.get(f"/api/reviews/teachers/{teacher['_id']}", headers=headers)
        self.assertEqual(response.status_code, 200, response.text)
        return response.json()

    def report(self, review_id, headers, reason="fake"):
        return self.client.post(f"/api/reviews/{review_id}/reports", json={"reason": reason}, headers=headers)

    def feedback(self, view="needs_check"):
        response = self.client.get(f"/api/admin/feedback/reviews?view={view}", headers=self.admin_h)
        self.assertEqual(response.status_code, 200, response.text)
        return response.json()

    def decide(self, review, action, reason=None, headers=None):
        body = {"action": action, "reason": reason, "seen_updated_at": review.get("updated_at")}
        url = f"/api/admin/feedback/reviews/{review['id']}/decision"
        return self.client.post(url, json=body, headers=headers or self.admin_h)


class WhoCanReviewTests(ReviewTestCase):
    def test_student_must_have_checked_in(self):
        self.assertFalse(self.profile(self.student_h)["can_review"])
        self.assertEqual(self.review(self.student_h).status_code, 403)

        # A class on the calendar is not enough: the student never came
        self.attended_class(self.teacher, self.student, who=("teacher",))
        self.assertEqual(self.review(self.student_h).status_code, 403)

        self.attended_class(self.teacher, self.student, starts_in_hours=-24, who=("student",))
        self.assertTrue(self.profile(self.student_h)["can_review"])
        self.assertEqual(self.review(self.student_h).status_code, 201)

    def test_one_review_per_teacher_and_valid_stars(self):
        self.attended_class(self.teacher, self.student)
        self.assertEqual(self.review(self.student_h, 6).status_code, 422)
        self.assertEqual(self.review(self.student_h, 0).status_code, 422)
        self.assertEqual(self.review(self.student_h).status_code, 201)
        self.assertEqual(self.review(self.student_h, 3).status_code, 409)

    def test_only_students_review_and_only_teachers_have_profiles(self):
        self.assertEqual(self.review(self.teacher_h).status_code, 403)
        for bad in (self.student["_id"], "not-an-id"):
            self.assertEqual(self.client.get(f"/api/reviews/teachers/{bad}", headers=self.student_h).status_code, 404)

    def test_average_follows_new_edited_and_deleted_reviews(self):
        self.attended_class(self.teacher, self.student)
        self.attended_class(self.teacher, self.student2, starts_in_hours=-72)
        mine = self.review(self.student_h, 5).json()
        self.review(self.student2_h, 4, "")
        data = self.profile(self.teacher_h)
        self.assertEqual((data["average_rating"], data["review_count"]), (4.5, 2))
        self.assertEqual(data["star_counts"][0], {"stars": 5, "count": 1})

        self.client.put(f"/api/reviews/{mine['id']}", json={"rating": 3, "comment": "Changed"}, headers=self.student_h)
        self.assertEqual(self.profile(self.teacher_h)["average_rating"], 3.5)
        self.assertEqual(self.client.delete(f"/api/reviews/{mine['id']}", headers=self.student2_h).status_code, 404)
        self.assertEqual(self.client.delete(f"/api/reviews/{mine['id']}", headers=self.student_h).status_code, 200)
        self.assertEqual(self.profile(self.teacher_h)["average_rating"], 4.0)

    def test_my_teachers_list(self):
        self.attended_class(self.teacher, self.student)
        self.make_class(self.teacher2, self.student, starts_in_hours=-20)   # did not check in
        items = self.client.get("/api/reviews/my-teachers", headers=self.student_h).json()
        self.assertEqual([(i["teacher_name"], i["can_review"]) for i in items], [("Tina", True), ("Tom", False)])


class AnonymousTests(ReviewTestCase):
    def test_nobody_but_the_admin_can_see_who_wrote_it(self):
        self.attended_class(self.teacher, self.student)
        self.review(self.student_h, 2, "Often late.")
        saved = database.reviews_collection.find_one({})
        _, parent_h = self.make_user("Pat", "parent")

        for headers in (self.teacher_h, self.teacher2_h, self.student2_h, parent_h):
            response = self.client.get(f"/api/reviews/teachers/{self.teacher['_id']}", headers=headers)
            self.assertIn("Often late.", response.text)
            self.assertNotIn("Sara", response.text)
            self.assertNotIn(str(self.student["_id"]), response.text)
            self.assertNotIn(str(saved["_id"]), response.text)          # this id contains the time
            review = response.json()["reviews"][0]
            self.assertEqual(set(review), {"id", "rating", "comment", "month", "my_report"})

        self.assertNotIn("student_name", saved)
        self.assertEqual(self.feedback()[0]["student_name"], "Sara")
        for headers in (self.teacher_h, self.student_h):
            self.assertEqual(self.client.get("/api/admin/feedback/reviews", headers=headers).status_code, 403)
            self.assertEqual(self.client.get("/api/admin/feedback/summary", headers=headers).status_code, 403)

    def test_own_review_is_shown_separately(self):
        self.attended_class(self.teacher, self.student)
        self.review(self.student_h)
        mine = self.profile(self.student_h)
        self.assertEqual((mine["my_review"]["rating"], mine["reviews"], mine["review_count"]), (5, [], 1))
        self.assertIsNone(self.profile(self.student2_h)["my_review"])

    def test_student_is_warned_when_the_teacher_has_few_students(self):
        self.attended_class(self.teacher, self.student)
        self.assertTrue(self.profile(self.student_h)["easy_to_guess"])
        for number in range(3):
            student, _ = self.make_user(f"Student{number}", "student")
            self.attended_class(self.teacher, student, starts_in_hours=-50 - number)
        self.assertFalse(self.profile(self.student_h)["easy_to_guess"])

    def test_contact_details_and_own_name_are_refused(self):
        self.attended_class(self.teacher, self.student)
        for text in ("Call me 01712-345678", "Call ০১৭১২৩৪৫৬৭৮", "mail me a@b.com", "See www.better.com", "I am SARA, thanks!"):
            self.assertEqual(self.review(self.student_h, 5, text).status_code, 400, text)
        self.assertEqual(self.review(self.student_h, 5, "Tina miss took 24 classes in 2026.").status_code, 201)

    def test_name_shared_with_the_teacher_is_allowed(self):
        teacher, _ = self.make_user("Karim Hasan", "teacher")
        student, headers = self.make_user("Hasan Ali", "student")
        self.attended_class(teacher, student)
        self.assertEqual(self.review(headers, 5, "Hasan sir is great", teacher).status_code, 201)

    def test_old_reviews_are_upgraded_once(self):
        database.reviews_collection.insert_one(
            {"student_id": self.student["_id"], "student_name": "Sara", "teacher_id": self.teacher["_id"], "rating": 1,
             "comment": "Bad", "created_at": datetime.now(timezone.utc), "updated_at": None}
        )
        upgrade_old_reviews()
        first = database.reviews_collection.find_one({})
        upgrade_old_reviews()
        self.assertEqual(database.reviews_collection.find_one({}), first)
        self.assertNotIn("student_name", first)
        self.assertEqual(self.profile(self.teacher_h)["reviews"][0]["comment"], "Bad")
        self.assertEqual(len(self.feedback()), 1)


class FakeReviewTests(ReviewTestCase):
    def flags(self):
        return self.feedback("all")[0]["flags"]

    def test_normal_review_has_no_flags(self):
        self.attended_class(self.teacher, self.student)
        self.review(self.student_h)
        self.assertEqual(self.flags(), [])
        self.assertEqual(self.feedback(), [])

    def test_copied_text(self):
        text = "Worst teacher ever, do not waste your money."
        self.attended_class(self.teacher, self.student)
        self.attended_class(self.teacher2, self.student, starts_in_hours=-60)
        self.review(self.student_h, 5, text)
        self.review(self.student_h, 5, text.upper() + "!!", self.teacher2)
        self.assertEqual(self.flags(), ["Same text as another review"])

    def test_many_reviews_in_one_day(self):
        for number in range(3):
            student, headers = self.make_user(f"Fan{number}", "student")
            self.attended_class(self.teacher, student, starts_in_hours=-50 - number)
            self.review(headers, 5, f"Great class number {number}")
        self.assertEqual(self.flags(), ["Many reviews for this teacher in one day"])
        self.assertEqual(len(self.feedback()), 1)

    def test_new_account_referral_and_unfinished_class(self):
        database.users_collection.update_one(
            {"_id": self.student["_id"]},
            {"$set": {"created_at": datetime.now(timezone.utc) - timedelta(hours=5), "referred_by": self.teacher["_id"]}},
        )
        self.attended_class(self.teacher, self.student, who=("student",))
        self.review(self.student_h, 5, "You idiot")
        self.assertEqual(
            self.flags(),
            ["Rude words", "Student account is very new", "Teacher and student are linked by a referral code",
             "No completed class with this teacher yet"],
        )


class ReportAndDecisionTests(ReviewTestCase):
    def setUp(self):
        super().setUp()
        self.attended_class(self.teacher, self.student)
        self.attended_class(self.teacher, self.student2, starts_in_hours=-72)
        self.mine = self.review(self.student_h, 4, "Good but often late").json()
        self.review(self.student2_h, 2, "Not for me")
        self.first = [r for r in self.feedback("all") if r["student_name"] == "Sara"][0]

    def test_report_goes_to_the_admin_and_review_stays_visible(self):
        self.assertEqual(self.report(self.mine["id"], self.teacher_h).status_code, 201)
        self.assertEqual(self.report(self.mine["id"], self.teacher_h).status_code, 409)        # twice
        self.assertEqual(self.report(self.mine["id"], self.student_h).status_code, 400)        # own review
        self.assertEqual(self.report(self.mine["id"], self.admin_h).status_code, 403)
        self.assertEqual(self.report("no-such-id", self.teacher_h).status_code, 404)

        data = self.profile(self.teacher_h)
        self.assertEqual(data["review_count"], 2)
        reported = [r for r in data["reviews"] if r["id"] == self.mine["id"]][0]
        self.assertEqual(reported["my_report"], "open")
        waiting = [r for r in self.feedback() if r["id"] == self.mine["id"]][0]
        self.assertEqual(waiting["reports"][0]["reporter_name"], "Tina")
        # The student cannot delete the evidence
        self.assertEqual(self.client.delete(f"/api/reviews/{self.mine['id']}", headers=self.student_h).status_code, 409)

    def test_hidden_review_is_not_shown_and_not_counted(self):
        self.report(self.mine["id"], self.teacher_h)
        self.assertEqual(self.decide(self.first, "hide").status_code, 400)                     # reason needed
        response = self.decide(self.first, "hide", "This class never happened")
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json()["reports"][0]["status"], "accepted")

        data = self.profile(self.teacher_h)
        self.assertEqual((data["review_count"], data["average_rating"]), (1, 2.0))
        # The student sees why, and cannot get around it
        own = self.profile(self.student_h)
        self.assertEqual(own["my_review"]["hidden_reason"], "This class never happened")
        self.assertFalse(own["can_review"])
        url = f"/api/reviews/{self.mine['id']}"
        self.assertEqual(self.client.put(url, json={"rating": 5}, headers=self.student_h).status_code, 403)
        self.assertEqual(self.client.delete(url, headers=self.student_h).status_code, 403)
        self.assertEqual(self.review(self.student_h).status_code, 409)
        # The admin can change their mind
        self.decide(self.first, "keep")
        self.assertEqual(self.profile(self.teacher_h)["review_count"], 2)

    def test_kept_review_can_be_reported_again_only_after_an_edit(self):
        self.report(self.mine["id"], self.teacher_h)
        self.assertEqual(self.decide(self.first, "keep").status_code, 200)
        self.assertNotIn(self.mine["id"], [r["id"] for r in self.feedback()])
        self.assertEqual(self.report(self.mine["id"], self.teacher_h).status_code, 409)

        self.client.put(f"/api/reviews/{self.mine['id']}", json={"rating": 1, "comment": "Liar"}, headers=self.student_h)
        self.assertEqual(self.report(self.mine["id"], self.teacher_h).status_code, 201)
        waiting = [r for r in self.feedback() if r["id"] == self.mine["id"]][0]
        self.assertEqual(waiting["history"][0]["comment"], "Good but often late")

    def test_admin_cannot_decide_about_an_old_version(self):
        self.client.put(f"/api/reviews/{self.mine['id']}", json={"rating": 5, "comment": "New"}, headers=self.student_h)
        self.assertEqual(self.decide(self.first, "hide", "Rude words").status_code, 409)
        newest = [r for r in self.feedback("all") if r["id"] == self.mine["id"]][0]
        self.assertEqual(self.decide(newest, "hide", "Rude words").status_code, 200)

    def test_editing_does_not_remove_a_review_from_the_admins_list(self):
        self.report(self.mine["id"], self.teacher_h)
        self.client.put(f"/api/reviews/{self.mine['id']}", json={"rating": 5, "comment": "Nice"}, headers=self.student_h)
        self.assertIn(self.mine["id"], [r["id"] for r in self.feedback()])

    def test_only_the_admin_decides(self):
        self.assertEqual(self.decide(self.first, "hide", "I do not like it", self.teacher_h).status_code, 403)

    def test_summary(self):
        self.review(self.student_h, 5, "Great", self.teacher2)                                  # no class: refused
        data = self.client.get("/api/admin/feedback/summary", headers=self.admin_h).json()
        self.assertEqual(data["average_rating"], 3.0)
        self.assertEqual(data["counts"], {"all": 2, "needs_check": 1, "negative": 1, "hidden": 0})
        self.assertEqual(len(data["teachers"]), 1)
        self.assertEqual((data["teachers"][0]["negative_count"], data["teachers"][0]["low_average"]), (1, False))
        self.assertEqual(len(self.feedback("negative")), 1)
        only = self.client.get(f"/api/admin/feedback/reviews?view=all&teacher_id={self.teacher2['_id']}", headers=self.admin_h)
        self.assertEqual(only.json(), [])


if __name__ == "__main__":
    unittest.main()
