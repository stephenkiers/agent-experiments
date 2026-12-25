"""Paying in parts."""

import json
import unittest

from support import AFTER, ClubTest


class PartPaymentTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bo, self.cy = self.members("Ann Lee", "Bo Ray", "Cy Dee")
        self.walk = self.trip()
        for m in (self.ann, self.bo):
            self.join(self.walk, m)
        self.url = f"/trips/{self.walk}"
        self.ok("POST", f"{self.url}/costs", {"description": "Hut", "amount": 280}, who=self.ann)
        self.set_time(AFTER)
        self.ok("POST", f"{self.url}/settle", {})

    def pay(self, who=None, **body):
        return self.ok("POST", f"{self.url}/settlement/paid", {"to": self.ann, **body}, who=who or self.bo)

    def refuse(self, status, who=None, **body):
        return self.refused(status, "POST", f"{self.url}/settlement/paid", {"to": self.ann, **body},
                            who=who or self.bo)

    def payment(self):
        return self.ok("GET", f"{self.url}/settlement")["payments"][0]

    def test_parts_add_up(self):
        self.pay(amount="40")
        self.pay(amount="£50.00")
        p = self.payment()
        self.assertEqual((p["amount_pence"], p["paid_so_far_pence"], p["left_pence"], p["paid"]),
                         (14000, 9000, 5000, False))
        self.assertEqual([x["amount_pence"] for x in p["parts"]], [4000, 5000])
        self.pay(amount=50)
        p = self.payment()
        self.assertEqual((p["paid_so_far_pence"], p["left_pence"], p["paid"]), (14000, 0, True))

    def test_whole_call_pays_what_is_left_and_adds_no_part(self):
        self.pay(amount=40)
        self.pay()
        p = self.payment()
        self.assertEqual((p["paid"], p["left_pence"], p["paid_so_far_pence"]), (True, 0, 14000))
        self.assertEqual(len(p["parts"]), 1)
        self.assertEqual(len(self.mails("part_paid")), 1)
        self.refuse(409, undo=True)

    def test_refusals_change_nothing(self):
        for bad in ["x", 0, "0.00", "1.234", -5, True, [], 140.01, "140.01"]:
            with self.subTest(bad=bad):
                self.refuse(400, amount=bad)
        self.refuse(400, undo=True, amount=10)
        p = self.payment()
        self.assertEqual((p["paid"], p["parts"], p["left_pence"]), (False, [], 14000))
        self.assertEqual(self.mails("part_paid"), [])
        self.pay(amount=140)
        self.refuse(409, amount=1)
        self.refuse(409, amount=500)

    def test_mail_to_the_payee(self):
        self.pay(amount=40)
        mail = self.mails("part_paid")[0]
        self.assertEqual(mail["to"], "ann@example.org")
        self.assertIn("Bo R.", mail["body"])
        self.assertIn("Peak walk", mail["body"])
        self.assertIn("Paid: £40.00", mail["body"])
        self.assertIn("Still to come: £100.00", mail["body"])
        self.pay(amount=100)
        self.assertIn("Still to come: £0.00", self.mails("part_paid")[1]["body"])

    def test_organiser_marking_mails_only_the_payee(self):
        self.pay(who=1, amount=40, **{"from": self.bo})
        self.assertEqual(self.mailed("part_paid"), ["ann"])

    def test_undo_takes_back_the_last_part(self):
        self.pay(amount=40)
        self.pay(amount=100)
        self.assertTrue(self.payment()["paid"])
        self.pay(undo=True)
        p = self.payment()
        self.assertEqual((p["paid"], p["left_pence"], len(p["parts"])), (False, 10000, 1))
        self.pay(undo=True)
        self.assertEqual(self.payment()["left_pence"], 14000)
        self.refuse(409, undo=True)
        self.assertEqual(len(self.mails("part_paid")), 2)

    def test_undo_of_a_whole_payment_is_refused(self):
        self.pay()
        self.refuse(409, undo=True)
        self.assertTrue(self.payment()["paid"])

    def test_others_cannot_mark(self):
        self.refuse(403, who=self.cy, amount=10, **{"from": self.bo})

    def test_a_part_paid_payment_is_not_made(self):
        self.pay(amount=40)
        pays = self.ok("GET", "/me/accounts", who=self.bo)
        self.assertEqual([p["amount_pence"] for p in pays["pays"]], [10000])
        gets = self.ok("GET", "/me/accounts", who=self.ann)
        self.assertEqual([p["amount_pence"] for p in gets["gets"]], [10000])
        self.refused(409, "POST", f"/members/{self.bo}/forget")
        pack = self.ok("GET", f"{self.url}/pack", who=self.bo)
        self.assertEqual(pack["pays"][0]["amount_pence"], 14000)

    def test_late_chase_names_what_is_left(self):
        self.pay(amount=40)
        self.ok("POST", f"{self.url}/reopen")
        self.ok("POST", f"{self.url}/settle", {"pay_by": "2027-05-10"})
        self.pay(amount=40)
        self.at("2027-06-01T00:00:00Z")
        self.assertIn("£100.00 to Ann L.", self.mails("pay_late")[0]["body"])

    def test_export_keeps_parts_and_old_exports_load(self):
        self.pay(amount=40)
        data = self.ok("GET", "/export")
        data.pop("exported_at")
        payments = data["ledgers"][str(self.walk)]["settled"]["payments"]
        self.assertEqual(payments[0]["parts"][0]["amount_pence"], 4000)
        for item in payments:
            del item["parts"]
            item.pop("closed", None)
            item["paid"] = False
        source = self.data / "export.json"
        source.write_text(json.dumps(data))
        fresh = self.data / "fresh"
        fresh.mkdir()
        self.data = fresh
        self.set_time(AFTER)
        self.open(IMPORT_FILE=str(source))
        p = self.payment()
        self.assertEqual((p["paid"], p["parts"], p["left_pence"]), (False, [], 14000))


if __name__ == "__main__":
    unittest.main()
