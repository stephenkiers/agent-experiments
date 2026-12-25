"""Paying in parts."""

import json
import unittest

from support import NOW, ClubTest


class PartPayTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob = self.members("Ann Lee", "Bob Ray")
        self.walk = self.trip()
        for who in (self.ann, self.bob):
            self.join(self.walk, who)
        self.url = f"/trips/{self.walk}"
        self.ok("POST", self.url + "/costs", {"description": "Hut", "amount": "280", "paid_by": self.ann})
        self.set_time("2027-05-02T08:00:00Z")
        self.ok("POST", self.url + "/settle", {"pay_by": "2027-05-10"})

    def line(self, who=1):
        return self.ok("GET", self.url + "/settlement", who=who)["payments"][0]

    def pay(self, amount=None, who=None, **more):
        body = {"to": self.ann, **more}
        if amount is not None:
            body["amount"] = amount
        return self.ok("POST", self.url + "/settlement/paid", body, who=who or self.bob)

    def test_the_example(self):
        self.pay("40")
        self.pay("50")
        line = self.line()
        self.assertEqual((line["amount_pence"], line["paid_so_far_pence"], line["left_pence"], line["paid"]),
                         (14000, 9000, 5000, False))
        self.assertEqual([p["amount_pence"] for p in line["parts"]], [4000, 5000])
        self.assertEqual(line["parts"][0]["at"], "2027-05-02T08:00:00Z")
        self.pay("50")
        line = self.line(self.bob)
        self.assertEqual((line["paid_so_far_pence"], line["left_pence"], line["paid"]), (14000, 0, True))

    def test_a_fresh_payment(self):
        line = self.line()
        self.assertEqual((line["paid_so_far_pence"], line["left_pence"], line["parts"]), (0, 14000, []))

    def test_without_amount_pays_what_is_left_and_adds_no_part(self):
        self.pay("40")
        self.pay()
        line = self.line()
        self.assertEqual((line["paid"], line["left_pence"], line["paid_so_far_pence"], len(line["parts"])),
                         (True, 0, 14000, 1))
        self.assertEqual(len(self.mails("part_paid")), 1)    # only the one with an amount

    def test_bad_amounts(self):
        self.pay("40")
        for bad in ("0", "-5", "abc", "100.01", None, True, "0.001"):
            self.refused(400, "POST", self.url + "/settlement/paid", {"to": self.ann, "amount": bad}, who=self.bob)
        self.assertEqual(self.line()["left_pence"], 10000)
        self.assertEqual(len(self.line()["parts"]), 1)
        self.pay("100")
        self.refused(409, "POST", self.url + "/settlement/paid", {"to": self.ann, "amount": "1"}, who=self.bob)
        self.refused(409, "POST", self.url + "/settlement/paid", {"to": self.ann, "amount": 1}, who=self.bob)

    def test_the_mail(self):
        self.pay("40")
        mail = self.mails("part_paid")[0]
        self.assertEqual(mail["to"], "ann@example.org")
        self.assertIn("Bob R.", mail["subject"] + mail["body"])
        self.assertIn("Paid: £40.00", mail["body"])
        self.assertIn("Still to come: £100.00", mail["body"])
        self.assertIn(self.ok("GET", self.url)["title"], mail["subject"])
        self.pay("100")
        self.assertIn("Still to come: £0.00", self.mails("part_paid")[1]["body"])
        self.assertNotIn("bob@example.org", mail["body"])

    def test_no_mail_to_the_payer_when_an_organiser_marks_it(self):
        self.pay("40", who=1, **{"from": self.bob})
        self.assertEqual(self.mailed("part_paid"), ["ann"])

    def test_the_one_paid_has_the_mail_too(self):
        oli = self.member("Oli Org", organiser=True)
        pat = self.member("Pat Poe")
        self.set_time(NOW)
        walk = self.trip()
        for who in (oli, pat):
            self.join(walk, who)
        self.ok("POST", f"/trips/{walk}/costs", {"description": "Hut", "amount": "20", "paid_by": oli})
        self.set_time("2027-05-02T08:00:00Z")
        self.ok("POST", f"/trips/{walk}/settle", {})
        self.ok("POST", f"/trips/{walk}/settlement/paid", {"to": oli, "from": pat, "amount": "5"}, who=oli)
        self.assertEqual(self.mailed("part_paid"), ["oli"])
        line = self.ok("GET", f"/trips/{walk}/settlement")["payments"][0]
        self.assertEqual(line["paid_so_far_pence"], 500)

    def test_only_an_organiser_marks_for_someone_else(self):
        self.refused(403, "POST", self.url + "/settlement/paid", {"to": self.bob, "from": self.ann, "amount": "5"},
                     who=self.bob)

    def test_undo(self):
        self.pay("40")
        self.pay("50")
        mails = len(self.mails())
        self.pay(who=self.bob, undo=True)
        self.assertEqual([p["amount_pence"] for p in self.line()["parts"]], [4000])
        self.assertEqual(len(self.mails()), mails)
        self.pay(undo=True)
        self.assertEqual(self.line()["left_pence"], 14000)
        self.refused(409, "POST", self.url + "/settlement/paid", {"to": self.ann, "undo": True}, who=self.bob)

    def test_undo_a_completing_part_and_an_organiser_undoing(self):
        self.pay("140")
        self.assertTrue(self.line()["paid"])
        self.ok("POST", self.url + "/settlement/paid", {"to": self.ann, "from": self.bob, "undo": True})
        line = self.line()
        self.assertEqual((line["paid"], line["left_pence"], line["parts"]), (False, 14000, []))

    def test_undo_refused_for_whole_payments_and_with_amount(self):
        self.pay()
        self.refused(409, "POST", self.url + "/settlement/paid", {"to": self.ann, "undo": True}, who=self.bob)
        self.assertTrue(self.line()["paid"])
        self.refused(400, "POST", self.url + "/settlement/paid", {"to": self.ann, "undo": True, "amount": "1"},
                     who=self.bob)
        self.refused(400, "POST", self.url + "/settlement/paid", {"to": self.ann, "undo": "yes"}, who=self.bob)

    def test_undo_after_a_part_then_whole_is_refused(self):
        self.pay("40")
        self.pay()
        self.refused(409, "POST", self.url + "/settlement/paid", {"to": self.ann, "undo": True}, who=self.bob)

    def test_accounts_count_what_is_left(self):
        self.pay("40")
        year = self.ok("GET", "/accounts")
        self.assertEqual(year["unpaid_pence"], 10000)
        self.assertEqual(year["trips"][0]["unpaid_pence"], 10000)
        people = {m["member_id"]: m for m in year["members"]}
        self.assertEqual((people[self.bob]["to_pay_pence"], people[self.ann]["to_get_pence"]), (10000, 10000))
        mine = self.ok("GET", "/me/accounts", who=self.bob)["pays"][0]
        self.assertEqual(mine["amount_pence"], 10000)
        self.assertEqual(self.ok("GET", "/me/accounts", who=self.ann)["gets"][0]["amount_pence"], 10000)
        self.pay("100")
        self.assertEqual(self.ok("GET", "/accounts")["unpaid_pence"], 0)
        self.assertEqual(self.ok("GET", "/me/accounts", who=self.bob)["pays"], [])

    def test_late_reminder_asks_for_what_is_left(self):
        self.pay("40")
        self.at("2027-05-12T08:00:00Z")
        mail = self.mails("pay_late")[0]
        self.assertIn("£100.00", mail["body"])
        self.assertNotIn("£140.00", mail["body"])

    def test_a_part_paid_payment_is_still_unpaid_until_the_last_penny(self):
        self.pay("139.99")
        self.assertFalse(self.line()["paid"])
        self.at("2027-05-12T08:00:00Z")
        self.assertEqual(self.mailed("pay_late"), ["bob"])
        self.assertIn("£0.01", self.mails("pay_late")[0]["body"])

    def test_pack_keeps_the_whole_amount(self):
        self.pay("40")
        pack = self.ok("GET", self.url + "/pack", who=self.bob)
        self.assertEqual(pack["pays"][0]["amount_pence"], 14000)
        self.assertEqual(pack["pays"][0]["left_pence"], 10000)

    def test_export_carries_parts_and_old_exports_load(self):
        self.pay("40")
        data = self.ok("GET", "/export")
        data.pop("exported_at")
        self.assertEqual(data["ledgers"][str(self.walk)]["settled"]["payments"][0]["parts"][0]["amount_pence"], 4000)
        path = self.data / "new.json"
        path.write_text(json.dumps(data))
        for ledger in data["ledgers"].values():
            for line in ledger["settled"]["payments"]:
                line.pop("parts")
        old = self.data / "old.json"
        old.write_text(json.dumps(data))
        self.data = self.data / "fresh"
        self.data.mkdir()
        self.set_time("2027-05-02T08:00:00Z")
        self.open(IMPORT_FILE=str(path))
        self.assertEqual(self.line()["left_pence"], 10000)
        self.data = self.data / "older"
        self.data.mkdir()
        self.open(IMPORT_FILE=str(old))
        line = self.line()
        self.assertEqual((line["paid"], line["left_pence"], line["parts"]), (False, 14000, []))


if __name__ == "__main__":
    unittest.main()
