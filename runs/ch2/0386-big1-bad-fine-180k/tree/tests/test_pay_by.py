"""Change 24: a date to pay by, paid marks, and one late mail per settlement."""

import json
import unittest

from support import AFTER, ClubTest


class PayByTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cat = self.members("Ann Lee", "Bob Ray", "Cat Fox")
        self.walk = self.trip()
        self.url = f"/trips/{self.walk}"
        for who in (self.ann, self.bob, self.cat):
            self.join(self.walk, who)
        self.ok("POST", f"{self.url}/costs", {"description": "Hut", "amount": "30"}, who=self.ann)
        self.set_time(AFTER)  # 2027-05-02 08:00 UTC

    def settle(self, **body):
        return self.ok("POST", f"{self.url}/settle", body)

    def settlement(self, who=1):
        return self.ok("GET", f"{self.url}/settlement", who=who)

    def test_pay_by_shown_and_payments_unpaid(self):
        self.settle(pay_by="2027-06-01")
        got = self.settlement()
        self.assertEqual(got["pay_by"], "2027-06-01")
        self.assertEqual([p["paid"] for p in got["payments"]], [False, False])

    def test_no_pay_by_is_null(self):
        self.settle()
        self.assertIsNone(self.settlement()["pay_by"])
        self.assertIsNone(self.ok("GET", f"{self.url}/settlement")["pay_by"])

    def test_bad_pay_by_refused_and_nothing_settled(self):
        for bad in ["2027-02-30", "01/06/2027", "20270601", "2027-6-1", 20270601, "", True, ["2027-06-01"]]:
            with self.subTest(bad=bad):
                message = self.refused(400, "POST", f"{self.url}/settle", {"pay_by": bad})
                self.assertTrue(message)
        self.assertFalse(self.settlement()["settled"])
        self.assertEqual(self.mails("owe"), [])

    def test_mark_paid_by_payer_idempotent(self):
        self.settle(pay_by="2027-06-01")
        self.ok("POST", f"{self.url}/settlement/paid", {"to": self.ann}, who=self.bob)
        self.ok("POST", f"{self.url}/settlement/paid", {"to": self.ann}, who=self.bob)
        paid = {p["from"]: p["paid"] for p in self.settlement()["payments"]}
        self.assertEqual(paid, {self.bob: True, self.cat: False})
        mine = self.settlement(self.cat)["payments"]
        self.assertEqual([p["paid"] for p in mine], [False])

    def test_mark_paid_refusals(self):
        self.refused(409, "POST", f"{self.url}/settlement/paid", {"to": self.ann}, who=self.bob)
        self.settle()
        self.refused(404, "POST", f"{self.url}/settlement/paid", {"to": self.cat}, who=self.bob)
        self.refused(404, "POST", f"{self.url}/settlement/paid", {"to": self.ann}, who=self.ann)
        self.refused(404, "POST", f"{self.url}/settlement/paid", {"to": 99}, who=self.bob)
        self.refused(400, "POST", f"{self.url}/settlement/paid", {}, who=self.bob)
        self.refused(403, "POST", f"{self.url}/settlement/paid", {"to": self.ann, "from": self.cat}, who=self.bob)

    def test_organiser_marks_for_someone_else(self):
        self.settle()
        self.ok("POST", f"{self.url}/settlement/paid", {"to": self.ann, "from": self.cat})
        paid = {p["from"]: p["paid"] for p in self.settlement()["payments"]}
        self.assertEqual(paid, {self.bob: False, self.cat: True})

    def test_late_mail_once_to_payer_and_contacts(self):
        self.settle(pay_by="2027-05-10")
        self.ok("POST", f"{self.url}/settlement/paid", {"to": self.ann}, who=self.cat)
        self.at("2027-05-10T22:30:00Z")  # still 10 May in London (BST)
        self.assertEqual(self.mails("pay_late"), [])
        self.at("2027-05-10T23:00:00Z")  # 11 May 00:00 in London
        late = self.mails("pay_late")
        self.assertEqual([m["to"] for m in late], ["bob@example.org"])
        self.assertIn("£10.00", late[0]["body"])
        self.assertIn("Ann Lee", late[0]["body"])
        contacts = self.mails("pay_late_contacts")
        self.assertEqual([m["to"] for m in contacts], ["boss@example.org"])
        for text in ("Bob Ray", "£10.00", "Ann Lee"):
            self.assertIn(text, contacts[0]["body"])
        self.at("2027-06-20T00:00:00Z")
        self.assertEqual(len(self.mails("pay_late")), 1)
        self.assertEqual(len(self.mails("pay_late_contacts")), 1)
        self.open()  # a restart does not repeat it
        self.at("2027-06-21T00:00:00Z")
        self.assertEqual(len(self.mails("pay_late")), 1)

    def test_paid_in_time_no_mail_and_no_date_no_mail(self):
        self.settle(pay_by="2027-05-10")
        for who in (self.bob, self.cat):
            self.ok("POST", f"{self.url}/settlement/paid", {"to": self.ann}, who=who)
        self.at("2027-07-01T00:00:00Z")
        self.assertEqual(self.mails("pay_late") + self.mails("pay_late_contacts"), [])

    def test_member_zone_decides_the_day(self):
        self.ok("PATCH", "/me", {"timezone": "Pacific/Auckland"}, who=self.bob)
        self.settle(pay_by="2027-05-10")
        self.at("2027-05-10T12:00:00Z")  # 11 May 00:00 NZ, still 10 May in London
        self.assertEqual(self.mailed("pay_late"), ["bob"])

    def test_reopen_clears_and_settling_again_starts_afresh(self):
        self.settle(pay_by="2027-05-10")
        self.ok("POST", f"{self.url}/settlement/paid", {"to": self.ann}, who=self.bob)
        self.at("2027-05-11T12:00:00Z")
        self.assertEqual(self.mailed("pay_late"), ["cat"])
        self.ok("POST", f"{self.url}/reopen")
        got = self.settlement()
        self.assertIsNone(got["pay_by"])
        self.assertEqual([p["paid"] for p in got["payments"]], [False, False])
        self.at("2027-05-20T12:00:00Z")
        self.settle(pay_by="2027-05-25")
        self.assertEqual([p["paid"] for p in self.settlement()["payments"]], [False, False])
        self.at("2027-05-26T12:00:00Z")
        self.assertEqual(self.mailed("pay_late"), ["cat", "bob", "cat"])

    def test_export_carries_it_and_old_export_loads(self):
        self.settle(pay_by="2027-05-10")
        self.ok("POST", f"{self.url}/settlement/paid", {"to": self.ann}, who=self.bob)
        data = self.ok("GET", "/export")
        data.pop("exported_at")
        settled = data["ledgers"][str(self.walk)]["settled"]
        self.assertEqual(settled["pay_by"], "2027-05-10")
        self.assertEqual({p["from"]: p["paid"] for p in settled["payments"]}, {self.bob: True, self.cat: False})
        # an export from before this change
        del settled["pay_by"], settled["late_told"]
        for payment in settled["payments"]:
            del payment["paid"]
        source = self.data / "old.json"
        source.write_text(json.dumps(data))
        fresh = self.data / "fresh"
        fresh.mkdir()
        self.data = fresh
        self.set_time(AFTER)
        self.open(IMPORT_FILE=str(source))
        got = self.settlement()
        self.assertTrue(got["settled"])
        self.assertIsNone(got["pay_by"])
        self.assertEqual([p["paid"] for p in got["payments"]], [False, False])
        self.at("2028-01-01T00:00:00Z")
        self.assertEqual(self.mails("pay_late"), [])
        self.ok("POST", f"{self.url}/settlement/paid", {"to": self.ann}, who=self.cat)


if __name__ == "__main__":
    unittest.main()
