"""The last day to pay the deposit."""

import json
import unittest

from support import NOW, START, ClubTest


class DepositByTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cat = self.members("Ann Lee", "Bob Ray", "Cat Fox")
        self.walk = self.ok("POST", "/trips", {"title": "Hut", "starts_at": START, "places": 2, "deposit": "20",
                                               "deposit_by": "2027-04-10"})["id"]
        self.url = f"/trips/{self.walk}"
        self.join(self.walk, self.ann)
        self.join(self.walk, self.bob)
        self.join(self.walk, self.cat)  # waiting

    def pay(self, member, **extra):
        return self.ok("POST", self.url + "/deposits", {"member_id": member, "held_by": 1, **extra})

    def test_shown_and_validated(self):
        self.assertEqual(self.ok("GET", self.url)["deposit_by"], "2027-04-10")
        plain = self.ok("POST", "/trips", {"title": "x", "starts_at": START, "places": 1})["id"]
        self.assertIsNone(self.ok("GET", f"/trips/{plain}")["deposit_by"])
        for bad in ["2027-02-30", "10/04/2027", 5, True, ""]:
            self.refused(400, "POST", "/trips", {"title": "x", "starts_at": START, "places": 1, "deposit_by": bad})
            self.refused(400, "PATCH", self.url, {"deposit_by": bad})
        self.ok("PATCH", self.url, {"deposit_by": None})
        self.assertIsNone(self.ok("GET", self.url)["deposit_by"])

    def test_mails_once_after_the_day(self):
        self.pay(self.ann, amount="20")
        self.pay(self.bob, amount="5")
        self.set_time("2027-04-10T12:00:00Z")
        self.ok("GET", self.url)
        self.assertEqual(self.mails("deposit_late"), [])
        self.set_time("2027-04-11T12:00:00Z")
        self.ok("GET", self.url)
        self.assertEqual(self.mailed("deposit_late"), ["bob"])
        late = self.mails("deposit_late")[0]
        self.assertIn("£15.00", str(late))
        contacts = self.mails("deposit_late_contacts")
        self.assertEqual(len(contacts), 1)
        self.assertIn("Bob Ray", str(contacts[0]))
        self.assertIn("£15.00", str(contacts[0]))
        self.pay(self.bob, amount="30")  # in full
        self.ok("PATCH", self.url, {"deposit": "50"})  # goes up: bob is not written to again
        self.set_time("2027-04-12T12:00:00Z")
        self.ok("GET", self.url)
        self.assertEqual(self.mailed("deposit_late"), ["bob", "ann"])  # ann was in full before, so is new
        # the only contact raised the deposit themself, so is not mailed about what that caused
        self.assertEqual(len(self.mails("deposit_late_contacts")), 1)

    def test_views_and_me_trips(self):
        self.pay(self.ann, amount="5")
        self.pay(self.cat)
        self.set_time("2027-04-11T12:00:00Z")
        rows = {r["member_id"]: r for r in self.ok("GET", self.url + "/deposits")["deposits"]}
        self.assertEqual({k: v["late"] for k, v in rows.items()}, {self.ann: True, self.bob: True, self.cat: False})
        mine = self.ok("GET", self.url + "/deposits", who=self.ann)
        self.assertEqual((mine["late"], mine["deposit_by"]), (True, "2027-04-10"))
        self.assertEqual(self.ok("GET", "/me/trips", who=self.ann)["trips"][0]["deposit_missing_pence"], 1500)
        self.assertEqual(self.ok("GET", "/me/trips", who=self.cat)["trips"][0]["deposit_missing_pence"], 0)  # waiting
        self.pay(self.ann, amount="20")
        self.assertEqual(self.ok("GET", "/me/trips", who=self.ann)["trips"][0]["deposit_missing_pence"], 0)
        self.assertFalse(self.ok("GET", self.url + "/deposits", who=self.ann)["late"])

    def test_waiting_gets_nothing_until_a_place(self):
        self.set_time("2027-04-11T12:00:00Z")
        self.ok("GET", self.url)
        self.assertEqual(sorted(self.mailed("deposit_late")), ["ann", "bob"])
        self.leave(self.walk, self.ann)  # cat moves up: mailed at once
        self.assertEqual(sorted(self.mailed("deposit_late")), ["ann", "bob", "cat"])

    def test_full_deposit_no_mail_for_late_arrival(self):
        self.pay(self.cat, amount="20")
        self.set_time("2027-04-11T12:00:00Z")
        self.leave(self.walk, self.ann)
        self.assertNotIn("cat", self.mailed("deposit_late"))

    def test_new_day_starts_afresh(self):
        self.set_time("2027-04-11T12:00:00Z")
        self.ok("GET", self.url)
        self.assertEqual(len(self.mails("deposit_late")), 2)
        self.ok("PATCH", self.url, {"deposit_by": "2027-04-20"})
        self.ok("GET", self.url)
        self.assertEqual(len(self.mails("deposit_late")), 2)
        self.set_time("2027-04-21T12:00:00Z")
        self.ok("GET", self.url)
        self.assertEqual(len(self.mails("deposit_late")), 4)
        self.ok("PATCH", self.url, {"deposit_by": "2027-04-20"})  # same day: nothing starts again
        self.ok("GET", self.url)
        self.assertEqual(len(self.mails("deposit_late")), 4)

    def test_no_deposit_cancelled_started(self):
        self.ok("PATCH", self.url, {"deposit": None})
        self.set_time("2027-04-11T12:00:00Z")
        self.ok("GET", self.url)
        self.assertEqual(self.mails("deposit_late"), [])
        self.ok("POST", self.url + "/cancel")
        self.ok("PATCH", self.url, {"deposit": "20"})
        self.set_time("2027-04-12T12:00:00Z")
        self.ok("GET", self.url)
        self.assertEqual(self.mails("deposit_late"), [])
        self.ok("POST", self.url + "/restore")
        self.assertEqual(sorted(self.mailed("deposit_late")), ["ann", "bob"])
        self.set_time("2027-05-02T12:00:00Z")  # started: nothing more
        self.assertEqual(len(self.mails("deposit_late")), 2)

    def test_restored_after_the_day(self):
        self.ok("POST", self.url + "/cancel")
        self.set_time("2027-04-12T12:00:00Z")
        self.ok("GET", self.url)
        self.assertEqual(self.mails("deposit_late"), [])
        self.ok("POST", self.url + "/restore")
        self.assertEqual(sorted(self.mailed("deposit_late")), ["ann", "bob"])

    def test_member_zone(self):
        self.ok("PATCH", "/me", {"timezone": "Pacific/Auckland"}, who=self.ann)  # already the 11th there
        self.set_time("2027-04-10T20:00:00Z")
        self.ok("GET", self.url)
        self.assertEqual(self.mailed("deposit_late"), ["ann"])

    def test_own_action_not_mailed_but_contacts_are(self):
        self.set_time("2027-04-11T12:00:00Z")
        self.ok("GET", self.url, who=self.cat)  # clock-driven mails go to ann and bob
        self.assertEqual(sorted(self.mailed("deposit_late")), ["ann", "bob"])
        self.leave(self.walk, self.ann, )
        self.leave(self.walk, self.bob)
        self.join(self.walk, self.bob)
        self.assertEqual(len(self.mails("deposit_late_contacts")), 3)

    def test_export(self):
        self.set_time("2027-04-11T12:00:00Z")
        self.ok("GET", self.url)
        data = self.ok("GET", "/export")
        saved = [t for t in data["trips"] if t["id"] == self.walk][0]
        self.assertEqual((saved["deposit_by"], sorted(saved["deposit_told"])), ("2027-04-10", [self.ann, self.bob]))
        path = self.data / "new.json"
        path.write_text(json.dumps(data))
        count = len(self.mails("deposit_late"))
        self.data = self.data / "fresh"
        self.data.mkdir()
        self.open(IMPORT_FILE=str(path))
        self.ok("GET", self.url)
        self.assertEqual(self.ok("GET", self.url)["deposit_by"], "2027-04-10")
        for t in data["trips"]:
            t.pop("deposit_by", None)
            t.pop("deposit_told", None)
        path.write_text(json.dumps(data))
        self.data = self.data / "again"
        self.data.mkdir()
        self.open(IMPORT_FILE=str(path))
        self.assertIsNone(self.ok("GET", self.url)["deposit_by"])


if __name__ == "__main__":
    unittest.main()
