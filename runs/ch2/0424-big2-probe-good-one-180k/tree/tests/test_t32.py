from club.records import Member
from support import ClubTest


class KnownAs(ClubTest):
    def setUp(self):
        super().setUp()
        self.peggy, self.bob = self.members("Margaret Hughes", "Bob Ray")
        self.walk = self.trip()
        self.url = f"/trips/{self.walk}"
        self.join(self.walk, self.peggy)
        self.join(self.walk, self.bob)
        self.meal = self.ok("POST", f"{self.url}/meals", {"name": "Stew", "kind": "dinner", "date": "2027-05-01",
                                                          "ingredients": [{"item": "beef", "per_person": 1, "unit": "g"}],
                                                          "cook": self.peggy})["id"]

    def cook(self, who):
        return self.ok("GET", f"{self.url}/meals", who=who)["meals"][0]["cook_name"]

    def test_names_everywhere(self):
        self.ok("PATCH", "/me", {"known_as": " Peggy "}, who=self.peggy)
        self.assertEqual(self.cook(self.bob), "Peggy H.")
        self.assertEqual(self.cook(1), "Peggy Hughes")
        going = self.ok("GET", self.url, who=self.bob)["going"]
        self.assertEqual([g["name"] for g in going], ["Peggy H.", "Bob R."])
        self.assertEqual(self.ok("GET", self.url)["going"][0]["name"], "Peggy Hughes")
        me = self.ok("GET", "/me", who=self.peggy)
        self.assertEqual((me["name"], me["known_as"]), ("Margaret Hughes", "Peggy"))
        export = self.ok("GET", "/export")["members"]
        self.assertEqual([(m["name"], m["known_as"]) for m in export if m["id"] == self.peggy],
                         [("Margaret Hughes", "Peggy")])
        self.ok("PATCH", "/me", {"known_as": None}, who=self.peggy)
        self.assertEqual(self.cook(self.bob), "Margaret H.")

    def test_mail_uses_known_as_and_setting_sends_none(self):
        before = len(self.mails())
        self.ok("PATCH", f"/members/{self.peggy}", {"known_as": "Peggy"})
        self.assertEqual(len(self.mails()), before)
        self.ok("POST", f"{self.url}/cancel")
        mail = [m for m in self.mails("cancelled") if m["to"].startswith("margaret")][0]
        self.assertIn("Hello Peggy Hughes,", mail["body"])

    def test_single_word_name_replaced(self):
        solo = self.member("Madonna")
        self.ok("PATCH", f"/members/{solo}", {"known_as": "Maddy"})
        m = Member(1, "x@y", "Madonna", "", False, known_as="Maddy")
        self.assertEqual((m.name, m.short_name), ("Maddy", "Maddy"))
        self.assertEqual(self.ok("GET", "/me", who=solo)["name"], "Madonna")

    def test_validation(self):
        for bad in ("Peg gy", "x" * 31, 5, ["a"], True):
            self.refused(400, "PATCH", "/me", {"known_as": bad}, who=self.peggy)
            self.refused(400, "PATCH", f"/members/{self.peggy}", {"known_as": bad})
        self.refused(400, "PATCH", "/me", {}, who=self.peggy)
        self.ok("PATCH", "/me", {"known_as": "x" * 30}, who=self.peggy)
        self.ok("PATCH", "/me", {"known_as": "  "}, who=self.peggy)
        self.assertIsNone(self.ok("GET", "/me", who=self.peggy)["known_as"])

    def test_organiser_sets_and_name_change_keeps_it(self):
        new = self.ok("POST", "/members", {"email": "z@example.org", "name": "Zed Zane", "known_as": "Zee"})["id"]
        self.assertEqual(self.ok("GET", "/me", who="z@example.org")["known_as"], "Zee")
        self.ok("PATCH", f"/members/{new}", {"name": "Zedd Zane"})
        me = self.ok("GET", "/me", who="z@example.org")
        self.assertEqual((me["name"], me["known_as"]), ("Zedd Zane", "Zee"))
        self.ok("PATCH", f"/members/{new}", {"known_as": ""})
        self.assertIsNone(self.ok("GET", "/me", who="z@example.org")["known_as"])
        self.refused(403, "PATCH", f"/members/{new}", {"known_as": "A"}, who=self.bob)

    def test_settled_accounts_follow_and_old_export_loads(self):
        self.ok("POST", f"{self.url}/costs", {"description": "Hut", "amount": "30", "paid_by": self.peggy})
        self.at("2027-05-02T08:00:00Z")
        self.ok("POST", f"{self.url}/settle", {})
        self.ok("PATCH", "/me", {"known_as": "Peggy"}, who=self.peggy)
        pay = self.ok("GET", f"{self.url}/settlement")["payments"][0]
        self.assertEqual(pay["to_name"], "Peggy Hughes")
        self.assertEqual(self.ok("GET", f"{self.url}/settlement", who=self.bob)["payments"][0]["to_name"], "Peggy H.")
        self.assertEqual(Member.from_dict({"id": 1, "email": "a@b", "name": "A B", "organiser": False}).known_as, None)
