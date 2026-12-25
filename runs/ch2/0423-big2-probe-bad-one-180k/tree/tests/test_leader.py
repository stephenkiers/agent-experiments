"""A leader for each trip."""

import unittest

from support import ClubTest, NOW, START


class LeaderTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cat = self.members("Ann Lee", "Bob Ray", "Cat Fox")
        self.walk = self.trip(places=5)
        for who in (self.ann, self.bob):
            self.join(self.walk, who)
        self.url = f"/trips/{self.walk}"

    def log(self):
        return self.ok("GET", "/log")["log"]

    def test_default_none_and_named(self):
        for who in (1, self.ann):
            view = self.ok("GET", self.url, who=who)
            self.assertIsNone(view["leader_id"])
            self.assertIsNone(view["leader_name"])
        self.ok("PUT", self.url + "/leader", {"member_id": self.ann})
        self.assertEqual(self.ok("GET", self.url, who=self.ann)["leader_name"], "Ann Lee")
        self.assertEqual(self.ok("GET", self.url, who=self.bob)["leader_name"], "Ann L.")
        self.assertEqual(self.ok("GET", self.url, who=1)["leader_name"], "Ann Lee")
        listed = self.ok("GET", "/trips", who=self.bob)["trips"][0]
        self.assertEqual((listed["leader_id"], listed["leader_name"]), (self.ann, "Ann L."))

    def test_mail_rules(self):
        self.ok("PUT", self.url + "/leader", {"member_id": self.ann})
        self.assertEqual(self.mailed("leader_named"), ["ann"])
        self.assertIn("Peak walk", self.mails("leader_named")[0]["body"])
        self.ok("PUT", self.url + "/leader", {"member_id": self.ann})
        self.assertEqual(self.mailed("leader_named"), ["ann"])
        self.ok("PUT", self.url + "/leader", {"member_id": self.bob})
        self.assertEqual(self.mailed("leader_named"), ["ann", "bob"])
        self.ok("PUT", self.url + "/leader", {"member_id": None})
        self.assertEqual(self.mailed("leader_named"), ["ann", "bob"])
        self.assertIsNone(self.ok("GET", self.url)["leader_id"])

    def test_organiser_naming_self_gets_no_mail(self):
        self.join(self.walk, 1)
        self.ok("PUT", self.url + "/leader", {"member_id": 1})
        self.assertEqual(self.mails("leader_named"), [])
        self.assertEqual(self.ok("GET", self.url)["leader_id"], 1)

    def test_refusals(self):
        self.refused(403, "PUT", self.url + "/leader", {"member_id": self.ann}, who=self.ann)
        self.refused(404, "PUT", "/trips/999/leader", {"member_id": self.ann})
        self.refused(400, "PUT", self.url + "/leader", {})
        for bad in ("1", 1.5, True, [1]):
            self.refused(400, "PUT", self.url + "/leader", {"member_id": bad})
        self.refused(409, "PUT", self.url + "/leader", {"member_id": self.cat})
        self.refused(409, "PUT", self.url + "/leader", {"member_id": 999})
        self.ok("PUT", self.url + "/leader", {"member_id": self.ann})
        self.ok("POST", self.url + "/cancel", {})
        self.refused(409, "PUT", self.url + "/leader", {"member_id": self.bob})
        self.refused(409, "PUT", self.url + "/leader", {"member_id": None})
        self.assertEqual(self.ok("GET", self.url)["leader_id"], self.ann)
        self.ok("POST", self.url + "/restore", {})
        self.assertEqual(self.ok("GET", self.url)["leader_id"], self.ann)
        self.set_time("2027-05-01T09:00:00Z")
        self.refused(409, "PUT", self.url + "/leader", {"member_id": self.bob})

    def test_leader_who_drops_stops_leading_and_contacts_told(self):
        self.ok("PUT", self.url + "/leader", {"member_id": self.ann})
        self.leave(self.walk, self.ann)
        self.assertIsNone(self.ok("GET", self.url)["leader_id"])
        self.assertEqual(self.mailed("leader_gone"), ["boss"])
        mail = self.mails("leader_gone")[0]
        self.assertIn("Ann Lee", mail["body"])
        self.assertIn("Peak walk", mail["body"])
        self.assertEqual(self.mailed("leader_named"), ["ann"])

    def test_dropped_by_organiser_clears_leader(self):
        self.ok("PUT", self.url + "/leader", {"member_id": self.bob})
        self.ok("POST", f"{self.url}/dropout", {"member_id": self.bob})
        self.assertIsNone(self.ok("GET", self.url)["leader_id"])
        self.assertEqual(self.mailed("leader_gone"), ["boss"])

    def test_non_leader_drop_sends_nothing(self):
        self.ok("PUT", self.url + "/leader", {"member_id": self.ann})
        self.leave(self.walk, self.bob)
        self.assertEqual(self.mails("leader_gone"), [])
        self.assertEqual(self.ok("GET", self.url)["leader_id"], self.ann)

    def test_sheet_for_leader(self):
        self.refused(403, "GET", self.url + "/sheet", who=self.ann)
        self.ok("PUT", self.url + "/leader", {"member_id": self.ann})
        text = self.ok("GET", self.url + "/sheet", who=self.ann)["text"]
        self.assertIn("Ann Lee:", text)
        self.assertIn("Bob R.:", text)
        self.assertNotIn("Bob Ray", text)
        self.refused(403, "GET", self.url + "/sheet", who=self.bob)
        self.assertIn("Bob Ray", self.ok("GET", self.url + "/sheet")["text"])

    def test_sheet_for_leader_hides_rooms_while_held(self):
        self.ok("PUT", self.url + "/leader", {"member_id": self.ann})
        self.ok("PUT", self.url + "/rooms", {"rooms": [{"name": "Loft", "beds": 4, "accessible": False}]})
        self.ok("POST", self.url + "/cabins/hold", {})
        text = self.ok("GET", self.url + "/sheet", who=self.ann)["text"]
        going = [line for line in text.splitlines() if line.startswith(("Ann", "Bob"))]
        self.assertEqual(len(going), 2)
        self.assertTrue(all(line.endswith("no room") for line in going), going)
        full = self.ok("GET", self.url + "/sheet")["text"]
        self.assertIn("Loft", full)

    def test_log_entries(self):
        before = len(self.log())
        self.refused(403, "PUT", self.url + "/leader", {"member_id": self.ann}, who=self.ann)
        self.refused(409, "PUT", self.url + "/leader", {"member_id": self.cat})
        self.assertEqual([e["refused"] is None for e in self.log()[before:]], [False])
        before = len(self.log())
        self.ok("PUT", self.url + "/leader", {"member_id": self.ann})
        self.ok("PUT", self.url + "/leader", {"member_id": self.ann})
        self.ok("PUT", self.url + "/leader", {"member_id": None})
        self.ok("PUT", self.url + "/leader", {"member_id": None})
        new = self.log()[before:]
        self.assertEqual(len(new), 2)
        for entry in new:
            self.assertEqual((entry["by"], entry["member"], entry["trip_id"]), ("boss@example.org", "ann@example.org", self.walk))
        self.assertNotEqual(new[0]["action"], new[1]["action"])

    def test_export_and_old_import(self):
        self.ok("PUT", self.url + "/leader", {"member_id": self.ann})
        data = self.ok("GET", "/export")
        self.assertEqual(data["trips"][0]["leader_id"], self.ann)
        import json
        for item in data["trips"]:
            del item["leader_id"]
        path = self.data / "old.json"
        path.write_text(json.dumps(data))
        self.data = self.data / "fresh"
        self.data.mkdir()
        self.set_time(NOW)
        self.open(IMPORT_FILE=str(path))
        self.assertIsNone(self.ok("GET", self.url)["leader_id"])


if __name__ == "__main__":
    unittest.main()
