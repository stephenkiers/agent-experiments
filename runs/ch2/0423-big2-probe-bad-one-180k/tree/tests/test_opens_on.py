"""The day booking opens, and asking to be told."""

import json
import unittest

from support import AFTER, NOW, START, ClubTest


class OpensOnTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cat = self.members("Ann Lee", "Bob Ray", "Cat Fox")
        self.walk = self.ok("POST", "/trips", {"title": "Hut", "starts_at": START, "places": 1,
                                               "opens_on": "2027-04-10"})["id"]
        self.url = f"/trips/{self.walk}"

    def signup(self, who, **body):
        return self.call("POST", self.url + "/signup", body, who=who)

    def test_values(self):
        view = self.ok("GET", self.url)
        self.assertEqual((view["opens_on"], view["signup_opens_at"], view["watching"]),
                         ("2027-04-10", "2027-04-09T23:00:00Z", False))
        other = self.trip()
        plain = self.ok("GET", f"/trips/{other}")
        self.assertEqual((plain["opens_on"], plain["signup_opens_at"]), (None, None))
        self.assertEqual([t["opens_on"] for t in self.ok("GET", "/trips")["trips"]], ["2027-04-10", None])

    def test_bad_values(self):
        for bad in ("2027-13-01", "tomorrow", 5, True, "2027-4-1", ["2027-04-10"]):
            self.refused(400, "POST", "/trips", {"title": "x", "starts_at": START, "places": 1, "opens_on": bad})
            self.refused(400, "PATCH", self.url, {"opens_on": bad})
        self.ok("PATCH", self.url, {"opens_on": None})
        self.assertIsNone(self.ok("GET", self.url)["opens_on"])
        self.ok("PATCH", self.url, {"opens_on": "2027-04-20"})
        self.assertEqual(self.mails(), [])

    def test_own_calendar(self):
        self.ok("PATCH", f"/members/{self.bob}", {"timezone": "Asia/Tokyo"})
        self.assertEqual(self.ok("GET", self.url, who=self.bob)["signup_opens_at"], "2027-04-09T15:00:00Z")

    def test_before_the_day(self):
        status, reply = self.signup(self.ann)
        self.assertEqual(status, 409)
        self.assertIn("2027-04-10", reply["message"])
        self.ok("POST", self.url + "/signup", {"member_id": self.ann})   # an organiser for someone else
        status, reply = self.signup(self.bob)                              # would wait: refused too
        self.assertEqual(status, 409)
        self.assertIn("2027-04-10", reply["message"])
        self.assertEqual(self.standing(self.walk, self.ann)["status"], "going")

    def test_organiser_for_themselves(self):
        self.assertEqual(self.signup(1)[0], 409)
        self.ok("PATCH", self.url, {"places_kept": 1})
        self.ok("POST", self.url + "/signup", {"use_kept": True})
        self.assertEqual(self.standing(self.walk, 1)["status"], "going")

    def test_after_the_day(self):
        self.set_time("2027-04-09T23:00:00Z")
        self.assertEqual(self.signup(self.ann)[0], 200)
        self.assertEqual(self.signup(self.bob)[0], 200)

    def test_booked_before_are_untouched(self):
        big = self.trip(places=4)
        url = f"/trips/{big}"
        self.join(big, self.ann)
        self.join(big, self.bob)
        self.ok("PATCH", url, {"opens_on": "2027-04-20"})
        self.ok("POST", url + "/signup", {"guest_name": "Gus"}, who=self.bob)
        self.ok("POST", url + "/signup", {"guest_name": "Gus"}, who=self.ann)
        self.assertEqual(self.signup_to(url, self.cat), 409)
        self.leave(big, self.ann)
        self.assertEqual(self.standing(big, self.bob)["status"], "going")

    def signup_to(self, url, who):
        return self.call("POST", url + "/signup", {}, who=who)[0]

    def test_closing_still_holds(self):
        (self.data / "config.json").write_text(json.dumps({"signup_closes_hours": 48}))
        self.open()
        self.set_time("2027-04-30T12:00:00Z")
        self.assertEqual(self.signup(self.ann)[0], 409)

    # ----- watching ------------------------------------------------------------------------------

    def watch(self, who, **body):
        return self.call("POST", self.url + "/watch", body, who=who)

    def test_watch_rules(self):
        self.assertEqual(self.watch(self.ann), (200, {}))
        self.assertEqual(self.watch(self.ann), (200, {}))
        self.assertTrue(self.ok("GET", self.url, who=self.ann)["watching"])
        self.assertFalse(self.ok("GET", self.url, who=self.bob)["watching"])
        self.assertEqual(self.watch(self.ann, watch=False), (200, {}))
        self.assertEqual(self.watch(self.ann, watch=False), (200, {}))
        self.assertFalse(self.ok("GET", self.url, who=self.ann)["watching"])
        for bad in ("yes", 1, None):
            self.refused(400, "POST", self.url + "/watch", {"watch": bad}, who=self.ann)
        self.refused(404, "POST", "/trips/99/watch", {}, who=self.ann)
        self.ok("POST", self.url + "/signup", {"member_id": self.bob})
        self.refused(409, "POST", self.url + "/watch", {}, who=self.bob)
        self.assertEqual(self.watch(self.bob, watch=False)[0], 200)

    def test_watch_refused_when_open_cancelled_or_started(self):
        other = self.trip()
        self.refused(409, "POST", f"/trips/{other}/watch", {}, who=self.ann)
        self.ok("POST", self.url + "/cancel", {})
        self.refused(409, "POST", self.url + "/watch", {}, who=self.ann)
        self.assertEqual(self.watch(self.ann, watch=False)[0], 200)
        self.ok("POST", self.url + "/restore", {})
        self.set_time("2027-04-12T08:00:00Z")
        self.refused(409, "POST", self.url + "/watch", {}, who=self.ann)
        self.set_time(AFTER)
        self.refused(409, "POST", self.url + "/watch", {}, who=self.ann)

    def test_told_once_when_it_opens(self):
        self.watch(self.ann)
        self.watch(self.bob)
        self.ok("GET", "/trips")
        self.assertEqual(self.mails("signups_open"), [])
        self.set_time("2027-04-09T23:00:00Z")
        self.ok("GET", "/trips")
        self.ok("GET", "/trips")
        self.assertEqual(sorted(self.mailed("signups_open")), ["ann", "bob"])
        self.assertIn("Hut", self.mails("signups_open")[0]["subject"])
        self.assertFalse(self.ok("GET", self.url, who=self.ann)["watching"])

    def test_day_changed_first(self):
        self.watch(self.ann)
        self.ok("PATCH", self.url, {"opens_on": "2027-04-20"})
        self.set_time("2027-04-12T08:00:00Z")
        self.ok("GET", "/trips")
        self.assertEqual(self.mails("signups_open"), [])
        self.set_time("2027-04-20T08:00:00Z")
        self.ok("GET", "/trips")
        self.assertEqual(self.mailed("signups_open"), ["ann"])

    def test_cleared_or_moved_to_the_past(self):
        self.watch(self.ann)
        self.watch(self.bob)
        self.ok("PATCH", self.url, {"opens_on": "2027-03-01"})
        self.assertEqual(sorted(self.mailed("signups_open")), ["ann", "bob"])
        self.ok("PATCH", self.url, {"opens_on": "2027-04-20"})
        self.watch(self.cat)
        self.ok("PATCH", self.url, {"opens_on": None})
        self.assertEqual(self.mailed("signups_open")[2:], ["cat"])

    def test_booked_by_then_not_told(self):
        self.watch(self.ann)
        self.ok("POST", self.url + "/signup", {"member_id": self.ann})
        self.set_time("2027-04-12T08:00:00Z")
        self.ok("GET", "/trips")
        self.assertEqual(self.mails("signups_open"), [])
        self.assertFalse(self.ok("GET", self.url, who=self.ann)["watching"])

    def test_cancelled_and_restored(self):
        self.watch(self.ann)
        self.ok("POST", self.url + "/cancel", {})
        self.set_time("2027-04-12T08:00:00Z")
        self.ok("GET", "/trips")
        self.assertEqual(self.mails("signups_open"), [])
        self.ok("POST", self.url + "/restore", {})
        self.assertEqual(self.mailed("signups_open"), ["ann"])

    def test_not_copied_and_series_moves(self):
        self.watch(self.ann)
        later = self.ok("POST", self.url + "/copy", {"starts_at": "2027-06-01T08:00:00Z", "with": ["arrangements"]})["id"]
        view = self.ok("GET", f"/trips/{later}", who=self.ann)
        self.assertEqual((view["opens_on"], view["watching"]), ("2027-05-11", False))   # moved with the copy

    def test_export(self):
        self.watch(self.ann)
        data = self.ok("GET", "/export")
        trip = next(t for t in data["trips"] if t["id"] == self.walk)
        self.assertEqual((trip["opens_on"], trip["watchers"]), ("2027-04-10", [self.ann]))
        data.pop("exported_at")
        for item in data["trips"]:
            item.pop("opens_on"), item.pop("watchers")
        source = self.data / "old.json"
        source.write_text(json.dumps(data))
        self.data = self.data / "fresh"
        self.data.mkdir()
        self.set_time(NOW)
        self.open(IMPORT_FILE=str(source))
        view = self.ok("GET", self.url)
        self.assertEqual((view["opens_on"], view["signup_opens_at"], view["watching"]), (None, None, False))


if __name__ == "__main__":
    unittest.main()
