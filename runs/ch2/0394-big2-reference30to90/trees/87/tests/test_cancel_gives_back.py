"""Cancelling a trip frees the kit, lifts and duties people had; restoring does not give them back."""

import json
import unittest

from club.records import Trip
from support import START, ClubTest

LEAVES = "2027-05-01T06:00:00Z"
OVER = "2027-04-10T23:30:00Z"


class CancelGivesBackTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cy, self.di = self.members("Ann Lee", "Bob Ray", "Cy Poe", "Di Fox")
        self.walk = self.trip()
        self.ok("PATCH", f"/trips/{self.walk}", {
            "kit": [{"name": "Helmet", "count": 3}, {"name": "ice axe", "count": 2}],
            "duties": [{"name": "Washing up", "people": 2}, {"name": "fire", "people": 1}]})
        for who in (self.ann, self.bob, self.cy, self.di):
            self.join(self.walk, who)
        self.take_all()

    def take_all(self):
        url = f"/trips/{self.walk}"
        self.ok("POST", f"{url}/kit/take", {"name": "helmet", "count": 1}, who=self.ann)
        self.ok("POST", f"{url}/kit/take", {"name": "ice axe", "count": 1}, who=self.ann)
        self.ok("POST", f"{url}/kit/take", {"name": "helmet", "count": 1}, who=self.bob)
        car = self.ok("POST", f"{url}/cars", {"seats": 3, "from": "Pub", "leaves_at": LEAVES}, who=self.ann)["id"]
        self.ok("POST", f"{url}/cars/{car}/ride", {}, who=self.bob)
        self.ok("POST", f"{url}/duties", {"name": "fire"}, who=self.bob)
        self.ok("POST", f"{url}/duties", {"name": "washing up"}, who=self.bob)

    def cancel(self):
        self.ok("POST", f"/trips/{self.walk}/cancel")

    def restore(self):
        self.ok("POST", f"/trips/{self.walk}/restore")

    def body(self, kind, name):
        return [m["body"] for m in self.mails(kind) if m["to"].startswith(name)][0]

    def check_all_free(self):
        view = self.ok("GET", f"/trips/{self.walk}")
        self.assertEqual([(k["name"], k["free"]) for k in view["kit"]], [("Helmet", 3), ("ice axe", 2)])
        self.assertEqual(self.ok("GET", f"/trips/{self.walk}/cars")["cars"], [])
        listed = self.ok("GET", f"/trips/{self.walk}/duties")["duties"]
        self.assertEqual([(d["name"], d["done_by"]) for d in listed], [("Washing up", []), ("fire", [])])

    def test_cancel_frees_everything_and_keeps_the_lists(self):
        self.cancel()
        self.check_all_free()
        self.assertEqual(self.mails("car_gone"), [])
        # bob's own two duties were mailed to him when he took them; the cancelling mailed nobody more
        self.assertEqual([m["to"] for m in self.mails("duty")], ["bob@example.org"] * 2)

    def test_cancelled_mail_says_what_is_no_longer_yours(self):
        self.cancel()
        self.assertIn("\nNo longer yours: Helmet 1, ice axe 1, your car\n", self.body("cancelled", "ann"))
        self.assertIn("\nNo longer yours: Helmet 1, a seat in a car, Washing up, fire\n", self.body("cancelled", "bob"))
        for quiet in ("cy", "di"):
            self.assertEqual(self.body("cancelled", quiet),
                             f"Hello {'Cy Poe' if quiet == 'cy' else 'Di Fox'},\n\nPeak walk, Saturday 1 May 2027 "
                             "at 09:00, has been cancelled.\n\nboss\n")

    def test_restore_gives_nothing_back_and_tells_those_who_had_something(self):
        self.cancel()
        self.restore()
        self.check_all_free()
        line = "Please take your kit, lift and duties again."
        self.assertIn(line, self.body("reopened", "ann"))
        self.assertIn(line, self.body("reopened", "bob"))
        self.assertNotIn(line, self.body("reopened", "cy"))
        self.assertNotIn(line, self.body("reopened", "di"))
        for name in ("ann", "bob"):
            self.assertEqual(self.standing(self.walk, {"ann": self.ann, "bob": self.bob}[name]), {"status": "going"})

    def test_things_can_be_taken_again_and_the_new_rule_holds_next_time(self):
        self.cancel()
        self.restore()
        self.take_all()
        self.cancel()
        self.check_all_free()
        self.assertEqual(len(self.mails("cancelled")), 8)

    def test_leaver_is_not_told_on_reopening(self):
        self.cancel()
        self.ok("DELETE", f"/members/{self.bob}")
        self.restore()
        self.assertEqual(self.mailed("reopened"), ["ann", "cy", "di"])

    def test_cancelling_the_rest_of_a_series_frees_each_trip(self):
        self.set_time("2027-03-01T12:00:00Z")
        ids = self.ok("POST", "/trips", {"title": "Weekly", "starts_at": "2027-03-21T09:00:00Z", "places": 5,
                                         "repeat": {"every_days": 7, "times": 2},
                                         "kit": [{"name": "Helmet", "count": 2}]})["ids"]
        for trip in ids:
            self.join(trip, self.ann)
            self.ok("POST", f"/trips/{trip}/kit/take", {"name": "helmet", "count": 1}, who=self.ann)
        self.ok("POST", f"/trips/{ids[0]}/cancel", {"series": "rest"})
        for trip in ids:
            self.assertEqual(self.ok("GET", f"/trips/{trip}")["kit"][0]["free"], 2)

    def test_cancel_for_too_few_frees_things_too(self):
        short = self.trip(places=5, title="Short")
        self.ok("PATCH", f"/trips/{short}", {"needs_at_least": 4, "decide_by": "2027-04-10", "cancel_if_short": True,
                                             "kit": [{"name": "Helmet", "count": 2}]})
        self.join(short, self.ann)
        self.ok("POST", f"/trips/{short}/kit/take", {"name": "helmet", "count": 1}, who=self.ann)
        self.at(OVER)
        view = self.ok("GET", f"/trips/{short}")
        self.assertTrue(view["cancelled"])
        self.assertEqual(view["kit"][0]["free"], 2)
        self.assertIn("No longer yours: Helmet 1", [m for m in self.mails("cancelled")
                                                     if m["subject"].startswith("Short")][0]["body"])

    def test_export_keeps_who_to_tell_and_old_exports_still_load(self):
        self.cancel()
        data = self.ok("GET", "/export")
        data.pop("exported_at")
        saved = [t for t in data["trips"] if t["id"] == self.walk][0]
        self.assertEqual(sorted(saved["freed_at_cancel"]), sorted([self.ann, self.bob]))
        source = self.data / "export.json"
        source.write_text(json.dumps(data))
        fresh = self.data / "fresh"
        fresh.mkdir()
        self.data = fresh
        self.set_time("2027-04-01T12:00:00Z")
        self.open(IMPORT_FILE=str(source))
        self.restore()
        self.assertEqual(sorted(self.mailed("reopened")), ["ann", "bob", "cy", "di"])
        self.assertIn("Please take your kit", self.body("reopened", "ann"))
        self.assertNotIn("Please take your kit", self.body("reopened", "cy"))

    def test_trip_cancelled_before_the_change_keeps_what_people_had(self):
        trip = Trip.from_dict(self.ok("GET", "/export")["trips"][0])
        self.assertEqual(trip.freed_at_cancel, [])  # an export made before this change has no such field
        data = self.ok("GET", "/export")
        for saved in data["trips"]:
            saved.pop("freed_at_cancel", None)
        old = [t for t in data["trips"] if t["id"] == self.walk][0]
        old["cancelled"] = True
        old["booked_at_cancel"] = {"going": old["going"], "waiting": old["waiting"]}
        old["kit_at_cancel"] = {"helmet": [{"member_id": self.ann, "count": 1}, {"member_id": self.bob, "count": 1}],
                                "ice axe": [{"member_id": self.ann, "count": 1}]}
        data.pop("exported_at")
        source = self.data / "old.json"
        source.write_text(json.dumps(data))
        fresh = self.data / "old"
        fresh.mkdir()
        self.data = fresh
        self.set_time("2027-04-01T12:00:00Z")
        self.open(IMPORT_FILE=str(source))
        self.restore()
        self.assertEqual([k["free"] for k in self.ok("GET", f"/trips/{self.walk}")["kit"]], [1, 1])
        self.assertNotIn("Please take your kit", self.body("reopened", "ann"))
        self.cancel()
        self.check_all_free()


if __name__ == "__main__":
    unittest.main()
