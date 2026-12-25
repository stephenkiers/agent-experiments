"""A date to pay by, marking payments, and chasing late ones."""

import json
import unittest

from support import ClubTest


class PayByTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cat = self.members("Ann Lee", "Bob Ray", "Cat Fox")
        self.walk = self.trip()
        for who in (self.ann, self.bob, self.cat):
            self.join(self.walk, who)
        self.url = f"/trips/{self.walk}"
        self.ok("POST", self.url + "/costs", {"description": "Hut", "amount": "30", "paid_by": self.ann})
        self.set_time("2027-05-02T08:00:00Z")

    def settlement(self, who=1):
        return self.ok("GET", self.url + "/settlement", who=who)

    def test_settle_with_pay_by_and_view(self):
        self.assertIsNone(self.settlement()["pay_by"])
        self.ok("POST", self.url + "/settle", {"pay_by": "2027-05-10"})
        got = self.settlement()
        self.assertEqual(got["pay_by"], "2027-05-10")
        self.assertTrue(got["payments"] and not any(p["paid"] for p in got["payments"]))
        self.assertEqual(self.settlement(self.bob)["pay_by"], "2027-05-10")
        self.assertEqual(len(self.mails("owe")), 2)

    def test_bad_pay_by(self):
        for bad in ("10 May", "2027-02-30", None, 5, True, "2027-5-1"):
            self.refused(400, "POST", self.url + "/settle", {"pay_by": bad})
        self.assertFalse(self.settlement()["settled"])

    def test_mark_paid_rules(self):
        self.refused(409, "POST", self.url + "/settlement/paid", {"to": self.ann}, who=self.bob)
        self.ok("POST", self.url + "/settle", {})
        self.ok("POST", self.url + "/settlement/paid", {"to": self.ann}, who=self.bob)
        self.ok("POST", self.url + "/settlement/paid", {"to": self.ann}, who=self.bob)
        paid = {p["from"]: p["paid"] for p in self.settlement()["payments"]}
        self.assertEqual(paid, {self.bob: True, self.cat: False})
        self.refused(404, "POST", self.url + "/settlement/paid", {"to": self.cat}, who=self.bob)
        self.refused(404, "POST", self.url + "/settlement/paid", {"to": 99}, who=self.bob)
        self.refused(403, "POST", self.url + "/settlement/paid", {"to": self.ann, "from": self.cat}, who=self.bob)
        self.ok("POST", self.url + "/settlement/paid", {"to": self.ann, "from": self.cat})
        self.assertTrue(all(p["paid"] for p in self.settlement()["payments"]))
        self.refused(400, "POST", self.url + "/settlement/paid", {"to": "x"})

    def test_late_mail_once_to_unpaid_and_contacts(self):
        self.ok("POST", self.url + "/settle", {"pay_by": "2027-05-10"})
        self.ok("POST", self.url + "/settlement/paid", {"to": self.ann}, who=self.bob)
        self.at("2027-05-10T22:00:00Z")   # still the 10th... until 23:00 UTC (BST)
        self.assertEqual(self.mails("pay_late"), [])
        self.at("2027-05-10T23:00:00Z")
        late = self.mails("pay_late")
        self.assertEqual([m["to"] for m in late], ["cat@example.org"])
        self.assertIn("Ann Lee", late[0]["body"])
        self.assertIn("10.00", late[0]["body"])
        contacts = self.mails("pay_late_contacts")
        self.assertEqual([m["to"] for m in contacts], ["boss@example.org"])
        self.assertIn("Cat Fox", contacts[0]["body"])
        self.assertNotIn("cat@example.org", contacts[0]["body"])
        self.at("2027-05-20T10:00:00Z")
        self.assertEqual(len(self.mails("pay_late")), 1)
        self.assertEqual(len(self.mails("pay_late_contacts")), 1)

    def test_own_timezone(self):
        self.ok("PATCH", "/me", {"timezone": "Pacific/Auckland"}, who=self.cat)
        self.ok("POST", self.url + "/settle", {"pay_by": "2027-05-10"})
        self.at("2027-05-10T12:00:00Z")   # already the 11th in Auckland
        self.assertEqual([m["to"] for m in self.mails("pay_late")], ["cat@example.org"])

    def test_nothing_without_pay_by_and_reopen_clears(self):
        self.ok("POST", self.url + "/settle", {})
        self.at("2027-09-01T10:00:00Z")
        self.assertEqual(self.mails("pay_late"), [])
        self.ok("POST", self.url + "/reopen")
        self.set_time("2027-05-02T08:00:00Z")
        self.ok("POST", self.url + "/settle", {"pay_by": "2027-05-10"})
        self.ok("POST", self.url + "/settlement/paid", {"to": self.ann}, who=self.bob)
        self.ok("POST", self.url + "/reopen")
        got = self.settlement()
        self.assertIsNone(got["pay_by"])
        self.assertFalse(got["settled"])
        self.ok("POST", self.url + "/settle", {})
        self.assertIsNone(self.settlement()["pay_by"])
        self.assertFalse(any(p["paid"] for p in self.settlement()["payments"]))

    def test_old_export_loads(self):
        self.ok("POST", self.url + "/settle", {"pay_by": "2027-05-10"})
        data = self.ok("GET", "/export")
        settled = data["ledgers"][str(self.walk)]["settled"]
        self.assertEqual(settled["pay_by"], "2027-05-10")
        del settled["pay_by"], settled["late_told"]
        for line in settled["payments"]:
            del line["paid"]
        path = self.data / "old.json"
        path.write_text(json.dumps(data))
        self.data = self.data / "fresh"
        self.data.mkdir()
        self.set_time("2027-05-02T08:00:00Z")
        self.open(IMPORT_FILE=str(path))
        got = self.settlement()
        self.assertIsNone(got["pay_by"])
        self.assertFalse(any(p["paid"] for p in got["payments"]))
        self.at("2027-09-01T10:00:00Z")
        self.assertEqual(self.mails("pay_late"), [])


if __name__ == "__main__":
    unittest.main()
