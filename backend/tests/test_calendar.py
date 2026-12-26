"""Tests for class scheduling (R18 / F18).

Run from the backend folder:
    python -m unittest tests.test_calendar -v
"""

import unittest
from datetime import datetime, timedelta, timezone
from unittest import mock

from tests.helpers import ApiTestCase, local_day

from app.models import database
from app.models.class_session import LOCAL_TIMEZONE
from app.services import holiday_service


class CalendarTests(ApiTestCase):
    def setUp(self):
        super().setUp()
        self.teacher, self.teacher_h = self.make_user("Tina", "teacher", ["Physics", "Higher Math"])
        self.teacher2, self.teacher2_h = self.make_user("Tom", "teacher", ["Chemistry"])
        self.student, self.student_h = self.make_user("Sara", "student")
        self.student2, self.student2_h = self.make_user("Rafi", "student")

    def body(self, **changes):
        data = {
            "student_email": "sara@test.com",
            "subject": "Physics",
            "first_date": local_day(3).isoformat(),
            "start_time": "17:00",
            "duration_minutes": 60,
            "weeks": 4,
            "skip_holidays": True,
        }
        data.update(changes)
        return data

    def schedule(self, headers=None, **changes):
        return self.client.post("/api/calendar/schedules", json=self.body(**changes), headers=headers or self.teacher_h)

    def answer(self, series_id, accept=True, headers=None, reason=None):
        url = f"/api/calendar/schedules/{series_id}/answer"
        return self.client.post(url, json={"accept": accept, "reason": reason}, headers=headers or self.student_h)

    def schedule_accepted(self, **changes):
        """A schedule the student has already accepted. Returns its series_id."""
        response = self.schedule(**changes)
        self.assertEqual(response.status_code, 201, response.text)
        series_id = response.json()["series_id"]
        student_h = self.student2_h if changes.get("student_email") == "rafi@test.com" else self.student_h
        self.assertEqual(self.answer(series_id, headers=student_h).status_code, 200)
        return series_id

    def waiting(self, headers):
        return self.client.get("/api/sessions/overview", headers=headers).json()["schedule_requests"]

    def calendar(self, headers, days=60):
        start, end = local_day(0).isoformat(), local_day(days).isoformat()
        return self.client.get(f"/api/calendar?start={start}&end={end}", headers=headers)

    def test_teacher_schedules_weekly_classes_and_student_sees_them(self):
        response = self.schedule()
        self.assertEqual(response.status_code, 201, response.text)
        data = response.json()
        self.assertEqual(len(data["classes"]), 4)
        self.assertEqual(data["message"], "Request for 4 classes sent to Sara.")

        dates = [item["local_date"] for item in data["classes"]]
        self.assertEqual(dates, [local_day(3 + 7 * week).isoformat() for week in range(4)])
        self.assertEqual(len(set(item["series_id"] for item in data["classes"])), 1)

        student_view = self.calendar(self.student_h).json()
        self.assertEqual(len(student_view["classes"]), 4)
        self.assertEqual(student_view["classes"][0]["teacher_name"], "Tina")
        self.assertEqual(student_view["timezone"], "Asia/Dhaka")

    def test_times_are_bangladesh_time_and_saved_in_utc(self):
        self.schedule(weeks=1)
        saved = database.class_sessions_collection.find_one({})
        self.assertEqual(saved["start_at"].astimezone(timezone.utc).hour, 11)   # 17:00 in Dhaka = 11:00 UTC
        item = self.calendar(self.teacher_h).json()["classes"][0]
        self.assertEqual((item["local_start"], item["local_end"]), ("17:00", "18:00"))

    def test_only_verified_subjects_can_be_scheduled(self):
        response = self.schedule(subject="Biology")
        self.assertEqual(response.status_code, 400)
        self.assertIn("verified", response.json()["detail"])
        # The admin's spelling is used even if the teacher types it differently
        response = self.schedule(subject="  higher   math ")
        self.assertEqual(response.json()["classes"][0]["subject"], "Higher Math")

    def test_first_class_cannot_be_in_the_past(self):
        response = self.schedule(first_date=local_day(-1).isoformat())
        self.assertEqual(response.status_code, 400)

    def test_first_class_too_soon_is_shown_by_the_check(self):
        soon = datetime.now(LOCAL_TIMEZONE) + timedelta(minutes=5)
        body = self.body(first_date=soon.date().isoformat(), start_time=soon.strftime("%H:%M"))
        for url in ("/api/calendar/schedules/check", "/api/calendar/schedules"):
            response = self.client.post(url, json=body, headers=self.teacher_h)
            self.assertEqual(response.status_code, 400)
            self.assertIn("AM/PM", response.json()["detail"])

    def test_unknown_student_and_wrong_roles(self):
        self.assertEqual(self.schedule(student_email="nobody@test.com").status_code, 404)
        self.assertEqual(self.schedule(headers=self.student_h).status_code, 403)
        _, admin_h = self.make_user("Adam", "admin")
        self.assertEqual(self.calendar(admin_h).status_code, 403)

    def test_teacher_cannot_be_double_booked(self):
        self.schedule_accepted()
        # Same teacher, another student, overlapping time in week 3
        clash = self.body(student_email="rafi@test.com", first_date=local_day(17).isoformat(), start_time="17:30")
        preview = self.client.post("/api/calendar/schedules/check", json=clash, headers=self.teacher_h).json()
        self.assertFalse(preview["can_save"])
        self.assertEqual(preview["conflict_count"], 2)      # weeks 3 and 4 of the first schedule
        self.assertIn("You already teach Sara", preview["classes"][0]["conflict"])

        response = self.client.post("/api/calendar/schedules", json=clash, headers=self.teacher_h)
        self.assertEqual(response.status_code, 409)
        self.assertIn("Double booking", response.json()["detail"])
        self.assertEqual(database.class_sessions_collection.count_documents({}), 4)   # nothing new saved

    def test_student_cannot_be_double_booked_and_other_teacher_stays_private(self):
        self.schedule_accepted(weeks=1)
        clash = self.body(subject="Chemistry", weeks=1, start_time="16:30")
        response = self.client.post("/api/calendar/schedules", json=clash, headers=self.teacher2_h)
        self.assertEqual(response.status_code, 409)
        detail = response.json()["detail"]
        self.assertIn("Sara already has a Physics class", detail)
        self.assertNotIn("Tina", detail)

    def test_back_to_back_classes_are_allowed(self):
        self.schedule(weeks=1)                                       # 17:00 - 18:00
        response = self.schedule(weeks=1, start_time="18:00")       # starts when the first ends
        self.assertEqual(response.status_code, 201, response.text)

    def test_public_holidays_from_nager_are_left_out(self):
        holiday = local_day(10).isoformat()                         # week 2
        self.fake_holidays = [{"date": holiday, "name": "Victory Day", "local_name": "Bijoy Dibos"}]

        preview = self.client.post("/api/calendar/schedules/check", json=self.body(), headers=self.teacher_h).json()
        self.assertEqual(preview["holiday_count"], 1)
        self.assertEqual(preview["classes"][1]["status"], "holiday")
        self.assertEqual(preview["classes"][1]["holiday_name"], "Victory Day")

        data = self.schedule().json()
        self.assertEqual(len(data["classes"]), 3)
        self.assertEqual(data["skipped_holidays"], [f"{holiday} (Victory Day)"])
        self.assertEqual([item["class_number"] for item in data["classes"]], [1, 2, 3])
        self.assertTrue(all(item["series_size"] == 3 for item in data["classes"]))

    def test_holiday_can_be_kept_when_the_teacher_wants(self):
        self.fake_holidays = [{"date": local_day(10).isoformat(), "name": "Victory Day", "local_name": "x"}]
        data = self.schedule(skip_holidays=False).json()
        self.assertEqual(len(data["classes"]), 4)

    def test_holidays_are_saved_and_shown_on_the_calendar(self):
        self.fake_holidays = [{"date": local_day(5).isoformat(), "name": "Test Day", "local_name": "x"}]
        first = self.calendar(self.student_h, days=20).json()
        self.assertEqual([h["name"] for h in first["holidays"]], ["Test Day"])
        calls = self.nager_calls
        self.calendar(self.student_h, days=20)
        self.assertEqual(self.nager_calls, calls)                   # second time: the saved answer is used
        self.assertEqual(database.public_holidays_collection.count_documents({}) >= 1, True)

    def test_scheduling_still_works_when_nager_is_down(self):
        with mock.patch.object(holiday_service, "_ask_nager", return_value=None):
            preview = self.client.post("/api/calendar/schedules/check", json=self.body(), headers=self.teacher_h).json()
            self.assertEqual(preview["holiday_source"], "unavailable")
            self.assertEqual(self.schedule().status_code, 201)

    def test_failed_nager_call_is_not_repeated_at_once(self):
        with mock.patch.object(holiday_service, "_ask_nager", return_value=None) as down:
            self.calendar(self.student_h, days=10)
            calls = down.call_count                                 # one call per year shown
            self.calendar(self.student_h, days=10)
            self.assertEqual(down.call_count, calls)                # the second page load did not wait again

    def test_holidays_endpoint(self):
        self.fake_holidays = [{"date": "2027-12-16", "name": "Victory Day", "local_name": "x"}]
        data = self.client.get("/api/calendar/holidays?year=2027", headers=self.student_h).json()
        self.assertEqual(data["country"], "BD")
        self.assertEqual(data["holidays"][0]["name"], "Victory Day")

    def test_teacher_removes_a_schedule_before_it_starts(self):
        series_id = self.schedule_accepted()
        other = self.client.delete(f"/api/calendar/schedules/{series_id}", headers=self.teacher2_h)
        self.assertEqual(other.status_code, 404)
        response = self.client.delete(f"/api/calendar/schedules/{series_id}", headers=self.teacher_h)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(database.class_sessions_collection.count_documents({}), 0)

    def test_started_schedule_cannot_be_removed(self):
        series_id = self.schedule_accepted(weeks=1)
        database.class_sessions_collection.update_many(
            {}, {"$set": {"start_at": datetime.now(timezone.utc) - timedelta(hours=1)}}
        )
        response = self.client.delete(f"/api/calendar/schedules/{series_id}", headers=self.teacher_h)
        self.assertEqual(response.status_code, 400)

    def test_schedule_cannot_be_removed_to_avoid_a_late_cancellation(self):
        series_id = self.schedule_accepted(weeks=2)
        first = database.class_sessions_collection.find_one({"class_number": 1})
        database.class_sessions_collection.update_one(
            {"_id": first["_id"]}, {"$set": {"start_at": datetime.now(timezone.utc) + timedelta(hours=3)}}
        )
        response = self.client.delete(f"/api/calendar/schedules/{series_id}", headers=self.teacher_h)
        self.assertEqual(response.status_code, 400)
        self.assertIn("one by one", response.json()["detail"])

    def test_parent_sees_linked_child_classes(self):
        parent, parent_h = self.make_user("Mona", "parent")
        self.schedule(weeks=2)
        self.assertEqual(self.calendar(parent_h).json()["classes"], [])
        database.parent_links_collection.insert_one(
            {"parent_id": parent["_id"], "student_id": self.student["_id"], "created_at": datetime.now(timezone.utc)}
        )
        self.assertEqual(len(self.calendar(parent_h).json()["classes"]), 2)

    def test_calendar_file_for_google_calendar(self):
        self.schedule(weeks=2, start_time="08:00")          # not accepted: not in the file
        self.schedule_accepted(weeks=3)
        response = self.client.get("/api/calendar/export.ics", headers=self.student_h)
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.headers["content-type"].startswith("text/calendar"))
        text = response.text
        self.assertTrue(text.startswith("BEGIN:VCALENDAR"))
        self.assertEqual(text.count("BEGIN:VEVENT"), 3)
        self.assertIn("SUMMARY:Physics class with Tina", text)

    def test_calendar_range_is_checked(self):
        bad = self.client.get(
            f"/api/calendar?start={local_day(5).isoformat()}&end={local_day(1).isoformat()}", headers=self.student_h
        )
        self.assertEqual(bad.status_code, 400)
        too_long = self.client.get(
            f"/api/calendar?start={local_day(0).isoformat()}&end={local_day(200).isoformat()}", headers=self.student_h
        )
        self.assertEqual(too_long.status_code, 400)

    # ----- The student has to accept -----

    def test_classes_wait_until_the_student_accepts(self):
        series_id = self.schedule(weeks=2).json()["series_id"]
        lesson = database.class_sessions_collection.find_one({})
        self.assertEqual(lesson["status"], "pending")
        # A pending class cannot be joined, cancelled or seen in attendance
        self.assertEqual(self.client.get("/api/attendance", headers=self.student_h).json()["classes"], [])
        cancel = self.client.post(f"/api/sessions/{lesson['_id']}/cancel", json={"reason": "Not now"}, headers=self.student_h)
        self.assertEqual(cancel.status_code, 400)
        request = self.waiting(self.student_h)[0]
        self.assertEqual((request["teacher_name"], request["class_count"], request["starts_soon"]), ("Tina", 2, False))

        self.assertEqual(self.answer(series_id, headers=self.teacher_h).status_code, 403)
        self.assertEqual(self.answer(series_id, headers=self.student2_h).status_code, 404)
        self.assertEqual(self.answer("bad-id").status_code, 404)
        response = self.answer(series_id)
        self.assertEqual(response.json()["message"], "2 classes added to your calendar.")
        self.assertEqual(database.class_sessions_collection.count_documents({"status": "scheduled"}), 2)
        self.assertEqual(self.waiting(self.student_h), [])
        self.assertEqual(self.answer(series_id, accept=False).status_code, 409)       # already answered

    def test_decline_tells_the_teacher_and_frees_the_time(self):
        series_id = self.schedule(weeks=2).json()["series_id"]
        self.assertEqual(self.answer(series_id, accept=False, reason="Too late in the day").status_code, 200)
        self.assertEqual(self.waiting(self.student_h), [])
        item = self.waiting(self.teacher_h)[0]
        self.assertEqual((item["status"], item["decline_reason"]), ("declined", "Too late in the day"))
        self.assertEqual(self.schedule(weeks=2, student_email="rafi@test.com").status_code, 201)
        self.assertEqual(self.client.delete(f"/api/calendar/schedules/{series_id}", headers=self.teacher_h).status_code, 200)

    def test_teacher_cannot_offer_the_same_time_twice(self):
        self.schedule(weeks=1)
        response = self.schedule(weeks=1, student_email="rafi@test.com", start_time="17:30")
        self.assertEqual(response.status_code, 409)
        self.assertIn("already offered Sara", response.json()["detail"])

    def test_waiting_request_does_not_block_the_student(self):
        first = self.schedule(weeks=1).json()["series_id"]
        second = self.schedule(headers=self.teacher2_h, subject="Chemistry", weeks=1, start_time="17:30")
        self.assertEqual(second.status_code, 201, second.text)
        # Accepting both is not possible
        self.assertEqual(self.answer(second.json()["series_id"]).status_code, 200)
        response = self.answer(first)
        self.assertEqual(response.status_code, 409)
        self.assertIn("You already have a Chemistry class", response.json()["detail"])

    def test_two_schedules_that_start_at_the_same_moment(self):
        """The unique index in MongoDB refuses the second one, and none of its classes stays accepted."""
        first = self.schedule(weeks=1, first_date=local_day(10).isoformat()).json()["series_id"]
        second = self.schedule(headers=self.teacher2_h, subject="Chemistry", weeks=2).json()["series_id"]
        self.answer(first)
        with mock.patch("app.services.calendar_service.class_model.find_scheduled_between", return_value=[]):
            self.assertEqual(self.answer(second).status_code, 409)
        self.assertEqual(database.class_sessions_collection.count_documents({"status": "pending"}), 2)

    def test_late_answer_is_only_about_the_coming_classes(self):
        series_id = self.schedule(weeks=3).json()["series_id"]
        database.class_sessions_collection.update_one(
            {"class_number": 1}, {"$set": {"start_at": datetime.now(timezone.utc) - timedelta(days=1)}}
        )
        self.assertEqual(self.waiting(self.student_h)[0]["class_count"], 2)
        self.assertEqual(self.answer(series_id).json()["message"], "2 classes added to your calendar.")
        database.class_sessions_collection.update_many(
            {}, {"$set": {"status": "pending", "end_at": datetime.now(timezone.utc)}, "$unset": {"start_at": ""}}
        )
        database.class_sessions_collection.update_many({}, {"$set": {"start_at": datetime.now(timezone.utc)}})
        self.assertEqual(self.answer(series_id).status_code, 400)

    def test_teacher_can_take_back_and_has_a_limit(self):
        ids = [self.schedule(weeks=1, start_time=f"{hour}:00").json()["series_id"] for hour in (10, 12, 14)]
        self.assertEqual(self.schedule(weeks=1, start_time="16:00").status_code, 409)
        self.assertEqual(self.client.delete(f"/api/calendar/schedules/{ids[0]}", headers=self.teacher_h).status_code, 200)
        self.assertEqual(self.schedule(weeks=1, start_time="16:00").status_code, 201)


if __name__ == "__main__":
    unittest.main()
