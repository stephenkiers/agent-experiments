"""The name people actually use."""

import json
import unittest

from support import NOW, START, ClubTest


class KnownAsTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.peggy = self.member("Margaret Hughes")
        self.bob = self.member("Bob Ray")
        self.walk = self.trip()
        self.url = f"/trips/{self.walk}"
        self.join(self.walk, self.peggy)
        self.join(self.walk, self.bob)

    def known(self, value, who=None):
        return self.ok("PATCH", "/me", {"known_as": value}, who=who or self.peggy)

    def test_names_everywhere(self):
        self.known("Peggy")
        meal = self.ok("POST", f"{self.url}/meals", {"name": "Stew", "kind": "dinner"})["id"]
        self.ok("POST", f"{self.url}/meals/{meal}/volunteer", {"role": "cook"}, who=self.peggy)
        for who, expected in ((self.bob, "Peggy H."), (1, "Peggy Hughes"), (self.peggy, "Peggy Hughes")):
            self.assertEqual(self.ok("GET", f"{self.url}/meals", who=who)["meals"][0]["cook_name"], expected)
        self.assertEqual(self.ok("GET", self.url, who=self.bob)["going"][0]["name"], "Peggy H.")
        names = [p["name"] for p in self.ok("GET", self.url)["going"]]
        self.assertEqual(names[0], "Peggy Hughes")

    def test_own_page_and_export_keep_entered_name(self):
        reply = self.known("Peggy")
        self.assertEqual((reply["name"], reply["known_as"]), ("Margaret Hughes", "Peggy"))
        self.assertEqual(self.ok("GET", "/me", who=self.peggy)["name"], "Margaret Hughes")
        entry = [m for m in self.ok("GET", "/export")["members"] if m["id"] == self.peggy][0]
        self.assertEqual((entry["name"], entry["known_as"]), ("Margaret Hughes", "Peggy"))

    def test_single_word_name_is_replaced(self):
        solo = self.member("Marge")
        self.join(self.walk, solo)
        self.known("Peggy", who=solo)
        names = [p["name"] for p in self.ok("GET", self.url)["going"]]
        self.assertIn("Peggy", names)
        self.assertEqual(self.ok("GET", self.url, who=self.bob)["going"][-1]["name"], "Peggy")

    def test_clearing_and_blank(self):
        self.known("Peggy")
        self.known("  ")
        self.assertIsNone(self.ok("GET", "/me", who=self.peggy)["known_as"])
        self.assertEqual(self.ok("GET", self.url, who=self.bob)["going"][0]["name"], "Margaret H.")
        self.known("  Peggy ")
        self.assertEqual(self.ok("GET", "/me", who=self.peggy)["known_as"], "Peggy")
        self.known(None)
        self.assertEqual(self.ok("GET", self.url)["going"][0]["name"], "Margaret Hughes")

    def test_bad_values(self):
        for bad in ("Peg gy", "x" * 31, 5, ["a"], True):
            self.refused(400, "PATCH", "/me", {"known_as": bad}, who=self.peggy)
            self.refused(400, "PATCH", f"/members/{self.peggy}", {"known_as": bad})
            self.refused(400, "POST", "/members", {"email": "z@example.org", "name": "Zed", "phone": "1",
                                                   "organiser": False, "known_as": bad})
        self.known("x" * 30)
        self.assertIsNone(self.ok("GET", "/me", who=self.bob)["known_as"])

    def test_patch_me_needs_something(self):
        self.refused(400, "PATCH", "/me", {}, who=self.peggy)
        self.refused(400, "PATCH", "/me", {"other": 1}, who=self.peggy)
        self.ok("PATCH", "/me", {"timezone": "Asia/Bishkek", "known_as": "Peggy"}, who=self.peggy)
        me = self.ok("GET", "/me", who=self.peggy)
        self.assertEqual((me["timezone"], me["known_as"]), ("Asia/Bishkek", "Peggy"))

    def test_organiser_sets_it(self):
        self.ok("PATCH", f"/members/{self.peggy}", {"known_as": "Peggy"})
        self.assertEqual(self.ok("GET", "/me", who=self.peggy)["known_as"], "Peggy")
        self.ok("PATCH", f"/members/{self.peggy}", {"name": "Margaret Smith"})
        me = self.ok("GET", "/me", who=self.peggy)
        self.assertEqual((me["name"], me["known_as"]), ("Margaret Smith", "Peggy"))
        self.assertEqual(self.ok("GET", self.url, who=self.bob)["going"][0]["name"], "Peggy S.")
        new = self.ok("POST", "/members", {"email": "zed@example.org", "name": "Zachary Dunn", "phone": "1",
                                           "organiser": False, "known_as": "Zed"})["id"]
        self._emails[new] = "zed@example.org"
        self.assertEqual(self.ok("GET", "/me", who=new)["known_as"], "Zed")

    def test_mail_uses_name_but_old_mail_stays(self):
        self.ok("POST", f"{self.url}/cancel", {})
        before = len(self.mails())
        self.known("Peggy")
        self.assertEqual(len(self.mails()), before)
        other = self.trip(title="Second walk")
        self.join(other, self.peggy)
        self.ok("POST", f"/trips/{other}/cancel", {})
        old, new = [m for m in self.mails("cancelled") if m["to"].startswith("margaret")]
        self.assertIn("Hello Margaret Hughes", old["body"])
        self.assertIn("Hello Peggy Hughes", new["body"])

    def test_settled_accounts_follow(self):
        self.ok("POST", f"{self.url}/costs", {"description": "Hut", "amount": "10.00", "paid_by": self.peggy})
        self.set_time("2027-05-01T09:00:00Z")
        self.ok("POST", f"{self.url}/settle", {})
        self.known("Peggy")
        mine = self.ok("GET", f"{self.url}/settlement", who=self.peggy)
        self.assertEqual(mine["shares"][0]["name"], "Peggy Hughes")
        self.assertEqual(mine["payments"][0]["to_name"], "Peggy Hughes")
        seen = self.ok("GET", f"{self.url}/settlement", who=self.bob)
        self.assertEqual(seen["payments"][0]["to_name"], "Peggy H.")
        organiser = self.ok("GET", f"{self.url}/settlement")
        self.assertIn("Peggy Hughes", [s["name"] for s in organiser["shares"]])
        self.known(None)
        organiser = self.ok("GET", f"{self.url}/settlement")
        self.assertIn("Margaret Hughes", [s["name"] for s in organiser["shares"]])

    def test_old_export_loads(self):
        data = self.ok("GET", "/export")
        for item in data["members"]:
            del item["known_as"]
        path = self.data / "old.json"
        path.write_text(json.dumps(data))
        self.data = self.data / "fresh"
        self.data.mkdir()
        self.set_time(NOW)
        self.open(IMPORT_FILE=str(path))
        self.assertIsNone(self.ok("GET", "/me", who=self.peggy)["known_as"])


if __name__ == "__main__":
    unittest.main()
