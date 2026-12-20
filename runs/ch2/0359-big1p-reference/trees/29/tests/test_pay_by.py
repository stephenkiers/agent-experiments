"""A date to pay a trip's costs by."""

import json
import unittest

from support import AFTER, ClubTest

PAY_BY = "2027-05-10"
ON_THE_DAY = "2027-05-10T22:30:00Z"   # 23:30 in London
OVER = "2027-05-10T23:30:00Z"         # 00:30 the next day in London


class PayByTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob = self.members("Ann Lee", "Bob Ray")
        self.walk = self.trip()
        self.join(self.walk, self.ann)
        self.join(self.walk, self.bob)
        self.url = f"/trips/{self.walk}"
        self.ok("POST", f"{self.url}/costs", {"description": "Hut", "amount": 30}, who=self.ann)
        self.set_time(AFTER)

    def settle(self, **body):
        self.ok("POST", f"{self.url}/settle", body)

    def settlement(self):
        return self.ok("GET", f"{self.url}/settlement")

    def pay(self, who, **body):
        return self.ok("POST", f"{self.url}/settlement/paid", {"to": self.ann, **body}, who=who)

    def test_bad_dates_are_refused(self):
        for bad in ["", "10/05/2027", "20270510", "2027-02-30", "2027-05-10T00:00:00Z", " 2027-05-10", 5, []]:
            with self.subTest(bad=bad):
                self.assertTrue(self.refused(400, "POST", f"{self.url}/settle", {"pay_by": bad}))
        self.assertFalse(self.settlement()["settled"])
        self.assertEqual(self.mails("owe"), [])

    def test_no_date_means_no_chasing(self):
        self.settle()
        self.at("2028-01-01T00:00:00Z")
        self.assertIsNone(self.settlement()["pay_by"])
        self.assertEqual(self.mails("pay_late"), [])

    def test_late_mails_go_once_after_the_day(self):
        self.settle(pay_by=PAY_BY)
        self.assertEqual(self.settlement()["pay_by"], PAY_BY)
        self.assertIn("by Monday 10 May 2027.", self.mails("owe")[0]["body"])
        self.at(ON_THE_DAY)
        self.assertEqual(self.mails("pay_late"), [])
        self.at(OVER)
        self.open()
        self.at("2027-06-01T00:00:00Z")
        self.assertEqual(self.mailed("pay_late"), ["bob"])
        self.assertIn("£15.00 to Ann L.", self.mails("pay_late")[0]["body"])
        self.assertEqual(self.mailed("pay_late_contacts"), ["boss"])
        body = self.mails("pay_late_contacts")[0]["body"]
        self.assertIn("Bob Ray", body)
        self.assertIn("£15.00 to Ann Lee", body)

    def test_marking_paid(self):
        url = f"{self.url}/settlement/paid"
        self.refused(409, "POST", url, {"to": self.ann}, who=self.bob)
        self.settle(pay_by=PAY_BY)
        self.assertFalse(self.settlement()["payments"][0]["paid"])
        self.refused(404, "POST", url, {"to": self.bob}, who=self.bob)
        self.refused(404, "POST", url, {"to": self.ann}, who=self.ann)
        self.refused(403, "POST", url, {"to": self.ann, "from": self.bob}, who=self.ann)
        self.refused(400, "POST", url, {}, who=self.bob)
        self.pay(self.bob)
        self.pay(self.bob)
        self.pay(1, **{"from": self.bob})
        self.assertTrue(self.settlement()["payments"][0]["paid"])
        self.at(OVER)
        self.assertEqual(self.mails("pay_late") + self.mails("pay_late_contacts"), [])

    def test_reopening_starts_afresh(self):
        self.settle(pay_by=PAY_BY)
        self.at(OVER)
        self.pay(self.bob)
        self.ok("POST", f"{self.url}/reopen")
        self.assertIsNone(self.settlement()["pay_by"])
        self.assertFalse(self.settlement()["payments"][0]["paid"])
        self.settle(pay_by=PAY_BY)  # already over, so chased at once
        self.assertEqual(self.mailed("pay_late"), ["bob", "bob"])

    def test_export_carries_them_and_an_old_export_loads(self):
        self.settle(pay_by=PAY_BY)
        self.pay(self.bob)
        export = self.ok("GET", "/export")
        settled = export["ledgers"][str(self.walk)]["settled"]
        self.assertEqual((settled["pay_by"], settled["payments"][0]["paid"]), (PAY_BY, True))
        del settled["pay_by"], settled["payments"][0]["paid"]
        source = self.data / "old.json"
        source.write_text(json.dumps(export))
        self.open(DATA_DIR=str(self.data / "new"), IMPORT_FILE=str(source))
        loaded = self.settlement()
        self.assertEqual((loaded["settled"], loaded["pay_by"], loaded["payments"][0]["paid"]),
                         (True, None, False))


if __name__ == "__main__":
    unittest.main()
