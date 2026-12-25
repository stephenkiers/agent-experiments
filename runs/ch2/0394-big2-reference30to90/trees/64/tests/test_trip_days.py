"""Change 55: trips that last several days, and the `one_trip_at_a_time` setting."""

import json
import unittest

from support import START, ClubTest

from club.settings import StartupProblem

SUNDAY = "2027-05-02T08:00:00Z"
MONDAY = "2027-05-03T08:00:00Z"
BISHKEK = "Asia/Bishkek"


class TripDaysTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob = self.members("Ann Lee", "Bob Ray")

    def long_trip(self, days, starts_at=START, **extra):
        body = {"title": "Hut weekend", "starts_at": starts_at, "places": 5, "days": days, **extra}
        return self.ok("POST", "/trips", body)["id"]

    def test_days_default_to_one_and_show_with_last_day(self):
        walk = self.trip()
        shown = self.ok("GET", f"/trips/{walk}", who=self.ann)
        self.assertEqual((shown["days"], shown["last_day"]), (1, "2027-05-01"))
        hut = self.long_trip(3)
        listed = {t["id"]: t for t in self.ok("GET", "/trips", who=self.ann)["trips"]}
        self.assertEqual((listed[hut]["days"], listed[hut]["last_day"]), (3, "2027-05-03"))

    def test_days_can_be_changed_and_must_be_from_1_to_30(self):
        walk = self.trip()
        self.ok("PATCH", f"/trips/{walk}", {"days": 30})
        self.assertEqual(self.ok("GET", f"/trips/{walk}")["days"], 30)
        for bad in [0, 31, -1, 1.5, "2", True, None, [2]]:
            with self.subTest(bad=bad):
                self.refused(400, "PATCH", f"/trips/{walk}", {"days": bad})
                self.refused(400, "POST", "/trips", {"title": "T", "starts_at": START, "places": 2, "days": bad})
        self.assertEqual(self.ok("GET", f"/trips/{walk}")["days"], 30)

    def test_changing_days_sends_no_mail(self):
        walk = self.trip()
        self.join(walk, self.ann)
        before = len(self.mails())
        self.ok("PATCH", f"/trips/{walk}", {"days": 4})
        self.assertEqual(len(self.mails()), before)

    def test_last_day_is_on_the_readers_calendar(self):
        self.ok("PATCH", "/me", {"timezone": BISHKEK}, who=self.bob)  # UTC+6
        late = self.long_trip(2, starts_at="2027-05-01T20:00:00Z")
        self.assertEqual(self.ok("GET", f"/trips/{late}", who=self.ann)["last_day"], "2027-05-02")
        self.assertEqual(self.ok("GET", f"/trips/{late}", who=self.bob)["last_day"], "2027-05-03")
        self.join(late, self.bob)
        entry = self.ok("GET", "/me/trips", who=self.bob)["trips"][0]
        self.assertEqual((entry["date"], entry["days"], entry["last_day"]), ("2027-05-02", 2, "2027-05-03"))

    def test_my_trips_by_date_lists_every_day_of_a_trip(self):
        hut = self.long_trip(3)
        walk = self.trip(starts_at=MONDAY)
        self.join(hut, self.ann)
        self.join(walk, self.ann)

        def on(day):
            return [t["id"] for t in self.ok("GET", f"/me/trips?date={day}", who=self.ann)["trips"]]
        self.assertEqual(on("2027-04-30"), [])
        self.assertEqual(on("2027-05-01"), [hut])
        self.assertEqual(on("2027-05-02"), [hut])
        self.assertEqual(on("2027-05-03"), [hut, walk])
        self.assertEqual(on("2027-05-04"), [])

    def test_export_carries_days_and_old_exports_load_as_one_day(self):
        hut = self.long_trip(4)
        data = self.ok("GET", "/export")
        self.assertEqual(data["trips"][str(hut)]["days"] if isinstance(data["trips"], dict)
                         else [t for t in data["trips"] if t["id"] == hut][0]["days"], 4)
        trips = data["trips"].values() if isinstance(data["trips"], dict) else data["trips"]
        for trip in trips:
            del trip["days"]
        source = self.data / "old.json"
        source.write_text(json.dumps(data))
        fresh = self.data / "fresh"
        fresh.mkdir()
        self.data = fresh
        self.set_time("2027-04-01T12:00:00Z")
        self.open(IMPORT_FILE=str(source))
        shown = self.ok("GET", f"/trips/{hut}")
        self.assertEqual((shown["days"], shown["last_day"]), (1, "2027-05-01"))

    def test_copy_keeps_days(self):
        hut = self.long_trip(3)
        copy = self.ok("POST", f"/trips/{hut}/copy", {"starts_at": "2027-06-05T08:00:00Z"})["id"]
        self.assertEqual(self.ok("GET", f"/trips/{copy}")["last_day"], "2027-06-07")

    def test_the_setting_must_be_true_or_false(self):
        for text in ["1", "0", '"true"', "null", "[]"]:
            with self.subTest(value=text):
                (self.data / "config.json").write_text('{"one_trip_at_a_time": %s}' % text)
                with self.assertRaises(StartupProblem) as caught:
                    self.open()
                self.assertNotIn("\n", str(caught.exception))

    def test_by_default_trips_may_clash(self):
        hut, walk = self.long_trip(2), self.trip(starts_at=SUNDAY)
        self.assertEqual(self.join(hut, self.ann), {"status": "going"})
        self.assertEqual(self.join(walk, self.ann), {"status": "going"})


class OneTripAtATimeTest(ClubTest):
    config = {"one_trip_at_a_time": True}

    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cat = self.members("Ann Lee", "Bob Ray", "Cat Fox")
        self.hut = self.ok("POST", "/trips", {"title": "Hut weekend", "starts_at": START, "places": 5,
                                              "days": 2})["id"]
        self.walk = self.trip(places=1, starts_at=SUNDAY, title="Sunday walk")
        self.later = self.trip(starts_at=MONDAY, title="Monday walk")

    def test_going_on_one_refuses_a_clashing_signup_naming_it(self):
        self.join(self.hut, self.ann)
        message = self.refused(409, "POST", f"/trips/{self.walk}/signup", {}, who=self.ann)
        self.assertIn("Hut weekend", message)
        self.assertEqual(self.standing(self.walk, self.ann), {"status": "none"})
        self.assertEqual(self.join(self.later, self.ann), {"status": "going"})

    def test_an_organiser_signing_someone_up_is_refused_too(self):
        self.join(self.hut, self.ann)
        self.refused(409, "POST", f"/trips/{self.walk}/signup", {"member_id": self.ann})

    def test_a_full_trip_cannot_be_waited_for_either(self):
        self.join(self.walk, self.bob)
        self.join(self.hut, self.ann)
        self.refused(409, "POST", f"/trips/{self.walk}/signup", {}, who=self.ann)

    def test_waiting_does_not_count_and_cancelled_trips_do_not_count(self):
        self.join(self.walk, self.bob)
        self.join(self.walk, self.ann)  # waiting
        self.assertEqual(self.standing(self.walk, self.ann)["status"], "waiting")
        self.assertEqual(self.join(self.hut, self.ann), {"status": "going"})  # waiting elsewhere is fine
        self.ok("POST", f"/trips/{self.hut}/cancel", {})
        self.assertEqual(self.join(self.walk, self.cat)["status"], "waiting")
        self.ok("POST", f"/trips/{self.hut}/restore", {})

    def test_someone_going_elsewhere_is_passed_by_but_keeps_position(self):
        self.join(self.walk, self.bob)
        self.join(self.walk, self.ann)  # waiting, 1st
        self.join(self.walk, self.cat)  # waiting, 2nd
        self.join(self.hut, self.ann)
        self.leave(self.walk, self.bob)
        self.assertEqual(self.standing(self.walk, self.ann), {"status": "waiting", "position": 1})
        self.assertEqual(self.standing(self.walk, self.cat), {"status": "going"})

    def test_passed_by_member_gets_the_place_when_the_clash_ends(self):
        self.join(self.walk, self.bob)
        self.join(self.walk, self.ann)
        self.join(self.hut, self.ann)
        self.leave(self.walk, self.bob)
        self.assertEqual(self.standing(self.walk, self.ann)["status"], "waiting")
        self.leave(self.hut, self.ann)
        self.assertEqual(self.standing(self.walk, self.ann), {"status": "going"})
        self.assertIn("ann", self.mailed("moved"))

    def test_late_window_offer_skips_the_clashing_and_accept_is_refused(self):
        walk = self.trip(places=1, starts_at="2027-06-02T08:00:00Z", title="June walk")
        hut = self.ok("POST", "/trips", {"title": "June hut", "starts_at": "2027-06-01T10:00:00Z",
                                         "places": 5, "days": 2})["id"]
        self.join(walk, self.bob)
        self.join(walk, self.ann)
        self.join(walk, self.cat)
        self.at("2027-06-01T09:00:00Z")  # inside the late window of the walk
        self.join(hut, self.ann)
        self.leave(walk, self.bob)
        self.assertEqual(self.standing(walk, self.ann)["status"], "waiting")
        self.assertEqual(self.standing(walk, self.cat)["status"], "offered")
        message = self.refused(409, "POST", f"/trips/{walk}/accept", {}, who=self.ann)
        self.assertIn("June hut", message)
        self.assertEqual(self.ok("POST", f"/trips/{walk}/accept", {}, who=self.cat), {"status": "going"})

    def test_transfer_ignores_the_trip_being_left(self):
        self.join(self.hut, self.ann)
        self.assertEqual(self.ok("POST", f"/trips/{self.hut}/transfer", {"to": self.walk}, who=self.ann)["status"],
                         "going")
        self.assertEqual(self.standing(self.hut, self.ann), {"status": "none"})
        self.assertEqual(self.standing(self.walk, self.ann), {"status": "going"})

    def test_transfer_to_a_trip_clashing_with_a_third_is_refused(self):
        self.join(self.hut, self.ann)  # 1-2 May
        self.join(self.later, self.ann)  # 3 May
        long_one = self.ok("POST", "/trips", {"title": "Long", "starts_at": "2027-05-02T08:00:00Z",
                                              "places": 5, "days": 2})["id"]  # 2-3 May
        message = self.refused(409, "POST", f"/trips/{self.hut}/transfer", {"to": long_one}, who=self.ann)
        self.assertIn("Monday walk", message)
        self.assertEqual(self.standing(self.hut, self.ann), {"status": "going"})

    def test_a_guest_is_not_a_new_signup(self):
        self.join(self.hut, self.ann)
        self.join(self.walk, self.bob)  # same dates as the hut for others
        self.assertEqual(self.join(self.hut, self.ann, guest="Gus"), {"status": "going"})

    def test_organiser_changes_never_remove_a_place(self):
        self.join(self.hut, self.ann)
        self.ok("PATCH", f"/trips/{self.walk}", {"days": 1})
        self.join(self.later, self.ann)  # 3 May, clear of the hut
        self.ok("PATCH", f"/trips/{self.hut}", {"days": 3})  # now clashes with Monday walk
        self.assertEqual(self.standing(self.hut, self.ann), {"status": "going"})
        self.assertEqual(self.standing(self.later, self.ann), {"status": "going"})
        self.ok("PATCH", f"/trips/{self.later}", {"starts_at": SUNDAY})
        self.assertEqual(self.standing(self.later, self.ann), {"status": "going"})
        self.ok("POST", f"/trips/{self.hut}/cancel", {})
        self.ok("POST", f"/trips/{self.hut}/restore", {})
        self.assertEqual(self.standing(self.hut, self.ann), {"status": "going"})
        self.assertEqual(self.standing(self.later, self.ann), {"status": "going"})

    def test_clash_is_counted_on_the_members_calendar(self):
        self.ok("PATCH", "/me", {"timezone": BISHKEK}, who=self.bob)  # UTC+6
        evening = self.trip(starts_at="2027-05-01T20:00:00Z", title="Evening")  # 1 May UTC, 2 May in Bishkek
        morning = self.trip(starts_at="2027-05-02T01:00:00Z", title="Early")  # 2 May both
        saturday = self.trip(starts_at="2027-05-01T10:00:00Z", title="Saturday")
        self.join(evening, self.bob)
        self.refused(409, "POST", f"/trips/{morning}/signup", {}, who=self.bob)
        self.join(saturday, self.bob)  # 1 May for Bob; Evening is 2 May for him
        self.join(evening, self.ann)
        self.refused(409, "POST", f"/trips/{saturday}/signup", {}, who=self.ann)


if __name__ == "__main__":
    unittest.main()
