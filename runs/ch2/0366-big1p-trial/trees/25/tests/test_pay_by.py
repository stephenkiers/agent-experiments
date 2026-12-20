"""A date to pay by: settling with one, marking payments, and chasing what is late."""

from __future__ import annotations

import json
import unittest

from tests.support import AFTER, ClubTest

PAY_BY = "2027-05-10"
LAST_HOUR = "2027-05-10T22:59:00Z"   # 23:59 in London
OVER = "2027-05-10T23:00:00Z"        # midnight in London


class PayByTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cat = self.members("Ann Lee", "Bob Ray", "Cat Fox")
        self.walk = self.trip()
        for member in (self.ann, self.bob, self.cat):
            self.join(self.walk, member)
        self.url = f"/trips/{self.walk}"
        self.ok("POST", f"{self.url}/costs", {"description": "Hut", "amount": 30}, who=self.ann)
        self.set_time(AFTER)

    def settle(self, **body):
        self.ok("POST", f"{self.url}/settle", body)

    def settlement(self):
        return self.ok("GET", f"{self.url}/settlement")

    def paid(self, **body):
        who = body.pop("who", self.bob)
        return self.call("POST", f"{self.url}/settlement/paid", body, who=who)[0]

    def marks(self):
        return {p["from"]: p["paid"] for p in self.settlement()["payments"]}

    def late(self):
        return self.mailed("pay_late"), [m["subject"] for m in self.mails("pay_late_contacts")]

    def test_pay_by_is_kept_and_bad_ones_refused(self):
        for bad in ("10/05/2027", "20270510", "2027-02-30", "2027-05-10T00:00", "", 5, True, []):
            with self.subTest(bad=bad):
                self.refused(400, "POST", f"{self.url}/settle", {"pay_by": bad})
        self.assertFalse(self.settlement()["settled"])
        self.assertIsNone(self.settlement()["pay_by"])
        self.settle(pay_by=PAY_BY)
        self.assertEqual(self.settlement()["pay_by"], PAY_BY)
        self.assertEqual(self.marks(), {self.bob: False, self.cat: False})

    def test_marking_paid(self):
        self.assertEqual(self.paid(to=self.ann), 409)
        self.settle()
        self.assertEqual(self.paid(to=self.cat), 404)
        self.assertEqual(self.paid(to=self.ann, **{"from": self.cat}), 403)
        self.assertEqual(self.paid(), 400)
        self.assertEqual(self.paid(to=self.ann), 200)
        self.assertEqual(self.paid(to=self.ann), 200)
        self.assertEqual(self.marks(), {self.bob: True, self.cat: False})
        self.assertEqual(self.paid(to=self.ann, who=1, **{"from": self.cat}), 200)
        self.assertEqual(self.marks(), {self.bob: True, self.cat: True})

    def test_late_mail_goes_once_to_those_who_have_not_paid(self):
        self.settle(pay_by=PAY_BY)
        self.paid(to=self.ann)
        self.at(LAST_HOUR)
        self.assertEqual(self.late(), ([], []))
        self.at(OVER)
        self.at("2027-06-01T12:00:00Z")
        self.assertEqual(self.late(), (["cat"], ["Cat Fox has not paid for Peak walk"]))
        for kind in ("pay_late", "pay_late_contacts"):
            self.assertIn("£10.00 to Ann Lee", self.mails(kind)[0]["body"])
        self.assertEqual(self.mailed("pay_late_contacts"), ["boss"])

    def test_date_ends_in_the_members_own_zone(self):
        self.ok("PATCH", "/me", {"timezone": "Pacific/Auckland"}, who=self.bob)
        self.settle(pay_by=PAY_BY)
        self.at("2027-05-10T12:00:00Z")
        self.assertEqual(self.mailed("pay_late"), ["bob"])

    def test_no_date_no_late_mail(self):
        self.settle()
        self.at("2028-01-01T12:00:00Z")
        self.assertEqual(self.late(), ([], []))

    def test_reopening_starts_afresh(self):
        self.settle(pay_by=PAY_BY)
        self.paid(to=self.ann)
        self.at(OVER)
        self.ok("POST", f"{self.url}/reopen")
        self.assertIsNone(self.settlement()["pay_by"])
        self.assertEqual(self.marks(), {self.bob: False, self.cat: False})
        self.settle(pay_by=PAY_BY)
        self.assertEqual(sorted(self.mailed("pay_late")), ["bob", "cat", "cat"])

    def import_fresh(self, data):
        source = self.data / "export.json"
        source.write_text(json.dumps(data))
        self.open(DATA_DIR=str(self.data / "new"), IMPORT_FILE=str(source))
        (self.data / "new" / "now.txt").write_text(OVER)

    def test_export_carries_them(self):
        self.settle(pay_by=PAY_BY)
        self.paid(to=self.ann)
        self.at(OVER)
        data = self.ok("GET", "/export")
        self.import_fresh(data)
        self.assertEqual(self.ok("GET", "/export")["ledgers"], data["ledgers"])
        self.assertEqual(self.marks(), {self.bob: True, self.cat: False})

    def test_export_from_before_loads(self):
        self.settle()
        data = self.ok("GET", "/export")
        settled = data["ledgers"][str(self.walk)]["settled"]
        del settled["pay_by"], settled["late_told"]
        for payment in settled["payments"]:
            del payment["paid"]
        self.import_fresh(data)
        self.assertIsNone(self.settlement()["pay_by"])
        self.assertEqual(self.marks(), {self.bob: False, self.cat: False})


if __name__ == "__main__":
    unittest.main()
