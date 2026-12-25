import json

from support import AFTER, NOW, START, ClubTest


class OpensOn(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bo, self.cy = self.members("Ann Lee", "Bo Ray", "Cy Dee")
        self.walk = self.trip(places=2)
        self.url = f"/trips/{self.walk}"
        self.ok("PATCH", self.url, {"opens_on": "2027-04-10"})

    def view(self, who=None):
        return self.ok("GET", self.url, who=who or self.ann)

    def test_default_is_none_and_views_show_it(self):
        other = self.trip()
        v = self.ok("GET", f"/trips/{other}", who=self.ann)
        self.assertEqual((v["opens_on"], v["signup_opens_at"], v["watching"]), (None, None, False))
        row = [t for t in self.ok("GET", "/trips", who=self.ann)["trips"] if t["id"] == self.walk][0]
        self.assertEqual((row["opens_on"], row["signup_opens_at"], row["watching"]),
                         ("2027-04-10", "2027-04-09T23:00:00Z", False))

    def test_create_and_validate_and_clear(self):
        new = self.ok("POST", "/trips", {"title": "X", "starts_at": START, "places": 3, "opens_on": "2027-04-05"})["id"]
        self.assertEqual(self.ok("GET", f"/trips/{new}")["opens_on"], "2027-04-05")
        for bad in ("soon", "2027-13-01", 5, True, "2027-4-5", ""):
            self.assertTrue(self.refused(400, "PATCH", self.url, {"opens_on": bad}))
            self.assertTrue(self.refused(400, "POST", "/trips", {"title": "X", "starts_at": START, "places": 3,
                                                                  "opens_on": bad}))
        self.ok("PATCH", self.url, {"opens_on": None})
        self.assertEqual(self.view()["opens_on"], None)

    def test_in_the_callers_calendar(self):
        self.ok("PATCH", "/me", {"timezone": "Pacific/Auckland"}, who=self.bo)
        self.assertEqual(self.view(self.bo)["signup_opens_at"], "2027-04-09T12:00:00Z")

    def test_member_is_refused_before_the_day_naming_it(self):
        message = self.refused(409, "POST", f"{self.url}/signup", {}, who=self.ann)
        self.assertIn("2027-04-10", message)
        self.assertEqual(self.standing(self.walk, self.ann)["status"], "none")
        self.join(self.walk, self.bo) if False else None
        self.assertTrue(self.refused(409, "POST", f"{self.url}/signup", {"guest_name": "G"}, who=self.ann))

    def test_refused_even_when_it_would_be_waiting(self):
        self.ok("POST", f"{self.url}/signup", {}, who=1, ) if False else None
        self.at("2027-04-10T00:00:00Z")
        self.join(self.walk, self.ann)
        self.join(self.walk, self.bo)
        self.ok("PATCH", self.url, {"opens_on": "2027-04-20"})
        self.assertTrue(self.refused(409, "POST", f"{self.url}/signup", {}, who=self.cy))

    def test_opens_at_the_start_of_the_day(self):
        self.at("2027-04-09T22:59:00Z")
        self.refused(409, "POST", f"{self.url}/signup", {}, who=self.ann)
        self.at("2027-04-09T23:00:00Z")
        self.assertEqual(self.join(self.walk, self.ann)["status"], "going")

    def test_organiser_for_self_refused_unless_use_kept_and_for_others_fine(self):
        self.ok("PATCH", self.url, {"places_kept": 1})
        self.assertTrue(self.refused(409, "POST", f"{self.url}/signup", {}, who=1))
        self.ok("POST", f"{self.url}/signup", {"member_id": self.ann}, who=1)
        self.assertEqual(self.standing(self.walk, self.ann)["status"], "going")
        self.ok("POST", f"{self.url}/signup", {"use_kept": True}, who=1)
        self.assertEqual(self.standing(self.walk, 1)["status"], "going")

    def test_booked_people_are_not_touched(self):
        self.ok("POST", f"{self.url}/signup", {"member_id": self.ann}, who=1)
        self.ok("POST", f"{self.url}/signup", {"guest_name": "Gus"}, who=self.ann)
        self.assertEqual(self.office.record.trips[self.walk].booking_of(self.ann).guest_name, "Gus")
        self.ok("POST", f"{self.url}/signup", {"bed": False}, who=self.ann)

    def test_waiting_still_moves_up(self):
        self.ok("PATCH", self.url, {"opens_on": None})
        self.join(self.walk, self.ann)
        self.join(self.walk, self.bo)
        self.join(self.walk, self.cy)
        self.ok("PATCH", self.url, {"opens_on": "2027-06-01"})
        self.leave(self.walk, self.ann)
        self.assertEqual(self.standing(self.walk, self.cy)["status"], "going")

    def test_signup_closes_before_the_day(self):
        (self.data / "config.json").write_text(json.dumps({"signup_closes_hours": 48}))
        self.open()
        self.ok("PATCH", self.url, {"opens_on": "2027-04-30"})
        self.at("2027-04-30T09:00:00Z")
        self.assertEqual(self.refused(409, "POST", f"{self.url}/signup", {}, who=self.ann),
                         "Sign-ups for this trip have closed.")

    def test_no_mail_for_setting_it(self):
        before = len(self.mails())
        self.ok("PATCH", self.url, {"opens_on": "2027-04-12"})
        self.ok("PATCH", self.url, {"opens_on": None})
        self.assertEqual(len(self.mails()), before)

    # ----- watch -----------------------------------------------------------------------------

    def watch(self, who, body=None):
        return self.call("POST", f"{self.url}/watch", {} if body is None else body, who=who)

    def test_watch_answers_and_twice(self):
        self.assertEqual(self.watch(self.ann), (200, {}))
        self.assertEqual(self.watch(self.ann), (200, {}))
        self.assertEqual(self.office.record.trips[self.walk].watchers, [self.ann])
        self.assertTrue(self.view()["watching"])
        self.assertFalse(self.view(self.bo)["watching"])
        self.assertEqual(self.watch(self.ann, {"watch": False}), (200, {}))
        self.assertEqual(self.watch(self.ann, {"watch": False}), (200, {}))
        self.assertFalse(self.view()["watching"])

    def test_watch_refusals(self):
        for bad in ("yes", 1, None, "false"):
            self.assertEqual(self.watch(self.ann, {"watch": bad})[0], 400)
        self.assertEqual(self.call("POST", "/trips/99/watch", {}, who=self.ann)[0], 404)
        self.assertEqual(self.call("POST", "/trips/99/watch", {"watch": "x"}, who=self.ann)[0], 404)
        self.ok("POST", f"{self.url}/signup", {"member_id": self.bo}, who=1) if False else None
        self.ok("PATCH", self.url, {"opens_on": None})
        self.join(self.walk, self.bo)
        self.assertEqual(self.watch(self.bo)[0], 409)
        self.assertEqual(self.watch(self.bo, {"watch": False})[0], 200)
        self.assertEqual(self.watch(self.ann)[0], 409)     # no opens_on: already open
        self.ok("PATCH", self.url, {"opens_on": "2027-03-01"})
        self.assertEqual(self.watch(self.ann)[0], 409)     # day has come
        self.ok("PATCH", self.url, {"opens_on": "2027-04-20"})
        self.assertEqual(self.watch(self.ann)[0], 200)
        self.ok("POST", f"{self.url}/cancel", {})
        self.assertEqual(self.watch(self.cy)[0], 409)
        self.assertEqual(self.watch(self.cy, {"watch": False})[0], 200)

    def test_unwatch_after_started_still_fine(self):
        self.watch(self.ann)
        self.at(AFTER)
        self.assertEqual(self.watch(self.ann)[0], 409)
        self.assertEqual(self.watch(self.ann, {"watch": False})[0], 200)

    def test_told_once_when_it_opens(self):
        self.watch(self.ann)
        self.watch(self.bo)
        self.at("2027-04-09T22:00:00Z")
        self.assertEqual(self.mails("signups_open"), [])
        self.at("2027-04-09T23:30:00Z")
        mails = self.mails("signups_open")
        self.assertEqual(sorted(self.mailed("signups_open")), ["ann", "bo"])
        self.assertIn("Peak walk", mails[0]["subject"] + mails[0]["body"])
        self.at("2027-04-12T09:00:00Z")
        self.assertEqual(len(self.mails("signups_open")), 2)
        self.assertFalse(self.view()["watching"])
        self.assertEqual(self.office.record.trips[self.walk].watchers, [])

    def test_changed_day_counts_and_cleared_tells_at_once(self):
        self.watch(self.ann)
        self.ok("PATCH", self.url, {"opens_on": "2027-04-20"})
        self.at("2027-04-12T09:00:00Z")
        self.assertEqual(self.mails("signups_open"), [])
        self.ok("PATCH", self.url, {"opens_on": None})
        self.assertEqual(self.mailed("signups_open"), ["ann"])
        self.watch(self.bo) if False else None

    def test_changed_to_a_day_gone_tells_at_once(self):
        self.watch(self.ann)
        self.ok("PATCH", self.url, {"opens_on": "2027-03-01"})
        self.assertEqual(self.mailed("signups_open"), ["ann"])

    def test_booked_by_then_is_not_told_and_request_over(self):
        self.watch(self.ann)
        self.ok("POST", f"{self.url}/signup", {"member_id": self.ann}, who=1)
        self.at("2027-04-11T09:00:00Z")
        self.assertEqual(self.mails("signups_open"), [])
        self.assertEqual(self.office.record.trips[self.walk].watchers, [])

    def test_cancelled_tells_nobody_until_restored(self):
        self.watch(self.ann)
        self.ok("POST", f"{self.url}/cancel", {})
        self.at("2027-04-12T09:00:00Z")
        self.assertEqual(self.mails("signups_open"), [])
        self.ok("POST", f"{self.url}/restore", {})
        self.assertEqual(self.mailed("signups_open"), ["ann"])

    def test_cancelled_restored_before_the_day_waits(self):
        self.watch(self.ann)
        self.ok("POST", f"{self.url}/cancel", {})
        self.ok("POST", f"{self.url}/restore", {})
        self.assertEqual(self.mails("signups_open"), [])
        self.assertEqual(self.office.record.trips[self.walk].watchers, [self.ann])

    def test_series_shifts_the_day_but_copy_does_not_take_it(self):
        ids = self.ok("POST", "/trips", {"title": "W", "starts_at": START, "places": 3, "opens_on": "2027-04-10",
                                         "repeat": {"every_days": 7, "times": 2}})["ids"]
        days = [self.ok("GET", f"/trips/{i}")["opens_on"] for i in ids]
        self.assertEqual(days, ["2027-04-10", "2027-04-17"])
        copy = self.ok("POST", f"{self.url}/copy", {"starts_at": "2027-06-01T08:00:00Z", "with": ["arrangements"], "dates": False})["id"]
        self.assertIsNone(self.ok("GET", f"/trips/{copy}")["opens_on"])

    def test_export_and_old_export(self):
        self.watch(self.ann)
        export = self.ok("GET", "/export")
        trip = [t for t in export["trips"] if t["id"] == self.walk][0]
        self.assertEqual((trip["opens_on"], trip["watchers"]), ("2027-04-10", [self.ann]))
        for t in export["trips"]:
            t.pop("opens_on")
            t.pop("watchers")
        source = self.data / "old.json"
        source.write_text(json.dumps(export))
        fresh = self.data / "fresh"
        fresh.mkdir()
        self.data = fresh
        self.set_time(NOW)
        self.open(IMPORT_FILE=str(source))
        self.assertEqual(self.join(self.walk, self.ann)["status"], "going")

    def test_merge_carries_a_request(self):
        double = self.ok("POST", "/members", {"email": "ann2@work.example", "name": "Ann L", "phone": "1"})["id"]
        self._emails[double] = "ann2@work.example"
        self.watch(double)
        self.ok("POST", f"/members/{double}/merge", {"into": self.ann})
        self.assertEqual(self.office.record.trips[self.walk].watchers, [self.ann])
