"""A member's `known_as`: the name people use in place of the first word of their name."""

import json
import unittest

from support import AFTER, BOSS, ClubTest


class KnownAsTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.peg = self.member("Margaret Hughes")
        self.ann = self.member("Ann Lee")
        self.walk = self.trip()
        self.join(self.walk, self.peg)
        self.join(self.walk, self.ann)

    def known(self, value, member=None):
        self.ok("PATCH", f"/members/{member or self.peg}", {"known_as": value})

    def exported(self, member=None):
        return next(m for m in self.ok("GET", "/export")["members"] if m["id"] == (member or self.peg))

    def test_set_and_clear_on_me(self):
        self.assertIsNone(self.ok("GET", "/me", who=self.peg)["known_as"])
        me = self.ok("PATCH", "/me", {"known_as": " Peggy "}, who=self.peg)
        self.assertEqual((me["name"], me["known_as"], me["timezone"]), ("Margaret Hughes", "Peggy", None))
        self.ok("PATCH", "/me", {"timezone": "Asia/Bishkek"}, who=self.peg)  # leaves known_as alone
        me = self.ok("GET", "/me", who=self.peg)
        self.assertEqual((me["known_as"], me["timezone"]), ("Peggy", "Asia/Bishkek"))
        for empty in ("  ", None):
            self.ok("PATCH", "/me", {"known_as": "Peggy"}, who=self.peg)
            self.assertIsNone(self.ok("PATCH", "/me", {"known_as": empty}, who=self.peg)["known_as"])

    def test_me_needs_something_to_change(self):
        self.refused(400, "PATCH", "/me", {}, who=self.peg)
        self.refused(400, "PATCH", "/me", {"phone": "1"}, who=self.peg)

    def test_refused_values(self):
        for bad in ("Peg gy", "x" * 31, 7, ["Peggy"], True):
            with self.subTest(bad=bad):
                self.refused(400, "PATCH", "/me", {"known_as": bad}, who=self.peg)
                self.refused(400, "PATCH", f"/members/{self.peg}", {"known_as": bad})
                self.refused(400, "POST", "/members", {"email": "z@example.org", "name": "Zed Zip",
                                                       "phone": "1", "organiser": False, "known_as": bad})
        self.refused(400, "PATCH", "/me", {"known_as": "Peg gy", "timezone": "Asia/Bishkek"}, who=self.peg)
        self.assertIsNone(self.ok("GET", "/me", who=self.peg)["timezone"])
        self.ok("PATCH", "/me", {"known_as": "x" * 30}, who=self.peg)

    def test_organiser_sets_it_when_adding(self):
        new = self.ok("POST", "/members", {"email": "z@example.org", "name": "Zebedee Zip", "phone": "1",
                                           "organiser": False, "known_as": "Zeb"})["id"]
        self.assertEqual(self.exported(new)["known_as"], "Zeb")
        self.assertIsNone(self.exported(self.ann)["known_as"])

    def test_names_shown_in_replies(self):
        meal = self.ok("POST", f"/trips/{self.walk}/meals", {"name": "Stew", "kind": "dinner"})["id"]
        self.ok("PATCH", f"/trips/{self.walk}/meals/{meal}", {"cook": self.peg})
        self.known("Peggy")
        url = f"/trips/{self.walk}/meals/{meal}"
        seen = lambda who: next(m for m in self.ok("GET", f"/trips/{self.walk}/meals", who=who)["meals"]
                                if m["id"] == meal)
        self.assertEqual(seen(self.ann)["cook_name"], "Peggy H.")
        self.assertEqual(seen(1)["cook_name"], "Peggy Hughes")
        self.assertEqual(seen(1)["people"][0]["name"], "Peggy Hughes")
        self.known(None)
        self.assertEqual(seen(self.ann)["cook_name"], "Margaret H.")

    def test_one_word_name_is_replaced_altogether(self):
        solo = self.member("Margot")
        self.known("Peggy", solo)
        self.join(self.walk, solo)
        roster = self.ok("GET", f"/trips/{self.walk}")
        self.assertIn("Peggy", json.dumps(roster))
        self.assertNotIn("Margot", json.dumps(roster))

    def test_export_keeps_name_as_entered_and_name_change_keeps_known_as(self):
        self.known("Peggy")
        self.assertEqual((self.exported()["name"], self.exported()["known_as"]), ("Margaret Hughes", "Peggy"))
        self.ok("PATCH", f"/members/{self.peg}", {"name": "Margaret Smith"})
        self.assertEqual((self.exported()["name"], self.exported()["known_as"]), ("Margaret Smith", "Peggy"))

    def test_setting_sends_no_mail(self):
        before = len(self.mails())
        self.known("Peggy")
        self.ok("PATCH", "/me", {"known_as": None}, who=self.peg)
        self.assertEqual(len(self.mails()), before)

    def test_settled_accounts_show_the_name_now(self):
        self.ok("POST", f"/trips/{self.walk}/costs", {"description": "Fuel", "amount": 10}, who=self.peg)
        self.at(AFTER)
        self.ok("POST", f"/trips/{self.walk}/settle")
        self.known("Peggy")
        mine = self.ok("GET", f"/trips/{self.walk}/settlement", who=self.ann)
        self.assertEqual([p["to_name"] for p in mine["payments"]], ["Peggy H."])
        everyone = self.ok("GET", f"/trips/{self.walk}/settlement")
        self.assertEqual([p["to_name"] for p in everyone["payments"]], ["Peggy Hughes"])
        self.assertIn("Peggy Hughes", [s["name"] for s in everyone["shares"]])

    def test_export_from_before_still_loads(self):
        data = self.ok("GET", "/export")
        for member in data["members"]:
            del member["known_as"]
        from test_export_import import ExportImportTest
        ExportImportTest.import_into_fresh_folder(self, json.dumps(data))
        self.assertIsNone(self.ok("GET", "/me", who=self.peg)["known_as"])


class KnownAsMailTest(ClubTest):
    environ = {}

    def test_mails_use_it_and_old_mail_does_not_change(self):
        self.ok("POST", "/login/request", {"email": BOSS}, who=None)
        old = self.mails("login")[-1]["body"]
        self.assertIn("Hello boss,", old)
        token = old.split("token=")[1].split()[0]
        session = self.ok("POST", "/login", {"token": token}, who=None)["session"]
        status, _ = self.call("PATCH", "/me", {"known_as": "Chief"}, who=None,
                              headers={"Authorization": f"Bearer {session}"})
        self.assertEqual(status, 200)
        self.assertEqual(len(self.mails("login")), 1)  # setting it sent nothing
        self.ok("POST", "/login/request", {"email": BOSS}, who=None)
        self.assertIn("Hello Chief,", self.mails("login")[-1]["body"])
        self.assertEqual(self.mails("login")[0]["body"], old)


if __name__ == "__main__":
    unittest.main()
