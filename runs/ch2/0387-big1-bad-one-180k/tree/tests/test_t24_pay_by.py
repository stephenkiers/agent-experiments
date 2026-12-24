"""Ticket 24: a date to pay by."""

import json
import unittest
from tempfile import TemporaryDirectory

from club.startup import open_club
from support import AFTER, HOME, ClubTest


class PayByTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann = self.member("Ann Lee")
        self.bob = self.member("Bob Ray", timezone="Pacific/Auckland")
        self.cat = self.member("Cat Fox")
        self.walk = self.trip()
        for who in (self.ann, self.bob, self.cat):
            self.join(self.walk, who)
        self.url = f"/trips/{self.walk}"
        self.ok("POST", f"{self.url}/costs", {"description": "Hut", "amount": "30.00", "paid_by": self.ann})
        self.set_time(AFTER)

    def settle(self, **body):
        return self.call("POST", f"{self.url}/settle", body)

    def view(self, who=1):
        return self.ok("GET", f"{self.url}/settlement", who=who)

    def paid(self, to, who=None, **extra):
        return self.call("POST", f"{self.url}/settlement/paid", {"to": to, **extra}, who=who or 1)

    def test_pay_by_is_kept_and_payments_start_unpaid(self):
        self.assertEqual(self.settle(pay_by="2027-05-05")[0], 200)
        view = self.view()
        self.assertEqual(view["pay_by"], "2027-05-05")
        self.assertEqual(len(view["payments"]), 2)
        self.assertTrue(all(p["paid"] is False for p in view["payments"]))
        self.assertEqual(self.view(who=self.bob)["pay_by"], "2027-05-05")
        self.assertEqual(sorted(self.mailed("owe")), ["bob", "cat"])

    def test_no_pay_by_is_null_and_before_settling_too(self):
        self.assertIsNone(self.view()["pay_by"])
        self.settle()
        self.assertIsNone(self.view()["pay_by"])

    def test_bad_pay_by_is_refused_and_nothing_settled(self):
        for bad in ("5 May", "2027-02-30", "2027-5-5", "20270505", 20270505, True, "", "2027-05-05T10:00"):
            with self.subTest(bad=bad):
                status, reply = self.settle(pay_by=bad)
                self.assertEqual(status, 400)
                self.assertTrue(reply["message"])
        self.assertFalse(self.view()["settled"])
        self.assertEqual(self.mails("owe"), [])

    def test_mark_paid_by_the_payer_is_idempotent(self):
        self.settle(pay_by="2027-05-05")
        self.assertEqual(self.paid(self.ann, who=self.bob)[0], 200)
        self.assertEqual(self.paid(self.ann, who=self.bob)[0], 200)
        payments = {p["from"]: p["paid"] for p in self.view()["payments"]}
        self.assertEqual(payments, {self.bob: True, self.cat: False})

    def test_organiser_marks_someone_elses_and_others_cannot(self):
        self.settle()
        self.assertEqual(self.paid(self.ann, who=self.bob, **{"from": self.cat})[0], 403)
        self.assertEqual(self.paid(self.ann, who=1, **{"from": self.cat})[0], 200)
        payments = {p["from"]: p["paid"] for p in self.view()["payments"]}
        self.assertEqual(payments, {self.bob: False, self.cat: True})

    def test_no_such_payment_and_not_settled(self):
        self.assertEqual(self.paid(self.ann, who=self.bob)[0], 409)
        self.settle()
        self.assertEqual(self.paid(self.cat, who=self.bob)[0], 404)       # bob owes ann, not cat
        self.assertEqual(self.paid(self.bob, who=self.ann)[0], 404)       # ann owes nobody
        self.assertEqual(self.paid(999, who=self.bob)[0], 404)
        self.assertEqual(self.paid("x", who=self.bob)[0], 400)
        self.assertEqual(self.call("POST", "/trips/999/settlement/paid", {"to": 1})[0], 404)

    def test_late_payers_get_one_mail_and_contacts_one_each(self):
        self.settle(pay_by="2027-05-05")
        self.at("2027-05-05T22:30:00Z")      # still the 5th in London; already the 6th in Auckland
        self.assertEqual(self.mailed("pay_late"), ["bob"])
        late = self.mails("pay_late")[0]
        self.assertIn("£10.00", late["body"])
        self.assertIn("Ann Lee", late["body"])
        contacts = self.mails("pay_late_contacts")
        self.assertEqual([m["to"] for m in contacts], ["boss@example.org"])
        for text in (contacts[0]["body"], contacts[0]["subject"]):
            self.assertNotIn("bob@example.org", text)
        self.assertIn("Bob Ray", contacts[0]["body"])
        self.assertIn("£10.00", contacts[0]["body"])
        self.assertIn("Ann Lee", contacts[0]["body"])
        self.at("2027-05-06T00:30:00Z")      # now Cat is late as well
        self.assertEqual(self.mailed("pay_late"), ["bob", "cat"])
        self.assertEqual(len(self.mails("pay_late_contacts")), 2)
        self.at("2027-05-20T00:30:00Z")      # nothing again
        self.assertEqual(len(self.mails("pay_late")), 2)
        self.assertEqual(len(self.mails("pay_late_contacts")), 2)

    def test_paid_payments_are_not_chased(self):
        self.settle(pay_by="2027-05-05")
        self.paid(self.ann, who=self.cat)
        self.at("2027-05-10T00:00:00Z")
        self.assertEqual(self.mailed("pay_late"), ["bob"])

    def test_no_pay_by_means_no_chasing(self):
        self.settle()
        self.at("2027-09-10T00:00:00Z")
        self.assertEqual(self.mails("pay_late"), [])

    def test_reopen_clears_pay_by_and_paid_and_settling_again_starts_afresh(self):
        self.settle(pay_by="2027-05-05")
        self.paid(self.ann, who=self.bob)
        self.at("2027-05-10T00:00:00Z")
        self.assertEqual(len(self.mails("pay_late")), 1)    # cat
        self.ok("POST", f"{self.url}/reopen")
        view = self.view()
        self.assertFalse(view["settled"])
        self.assertIsNone(view["pay_by"])
        self.settle(pay_by="2027-05-12")
        view = self.view()
        self.assertEqual(view["pay_by"], "2027-05-12")
        self.assertTrue(all(p["paid"] is False for p in view["payments"]))
        self.at("2027-05-14T00:00:00Z")
        self.assertEqual(len(self.mails("pay_late")), 3)

    def test_export_carries_them_and_an_old_export_loads(self):
        self.settle(pay_by="2027-05-05")
        self.paid(self.ann, who=self.bob)
        export = self.ok("GET", "/export")
        ledgers = export["ledgers"]
        ledger = next(iter(ledgers.values())) if isinstance(ledgers, dict) else ledgers[0]
        self.assertEqual(ledger["settled"]["pay_by"], "2027-05-05")
        self.assertEqual([p["paid"] for p in ledger["settled"]["payments"]], [True, False])
        del ledger["settled"]["pay_by"]
        for payment in ledger["settled"]["payments"]:
            del payment["paid"]
        path = self.data / "old.json"
        path.write_text(json.dumps(export))
        with TemporaryDirectory() as folder:
            office, _ = open_club({"DATA_DIR": folder, "ORGANISER_EMAIL": "boss@example.org",
                                   "IMPORT_FILE": str(path), "AUTH": "header"}, HOME)
            settled = next(iter(office.record.ledgers.values())).settled
            self.assertIsNone(settled.get("pay_by"))
        # and the old settlement reads fine and nobody is chased
        self.set_time("2027-12-01T00:00:00Z")
        self.assertEqual(self.mails("pay_late_contacts"), [])


if __name__ == "__main__":
    unittest.main()
