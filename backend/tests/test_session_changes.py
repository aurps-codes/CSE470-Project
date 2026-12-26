"""Tests for cancelling and rescheduling classes and the reliability score (R16 / F16).

Run from the backend folder:
    python -m unittest tests.test_session_changes -v
"""

import unittest
from datetime import datetime, timedelta, timezone

from tests.helpers import ApiTestCase, local_day

from app.models import database


class SessionChangeTests(ApiTestCase):
    def setUp(self):
        super().setUp()
        self.teacher, self.teacher_h = self.make_user("Tina", "teacher", ["Physics"])
        self.student, self.student_h = self.make_user("Sara", "student")
        self.other, self.other_h = self.make_user("Rafi", "student")

    def cancel(self, class_id, headers, reason="I have an exam"):
        return self.client.post(f"/api/sessions/{class_id}/cancel", json={"reason": reason}, headers=headers)

    def move(self, class_id, headers, day=5, time="18:00"):
        body = {"new_date": local_day(day).isoformat(), "new_time": time, "reason": "Family event"}
        return self.client.post(f"/api/sessions/{class_id}/reschedule", json=body, headers=headers)

    def answer(self, class_id, headers, accept):
        url = f"/api/sessions/{class_id}/reschedule/answer"
        return self.client.post(url, json={"accept": accept}, headers=headers)

    def reliability(self, headers):
        return self.client.get("/api/sessions/overview", headers=headers).json()["reliability"]

    def options(self, class_id, headers):
        return self.client.get(f"/api/sessions/{class_id}/options", headers=headers).json()

    # ----- Cancel -----

    def test_cancel_in_time_is_free(self):
        class_id = self.make_class(self.teacher, self.student, 48)
        self.assertFalse(self.options(class_id, self.student_h)["is_late"])
        response = self.cancel(class_id, self.student_h)
        self.assertEqual(response.status_code, 200, response.text)
        lesson = response.json()["lesson"]
        self.assertEqual((lesson["status"], lesson["cancelled_by"], lesson["late_cancel"]), ("cancelled", "student", False))
        self.assertEqual(self.reliability(self.student_h)["score"], 100)
        self.assertEqual(self.cancel(class_id, self.teacher_h).status_code, 400)                # already cancelled

    def test_late_cancellation_lowers_only_the_score_of_the_person_who_cancelled(self):
        class_id = self.make_class(self.teacher, self.student, 5)
        self.assertTrue(self.options(class_id, self.teacher_h)["is_late"])
        self.assertIn("score went down", self.cancel(class_id, self.teacher_h).json()["message"])
        self.assertEqual(self.reliability(self.teacher_h)["score"], 90)
        self.assertEqual(self.reliability(self.student_h)["score"], 100)
        profile = self.client.get(f"/api/reviews/teachers/{self.teacher['_id']}", headers=self.student_h).json()
        self.assertEqual(profile["reliability"]["late_cancellations"], 1)

    def test_cannot_cancel_after_the_room_opens(self):
        for hours in (0.1, -0.5, -30):
            class_id = self.make_class(self.teacher, self.student, hours)
            self.assertEqual(self.cancel(class_id, self.student_h).status_code, 400)

    def test_who_can_cancel_and_reason_is_needed(self):
        class_id = self.make_class(self.teacher, self.student, 48)
        parent, parent_h = self.make_user("Pat", "parent")
        database.parent_links_collection.insert_one({"parent_id": parent["_id"], "student_id": self.student["_id"]})
        self.assertEqual(self.cancel(class_id, self.other_h).status_code, 404)
        self.assertEqual(self.cancel(class_id, parent_h).status_code, 403)
        self.assertEqual(self.cancel("bad-id", self.student_h).status_code, 404)
        self.assertEqual(self.cancel(class_id, self.student_h, "   ").status_code, 422)

    def test_cancelled_time_is_free_again_and_leaves_attendance(self):
        class_id = self.make_class(self.teacher, self.student, 48)
        start = database.class_sessions_collection.find_one({"_id": class_id})["start_at"]
        self.cancel(class_id, self.student_h)
        again = self.make_class(self.teacher, self.other, 48)
        database.class_sessions_collection.update_one({"_id": again}, {"$set": {"start_at": start}})   # same slot
        self.assertEqual(self.client.get("/api/attendance", headers=self.student_h).json()["classes"], [])

    # ----- Reschedule -----

    def test_class_moves_only_after_the_other_person_accepts(self):
        class_id = self.make_class(self.teacher, self.student, 48)
        old = self.options(class_id, self.teacher_h)["lesson"]
        response = self.move(class_id, self.student_h)
        self.assertEqual(response.status_code, 201, response.text)
        self.assertEqual(response.json()["lesson"]["local_date"], old["local_date"])            # not moved yet
        self.assertEqual(self.move(class_id, self.teacher_h).status_code, 400)                  # one request at a time
        self.assertEqual(self.answer(class_id, self.student_h, True).status_code, 403)          # not your own
        waiting = self.client.get("/api/sessions/overview", headers=self.teacher_h).json()["requests"]
        self.assertEqual(waiting[0]["reschedule_request"]["local_start"], "18:00")

        lesson = self.answer(class_id, self.teacher_h, True).json()["lesson"]
        self.assertEqual((lesson["local_date"], lesson["local_start"], lesson["local_end"]),
                         (local_day(5).isoformat(), "18:00", "19:00"))
        self.assertEqual((lesson["reschedule_count"], lesson["reschedule_request"]), (1, None))
        self.assertEqual(self.answer(class_id, self.teacher_h, True).status_code, 404)

    def test_decline_and_take_back(self):
        class_id = self.make_class(self.teacher, self.student, 48)
        self.move(class_id, self.student_h)
        self.assertEqual(self.answer(class_id, self.teacher_h, False).json()["lesson"]["reschedule_count"], 0)
        self.move(class_id, self.student_h)
        url = f"/api/sessions/{class_id}/reschedule"
        self.assertEqual(self.client.delete(url, headers=self.teacher_h).status_code, 403)
        self.assertEqual(self.client.delete(url, headers=self.student_h).status_code, 200)

    def test_reschedule_limits(self):
        late = self.make_class(self.teacher, self.student, 5)
        self.assertEqual(self.move(late, self.student_h).status_code, 400)                      # notice period
        class_id = self.make_class(self.teacher, self.student, 48)
        self.assertEqual(self.move(class_id, self.student_h, day=0).status_code, 400)           # too soon
        self.assertEqual(self.move(class_id, self.student_h, day=90).status_code, 400)          # too far
        for day in (5, 6):
            self.move(class_id, self.student_h, day=day)
            self.assertEqual(self.answer(class_id, self.teacher_h, True).status_code, 200)
        self.assertEqual(self.move(class_id, self.student_h, day=7).status_code, 400)           # moved twice already

    def busy_at(self, teacher, student, day, hour):
        """A one-hour class at a Bangladesh date and hour."""
        class_id = self.make_class(teacher, student, 100)
        date = local_day(day)
        start = datetime(date.year, date.month, date.day, hour - 6, 0, tzinfo=timezone.utc)
        database.class_sessions_collection.update_one(
            {"_id": class_id}, {"$set": {"start_at": start, "end_at": start + timedelta(hours=1)}}
        )
        return class_id

    def test_new_time_must_be_free_for_both(self):
        class_id = self.make_class(self.teacher, self.student, 48)
        self.busy_at(self.teacher, self.other, 5, 18)
        response = self.move(class_id, self.student_h, time="18:30")
        self.assertEqual(response.status_code, 409)
        self.assertEqual(response.json()["detail"], "Tina is not free at this time.")           # no private details
        self.assertIn("You already", self.move(class_id, self.teacher_h, time="18:30").json()["detail"])

    def test_clash_that_appears_while_waiting(self):
        class_id = self.make_class(self.teacher, self.student, 48)
        self.move(class_id, self.student_h)
        self.busy_at(self.teacher, self.other, 5, 18)
        self.assertEqual(self.answer(class_id, self.teacher_h, True).status_code, 409)

    def test_public_holiday_is_shown_as_a_warning(self):
        self.fake_holidays = [{"date": local_day(5).isoformat(), "name": "Test Day", "local_name": "x"}]
        class_id = self.make_class(self.teacher, self.student, 48)
        lesson = self.move(class_id, self.student_h).json()["lesson"]
        self.assertEqual(lesson["reschedule_request"]["holiday_name"], "Test Day")

    def test_cancelling_removes_the_waiting_request(self):
        class_id = self.make_class(self.teacher, self.student, 48)
        self.move(class_id, self.student_h)
        self.cancel(class_id, self.teacher_h)
        self.assertEqual(self.answer(class_id, self.teacher_h, True).status_code, 404)
        self.assertEqual(self.client.get("/api/sessions/overview", headers=self.teacher_h).json()["requests"], [])

    # ----- Reliability score -----

    def test_no_show_lowers_the_score(self):
        self.attended_class(self.teacher, self.student, -48, who=("teacher",))
        self.attended_class(self.teacher, self.student, -72)
        self.assertEqual((self.reliability(self.student_h)["score"], self.reliability(self.student_h)["no_shows"]), (85, 1))
        self.assertEqual(self.reliability(self.teacher_h)["score"], 100)

    def test_running_class_is_not_a_no_show(self):
        self.attended_class(self.teacher, self.student, -0.5, who=("teacher",))
        self.assertEqual(self.reliability(self.student_h)["score"], 100)

    def test_old_mistakes_are_forgotten_and_score_never_goes_below_zero(self):
        class_id = self.make_class(self.teacher, self.student, 5)
        self.cancel(class_id, self.student_h)
        database.class_sessions_collection.update_one(
            {"_id": class_id}, {"$set": {"cancelled_at": datetime.now(timezone.utc) - timedelta(days=91)}}
        )
        self.assertEqual(self.reliability(self.student_h)["score"], 100)
        for number in range(11):
            self.cancel(self.make_class(self.teacher, self.student, 5 + number), self.student_h)
        result = self.reliability(self.student_h)
        self.assertEqual((result["score"], result["label"]), (0, "Low"))

    def test_admin_has_no_class_changes(self):
        _, admin_h = self.make_user("Adam", "admin")
        self.assertEqual(self.client.get("/api/sessions/overview", headers=admin_h).status_code, 403)


if __name__ == "__main__":
    unittest.main()
