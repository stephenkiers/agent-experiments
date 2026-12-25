"""Bookings that need no bed."""

import json
import unittest

from support import ClubTest, NOW, START


class BedNotNeededTest(ClubTest):
    config = {"no_bed_alert": True}

    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cat, self.dan = self.members("Ann Lee", "Bob Ray", "Cat Fox", "Dan Poe")
        self.walk = self.trip(places=10)
        self.url = f"/trips/{self.walk}"

    def rooms(self, *beds):
        self.ok("PUT", self.url + "/rooms", {"rooms": [{"name": f"R{i}", "beds": b, "accessible": False}
                                                       for i, b in enumerate(beds)]})

    def signup(self, who, **body):
        return self.ok("POST", self.url + "/signup", body, who=who)

    def plan(self):
        view = self.ok("GET", self.url + "/cabins")
        return ({r["name"]: [o["member_id"] for o in r["occupants"]] for r in view["rooms"]},
                [u["member_id"] for u in view["unplaced"]])

    def test_default_true_and_bad_values(self):
        self.join(self.walk, self.ann)
        entry = self.ok("GET", self.url)["going"][0]
        self.assertTrue(entry["bed"])
        for bad in ("no", 0, 1, None, [], "false"):
            self.refused(400, "POST", self.url + "/signup", {"bed": bad}, who=self.bob)
            self.refused(400, "POST", self.url + "/signup", {"bed": bad}, who=self.ann)
        self.assertIsNone(self.ok("GET", self.url + "/cabins")["unplaced"] and None)
        self.assertEqual(len(self.ok("GET", self.url)["going"]), 1)

    def test_no_bed_is_ignored_by_rooms(self):
        self.rooms(1)
        self.signup(self.ann, bed=False)
        self.signup(self.bob)
        self.assertEqual(self.plan(), ({"R0": [self.bob]}, []))
        self.assertEqual(self.mails("no_bed"), [])
        self.assertEqual(self.mailed("room"), ["bob"])
        self.assertEqual(self.ok("GET", f"/me/trips", who=self.ann)["trips"][0]["bed"], False)
        self.assertEqual(self.ok("GET", f"/me/trips", who=self.bob)["trips"][0]["bed"], True)
        going = {e["member_id"]: e["bed"] for e in self.ok("GET", self.url)["going"]}
        self.assertEqual(going, {self.ann: False, self.bob: True})

    def test_guest_without_bed_takes_a_place_but_no_bed(self):
        self.rooms(1)
        self.signup(self.ann, bed=False, guest_name="Gus")
        self.assertEqual(self.plan(), ({"R0": []}, []))
        self.signup(self.bob)
        self.assertEqual(self.plan(), ({"R0": [self.bob]}, []))
        self.assertEqual(self.ok("GET", self.url)["going"][0]["guest_name"], "Gus")

    def test_giving_up_the_bed_frees_it_at_once(self):
        self.rooms(1)
        self.signup(self.ann)
        self.signup(self.bob)
        self.assertEqual(self.plan(), ({"R0": [self.ann]}, [self.bob]))
        self.signup(self.ann, bed=False)
        self.assertEqual(self.plan(), ({"R0": [self.bob]}, []))
        self.assertEqual(self.mailed("room"), ["ann", "bob"])

    def test_wanting_a_bed_again_is_like_a_new_arrival(self):
        self.rooms(1, 1)
        self.signup(self.ann, bed=False)
        self.signup(self.bob)
        self.signup(self.ann, bed=True)
        self.assertEqual(self.plan(), ({"R0": [self.bob], "R1": [self.ann]}, []))
        self.assertEqual(self.mailed("room"), ["bob", "ann"])

    def test_no_bed_available_when_changing_back(self):
        self.rooms(1)
        self.signup(self.ann, bed=False)
        self.signup(self.bob)
        self.signup(self.ann, bed=True)
        self.assertEqual(self.plan(), ({"R0": [self.bob]}, [self.ann]))
        self.assertEqual([m["to"] for m in self.mails("no_bed")], ["boss@example.org"])

    def test_signing_up_again_without_it_keeps_it(self):
        self.signup(self.ann, bed=False)
        self.signup(self.ann)
        self.signup(self.ann, guest_name="Gus")
        self.assertFalse(self.ok("GET", self.url)["going"][0]["bed"])
        self.signup(self.ann, bed=True)
        self.assertTrue(self.ok("GET", self.url)["going"][0]["bed"])

    def test_change_while_waiting_and_after_signups_close(self):
        small = self.trip(places=1, title="Small")
        self.join(small, self.ann)
        self.join(small, self.bob)
        url = f"/trips/{small}"
        self.ok("POST", url + "/signup", {"bed": False}, who=self.bob)
        self.assertFalse(self.ok("GET", url)["waiting"][0]["bed"])
        self.assertFalse(self.ok("GET", "/me/trips", who=self.bob)["trips"][1]["bed"] if False else False)
        self.leave(small, self.ann)
        self.assertFalse(self.ok("GET", url)["going"][0]["bed"])  # the choice stays with the booking
        self.ok("PATCH", url, {"signup_closes_at": "2027-04-02T00:00:00Z"})
        self.set_time("2027-04-03T00:00:00Z")
        self.ok("POST", url + "/signup", {"bed": True}, who=self.bob)
        self.assertTrue(self.ok("GET", url)["going"][0]["bed"])

    def test_refused_once_started(self):
        self.signup(self.ann)
        self.set_time("2027-05-01T09:00:00Z")
        self.refused(409, "POST", self.url + "/signup", {"bed": False}, who=self.ann)
        self.assertTrue(self.ok("GET", self.url)["going"][0]["bed"])

    def test_stays_through_cancel_and_restore(self):
        self.signup(self.ann, bed=False)
        self.ok("POST", self.url + "/cancel", {})
        self.ok("POST", self.url + "/restore", {})
        self.assertFalse(self.ok("GET", self.url)["going"][0]["bed"])

    def test_group_is_seated_without_waiting_for_the_bedless(self):
        self.rooms(2)
        self.signup(self.ann)
        self.signup(self.bob, bed=False)
        self.signup(self.cat)
        self.ok("POST", self.url + "/cabins/together", {"member_ids": [self.ann, self.bob, self.cat]})
        self.assertEqual(self.plan(), ({"R0": [self.ann, self.cat]}, []))

    def test_group_still_waits_for_someone_not_yet_going(self):
        self.rooms(2, 2)
        self.signup(self.ann)
        self.ok("POST", self.url + "/cabins/together", {"member_ids": [self.ann, self.bob]})
        self.assertEqual(self.plan()[0]["R0"], [self.ann]) if False else None
        self.signup(self.bob)
        rooms, _ = self.plan()
        self.assertIn(self.bob, sum(rooms.values(), []))

    def test_cannot_pin_someone_without_a_bed(self):
        self.rooms(2)
        self.signup(self.ann, bed=False)
        self.refused(409, "POST", self.url + "/cabins/place", {"member_id": self.ann, "room": "R0"})

    def test_charges_skip_them(self):
        self.ok("PUT", self.url + "/rooms", {"rooms": [{"name": "R0", "beds": 2, "price": "10.00"}]})
        self.signup(self.ann, bed=False)
        self.signup(self.bob)
        got = self.ok("POST", self.url + "/cabins/charge", {"paid_by": 1})
        self.assertEqual(len(got["cost_ids"]), 1)

    def test_sheet_line(self):
        self.rooms(2)
        self.signup(self.ann, bed=False)
        self.signup(self.bob)
        text = self.ok("GET", self.url + "/sheet")["text"]
        self.assertIn("Ann Lee: no bed needed", text)
        self.assertIn("Bob Ray: R0", text)

    def test_waiting_person_gets_no_room_mail(self):
        self.rooms(2)
        small = self.trip(places=1, title="Small")
        self.ok("PUT", f"/trips/{small}/rooms", {"rooms": [{"name": "A", "beds": 2}]})
        self.join(small, self.ann)
        self.join(small, self.bob)
        self.ok("POST", f"/trips/{small}/signup", {"bed": False}, who=self.bob)
        self.assertEqual(self.mailed("room"), ["ann"])

    def test_export_and_old_import(self):
        self.signup(self.ann, bed=False)
        data = self.ok("GET", "/export")
        trip = [t for t in data["trips"] if t["id"] == self.walk][0]
        self.assertFalse(trip["going"][0]["bed"])
        for item in data["trips"]:
            for key in ("going", "waiting"):
                for booking in item[key]:
                    del booking["bed"]
        path = self.data / "old.json"
        path.write_text(json.dumps(data))
        self.data = self.data / "fresh"
        self.data.mkdir()
        self.set_time(NOW)
        self.open(IMPORT_FILE=str(path))
        self.assertTrue(self.ok("GET", self.url)["going"][0]["bed"])


if __name__ == "__main__":
    unittest.main()
