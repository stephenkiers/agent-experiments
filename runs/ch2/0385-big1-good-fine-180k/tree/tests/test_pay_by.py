"""A date to pay by: settle with pay_by, marking payments paid, late mails, reopen, export."""

import json

from support import AFTER, ClubTest


class PayByTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cat = self.members("Ann Lee", "Bob Ray", "Cat Fox")
        self.walk = self.trip()
        for m in (self.ann, self.bob, self.cat):
            self.join(self.walk, m)
        self.url = f"/trips/{self.walk}"
        self.ok("POST", f"{self.url}/costs", {"description": "Hut", "amount": "30"}, who=self.ann)
        self.set_time(AFTER)

    def settle(self, **body):
        return self.ok("POST", f"{self.url}/settle", body or None)

    def view(self, who=1):
        return self.ok("GET", f"{self.url}/settlement", who=who)

    def test_bad_dates_refused(self):
        for bad in ["2027-02-30", "27-05-10", "2027-5-1", "tomorrow", 20270510, "2027-05-10T00:00", "", True]:
            with self.subTest(bad=bad):
                r = self.refused(400, "POST", f"{self.url}/settle", {"pay_by": bad})
                self.assertTrue(r)
        self.assertFalse(self.view()["settled"])

    def test_pay_by_shown_and_payments_unpaid(self):
        self.assertIsNone(self.view()["pay_by"])
        self.settle(pay_by="2027-05-20")
        v = self.view()
        self.assertEqual(v["pay_by"], "2027-05-20")
        self.assertTrue(v["payments"] and all(p["paid"] is False for p in v["payments"]))

    def test_without_pay_by_it_is_null_and_nothing_is_late(self):
        self.settle()
        self.assertIsNone(self.view()["pay_by"])
        self.at("2028-01-01T00:00:00Z")
        self.assertEqual(self.mails("pay_late"), [])

    def test_marking_paid(self):
        self.settle(pay_by="2027-05-20")
        self.ok("POST", f"{self.url}/settlement/paid", {"to": self.ann}, who=self.bob)
        self.ok("POST", f"{self.url}/settlement/paid", {"to": self.ann}, who=self.bob)
        flags = {(p["from"], p["paid"]) for p in self.view()["payments"]}
        self.assertEqual(flags, {(self.bob, True), (self.cat, False)})
        self.refused(404, "POST", f"{self.url}/settlement/paid", {"to": self.cat}, who=self.bob)
        self.refused(404, "POST", f"{self.url}/settlement/paid", {"to": 99}, who=self.bob)
        self.refused(403, "POST", f"{self.url}/settlement/paid", {"to": self.ann, "from": self.cat}, who=self.bob)
        self.ok("POST", f"{self.url}/settlement/paid", {"to": self.ann, "from": self.cat})  # organiser
        self.assertTrue(all(p["paid"] for p in self.view()["payments"]))

    def test_marking_before_settling_is_409(self):
        self.refused(409, "POST", f"{self.url}/settlement/paid", {"to": self.ann}, who=self.bob)

    def test_late_mails_once(self):
        self.settle(pay_by="2027-05-20")
        self.ok("POST", f"{self.url}/settlement/paid", {"to": self.ann}, who=self.bob)
        self.at("2027-05-20T22:00:00Z")  # still the 20th... in London it is 23:00 on the 20th
        self.assertEqual(self.mails("pay_late"), [])
        self.at("2027-05-21T08:00:00Z")
        self.at("2027-06-30T08:00:00Z")
        late = self.mails("pay_late")
        self.assertEqual(self.mailed("pay_late"), ["cat"])
        self.assertIn("£10.00", late[0]["body"])
        self.assertIn("Ann Lee", late[0]["body"])
        contacts = self.mails("pay_late_contacts")
        self.assertTrue(contacts)
        self.assertEqual(len({m["to"] for m in contacts}), len(contacts))
        for m in contacts:
            self.assertIn("Cat Fox", m["body"])
            self.assertIn("£10.00", m["body"])
            self.assertIn("Ann Lee", m["body"])

    def test_paid_before_the_date_passes_gets_no_mail(self):
        self.settle(pay_by="2027-05-20")
        for m in (self.bob, self.cat):
            self.ok("POST", f"{self.url}/settlement/paid", {"to": self.ann}, who=m)
        self.at("2027-06-30T08:00:00Z")
        self.assertEqual(self.mails("pay_late") + self.mails("pay_late_contacts"), [])

    def test_reopen_clears_and_settling_again_starts_afresh(self):
        self.settle(pay_by="2027-05-03")
        self.ok("POST", f"{self.url}/settlement/paid", {"to": self.ann}, who=self.bob)
        self.ok("POST", f"{self.url}/reopen")
        v = self.view()
        self.assertEqual((v["settled"], v["pay_by"]), (False, None))
        self.assertTrue(all(p["paid"] is False for p in v["payments"]))
        self.refused(409, "POST", f"{self.url}/settlement/paid", {"to": self.ann}, who=self.bob)
        self.at("2027-05-10T08:00:00Z")
        self.assertEqual(self.mails("pay_late"), [])
        self.settle(pay_by="2027-05-11")
        self.assertTrue(all(p["paid"] is False for p in self.view()["payments"]))
        self.at("2027-05-12T08:00:00Z")
        self.assertEqual(sorted(self.mailed("pay_late")), ["bob", "cat"])

    def test_export_carries_them_and_old_exports_load(self):
        self.settle(pay_by="2027-05-20")
        self.ok("POST", f"{self.url}/settlement/paid", {"to": self.ann}, who=self.bob)
        data = self.ok("GET", "/export")
        settled = data["ledgers"][str(self.walk)]["settled"]
        self.assertEqual(settled["pay_by"], "2027-05-20")
        self.assertIn(True, [p["paid"] for p in settled["payments"]])
        # an export from before this change
        settled.pop("pay_by")
        for p in settled["payments"]:
            p.pop("paid")
        old = self.data / "old.json"
        old.write_text(json.dumps(data))
        fresh = self.data / "fresh"
        fresh.mkdir()
        self.data = fresh
        self.set_time(AFTER)
        self.open(IMPORT_FILE=str(old))
        v = self.view()
        self.assertEqual((v["settled"], v["pay_by"]), (True, None))
        self.assertTrue(all(p["paid"] is False for p in v["payments"]))
        self.ok("POST", f"{self.url}/settlement/paid", {"to": self.ann}, who=self.bob)
        self.at("2028-01-01T00:00:00Z")
        self.assertEqual(self.mails("pay_late"), [])
