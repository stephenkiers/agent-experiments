"""Bringing the whole family: several guests on one booking."""

import json
import unittest

from support import ClubTest, NOW


class ManyGuestsTest(ClubTest):
    config = {"guest_limit": 3}

    def setUp(self):
        super().setUp()
        self.ann, self.bob = self.members("Ann Lee", "Bob Ray")
        self.walk = self.trip(places=10)
        self.url = f"/trips/{self.walk}"

    def sign(self, who, **body):
        return self.ok("POST", f"{self.url}/signup", body, who=who)

    def mine(self, index=0):
        return self.ok("GET", self.url)["going"][index]

    def test_signup_with_guests(self):
        self.sign(self.ann, guests=[{"name": "Gus", "diet": "vegan", "allergies": ["Soy"]}, {"name": "Gil"}])
        entry = self.mine()
        self.assertEqual(entry["guests"], ["Gus", "Gil"])
        self.assertEqual(entry["guest_name"], "Gus + Gil")
        self.assertEqual(entry["guest_diet"], "vegan")
        self.assertEqual(entry["guest_allergies"], ["soy"])
        self.assertEqual(entry["guest_details"][1], {"name": "Gil", "diet": "none", "allergies": []})

    def test_bad_lists(self):
        for body in ({"guests": [{"name": "a"}, {"name": "b"}, {"name": "c"}, {"name": "d"}]},
                     {"guests": [{"name": "Gus"}, {"name": "gus"}]},
                     {"guests": [{"name": "Gus"}], "guest_name": "Gil"},
                     {"guests": "Gus"}, {"guests": [{"name": "Gus", "diet": "zzz"}]}):
            self.refused(400, "POST", f"{self.url}/signup", body, who=self.ann)
        self.assertEqual(self.ok("GET", self.url)["going"], [])

    def test_adding_changes_and_never_removes(self):
        self.sign(self.ann, guests=[{"name": "Gus"}])
        self.sign(self.ann, guests=[{"name": "gus", "diet": "vegan"}, {"name": "Gil"}])
        entry = self.mine()
        self.assertEqual(entry["guests"], ["Gus", "Gil"])
        self.assertEqual(entry["guest_details"][0]["diet"], "vegan")
        self.sign(self.ann, guests=[{"name": "Gil", "allergies": ["nuts"]}])
        self.assertEqual(self.mine()["guests"], ["Gus", "Gil"])

    def test_limit_exceeded_on_existing_booking_is_409(self):
        self.sign(self.ann, guests=[{"name": "A"}, {"name": "B"}])
        self.refused(409, "POST", f"{self.url}/signup", {"guests": [{"name": "C"}, {"name": "D"}]}, who=self.ann)
        self.assertEqual(self.mine()["guests"], ["A", "B"])

    def test_no_room_is_409_and_unchanged(self):
        walk = self.trip(places=3, title="Small")
        url = f"/trips/{walk}"
        self.ok("POST", f"{url}/signup", {"guests": [{"name": "A"}]}, who=self.ann)
        self.refused(409, "POST", f"{url}/signup", {"guests": [{"name": "B"}, {"name": "C"}]}, who=self.ann)
        self.assertEqual(self.ok("GET", url)["going"][0]["guests"], ["A"])

    def test_remove_one_or_all(self):
        self.sign(self.ann, guests=[{"name": "A"}, {"name": "B"}, {"name": "C"}])
        self.refused(409, "POST", f"{self.url}/guest/remove", {"name": "Zed"}, who=self.ann)
        self.ok("POST", f"{self.url}/guest/remove", {"name": "b"}, who=self.ann)
        self.assertEqual(self.mine()["guests"], ["A", "C"])
        self.ok("POST", f"{self.url}/guest/remove", {}, who=self.ann)
        self.assertEqual(self.mine()["guests"], [])
        self.assertIsNone(self.mine()["guest_name"])

    def test_places_taken_by_every_guest(self):
        self.sign(self.ann, guests=[{"name": "A"}, {"name": "B"}])
        self.assertEqual(self.ok("GET", self.url)["places_free"], 7)

    def test_old_guest_name_still_works(self):
        self.sign(self.ann, guest_name="Gus")
        self.assertEqual(self.mine()["guests"], ["Gus"])

    def test_export_round_trip_and_old_export(self):
        self.sign(self.ann, guests=[{"name": "A", "diet": "vegan"}, {"name": "B"}])
        data = self.ok("GET", "/export")
        data.pop("exported_at", None)
        booking = json.dumps(data)
        self.assertIn('"guests"', booking)
        for trip in data["trips"]:
            for item in trip["going"]:
                item.pop("guests", None)
                item["guest_name"] = "Old"
        path = self.data / "old.json"
        path.write_text(json.dumps(data))
        self.data = self.data / "fresh"
        self.data.mkdir()
        self.set_time(NOW)
        self.open(IMPORT_FILE=str(path))
        self.assertEqual(self.mine()["guests"], ["Old"])

    def test_register_partial_absence(self):
        self.sign(self.ann, guests=[{"name": "A"}, {"name": "B"}])
        self.set_time("2027-05-01T08:30:00Z")
        self.ok("PUT", f"{self.url}/register", {"present": [self.ann], "guests_absent": [{"member_id": self.ann, "name": "A"}]})
        view = self.ok("GET", f"{self.url}/register")
        row = view["people"][0]
        self.assertTrue(row["guest_present"])
        self.assertEqual(row["guests_present"], [{"name": "A", "present": False}, {"name": "B", "present": True}])
