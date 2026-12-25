"""Who to ring if something goes wrong."""

import json
import unittest

from club.settings import StartupProblem
from support import NOW, START, ClubTest


class EmergencyTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob = self.members("Ann Lee", "Bob Ray")
        self.walk = self.trip()
        self.url = f"/trips/{self.walk}"

    def log(self):
        return self.ok("GET", "/log")["log"]

    def test_set_replace_delete_own(self):
        self.assertIsNone(self.ok("GET", "/me", who=self.ann)["emergency"])
        self.ok("PUT", "/me/emergency", {"name": "  Sam Lee ", "phone": " 0711 "}, who=self.ann)
        self.assertEqual(self.ok("GET", "/me", who=self.ann)["emergency"], {"name": "Sam Lee", "phone": "0711"})
        self.ok("PUT", "/me/emergency", {"name": "Joe", "phone": "0722"}, who=self.ann)
        self.assertEqual(self.ok("GET", "/me", who=self.ann)["emergency"], {"name": "Joe", "phone": "0722"})
        self.ok("DELETE", "/me/emergency", who=self.ann)
        self.assertIsNone(self.ok("GET", "/me", who=self.ann)["emergency"])
        self.ok("DELETE", "/me/emergency", who=self.ann)

    def test_bad_values(self):
        good = {"name": "Sam", "phone": "07"}
        self.ok("PUT", "/me/emergency", good, who=self.ann)
        for bad in ({}, {"name": "Sam"}, {"phone": "07"}, {"name": "  ", "phone": "07"}, {"name": "Sam", "phone": ""},
                    {"name": "x" * 101, "phone": "07"}, {"name": "Sam", "phone": "9" * 101}, {"name": 5, "phone": "07"},
                    {"name": "Sam", "phone": None}, {"name": ["a"], "phone": "07"}):
            self.refused(400, "PUT", "/me/emergency", bad, who=self.ann)
            self.refused(400, "PUT", f"/members/{self.ann}/emergency", bad)
        self.assertEqual(self.ok("GET", "/me", who=self.ann)["emergency"], good)
        self.ok("PUT", "/me/emergency", {"name": "x" * 100, "phone": "y"}, who=self.ann)

    def test_organiser_for_another(self):
        self.refused(403, "PUT", f"/members/{self.bob}/emergency", {"name": "S", "phone": "1"}, who=self.ann)
        self.refused(403, "DELETE", f"/members/{self.bob}/emergency", who=self.ann)
        self.refused(404, "PUT", "/members/999/emergency", {"name": "S", "phone": "1"})
        self.refused(404, "DELETE", "/members/999/emergency")
        self.ok("PUT", f"/members/{self.bob}/emergency", {"name": "S", "phone": "1"})
        self.assertEqual(self.ok("GET", "/me", who=self.bob)["emergency"], {"name": "S", "phone": "1"})
        self.ok("DELETE", f"/members/{self.bob}/emergency")
        self.assertIsNone(self.ok("GET", "/me", who=self.bob)["emergency"])
        self.ok("DELETE", f"/members/{self.ann}")
        self.refused(404, "PUT", f"/members/{self.ann}/emergency", {"name": "S", "phone": "1"})

    def test_log(self):
        before = len(self.log())
        self.ok("PUT", "/me/emergency", {"name": "S", "phone": "1"}, who=self.ann)
        self.refused(400, "PUT", f"/members/{self.bob}/emergency", {})
        self.ok("DELETE", f"/members/{self.bob}/emergency")
        self.assertEqual(len(self.log()), before + 1)    # ann's own is in the log too
        before += 1
        self.ok("PUT", f"/members/{self.bob}/emergency", {"name": "S", "phone": "1"})
        self.ok("PUT", f"/members/{self.bob}/emergency", {"name": "S", "phone": "1"})
        self.ok("DELETE", f"/members/{self.bob}/emergency")
        new = self.log()[before:]
        self.assertEqual(len(new), 2)
        for entry in new:
            self.assertEqual((entry["by"], entry["member"], entry["trip_id"]), ("boss@example.org", "bob@example.org", None))

    def test_trip_list(self):
        self.join(self.walk, self.bob)
        self.join(self.walk, self.ann, guest="Gus")
        self.ok("PUT", "/me/emergency", {"name": "Sam", "phone": "07"}, who=self.ann)
        got = self.ok("GET", self.url + "/emergency")
        self.assertEqual(got, {"people": [
            {"member_id": self.bob, "name": "Bob Ray", "guest_name": None, "guests": [], "emergency": None},
            {"member_id": self.ann, "name": "Ann Lee", "guest_name": "Gus", "guests": ["Gus"], "emergency": {"name": "Sam", "phone": "07"}}]})
        self.refused(403, "GET", self.url + "/emergency", who=self.ann)
        self.refused(404, "GET", "/trips/999/emergency")
        self.ok("PUT", self.url + "/leader", {"member_id": self.bob})
        self.refused(403, "GET", self.url + "/emergency", who=self.bob)
        self.ok("POST", self.url + "/cancel", {})
        self.assertEqual(len(self.ok("GET", self.url + "/emergency")["people"]), 2)

    def test_started_trip_still_answers(self):
        self.join(self.walk, self.bob)
        self.set_time("2027-05-01T09:00:00Z")
        self.assertEqual(len(self.ok("GET", self.url + "/emergency")["people"]), 1)

    def test_shown_nowhere_else(self):
        self.join(self.walk, self.bob)
        self.ok("PUT", "/me/emergency", {"name": "Zorbo", "phone": "0799123"}, who=self.bob)
        self.ok("PUT", self.url + "/leader", {"member_id": self.bob})
        self.ok("POST", self.url + "/cancel", {})
        self.ok("POST", self.url + "/restore", {})
        for who in (1, self.ann, self.bob):
            for path in (self.url, "/trips", "/me/trips", self.url + "/sheet"):
                got, reply = self.call("GET", path, None, who)
                self.assertNotIn("Zorbo", json.dumps(reply))
                self.assertNotIn("0799123", json.dumps(reply))
        for mail in self.mails():
            self.assertNotIn("Zorbo", json.dumps(mail))
            self.assertNotIn("0799123", json.dumps(mail))

    def test_export_and_old_import(self):
        self.ok("PUT", "/me/emergency", {"name": "Sam", "phone": "07"}, who=self.ann)
        data = self.ok("GET", "/export")
        mine = [m for m in data["members"] if m["id"] == self.ann][0]
        self.assertEqual(mine["emergency"], {"name": "Sam", "phone": "07"})
        for item in data["members"]:
            del item["emergency"]
        path = self.data / "old.json"
        path.write_text(json.dumps(data))
        self.data = self.data / "fresh"
        self.data.mkdir()
        self.set_time(NOW)
        self.open(IMPORT_FILE=str(path))
        self.assertIsNone(self.ok("GET", "/me", who=self.ann)["emergency"])


class RequiredTest(ClubTest):
    config = {"emergency_required": True}

    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cat = self.members("Ann Lee", "Bob Ray", "Cat Fox")
        self.walk = self.trip(places=1)
        self.url = f"/trips/{self.walk}"

    def test_sign_up_refused_without_contact(self):
        self.refused(409, "POST", self.url + "/signup", {}, who=self.ann)
        self.assertEqual(self.standing(self.walk, self.ann)["status"], "none")
        self.ok("PUT", "/me/emergency", {"name": "S", "phone": "1"}, who=self.ann)
        self.join(self.walk, self.ann)
        self.assertEqual(self.standing(self.walk, self.ann)["status"], "going")

    def test_waiting_also_refused(self):
        self.ok("PUT", "/me/emergency", {"name": "S", "phone": "1"}, who=self.ann)
        self.join(self.walk, self.ann)
        self.refused(409, "POST", self.url + "/signup", {}, who=self.bob)

    def test_organiser_for_someone_and_existing_bookings_allowed(self):
        self.ok("PATCH", self.url, {"places": 5})
        self.ok("POST", self.url + "/signup", {"member_id": self.ann})
        self.assertEqual(self.standing(self.walk, self.ann)["status"], "going")
        self.ok("POST", self.url + "/signup", {"guest_name": "Gus"}, who=self.ann)
        self.ok("POST", self.url + "/signup", {"member_id": self.bob})
        self.ok("POST", self.url + "/signup", {"guest_name": "Gus"}, who=self.bob)
        self.ok("PUT", "/me/emergency", {"name": "S", "phone": "1"}, who=self.ann)
        self.ok("DELETE", "/me/emergency", who=self.ann)
        self.assertEqual(self.standing(self.walk, self.ann)["status"], "going")

    def test_moving_up_from_the_waiting_list_needs_no_contact(self):
        self.ok("POST", self.url + "/signup", {"member_id": self.ann})
        self.ok("POST", self.url + "/signup", {"member_id": self.bob})
        self.leave(self.walk, self.ann)
        self.assertNotEqual(self.standing(self.walk, self.bob)["status"], "none")


class SettingTest(ClubTest):
    def test_default_changes_nothing(self):
        ann = self.member("Ann Lee")
        walk = self.trip()
        self.join(walk, ann)

    def test_bad_values(self):
        for value in ("yes", 1, 0, None, [], "true"):
            (self.data / "config.json").write_text(json.dumps({"emergency_required": value}))
            with self.assertRaises(StartupProblem):
                self.open()


if __name__ == "__main__":
    unittest.main()
