from support import ClubTest


class Parts(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cy = self.members("Ann Lee", "Bob Ray", "Cy Dee")
        self.walk = self.trip()
        self.url = f"/trips/{self.walk}"
        for m in (self.ann, self.bob, self.cy):
            self.join(self.walk, m)
        self.ok("POST", f"{self.url}/costs", {"description": "Hut", "amount": "30", "paid_by": self.ann})
        self.at("2027-05-02T08:00:00Z")
        self.ok("POST", f"{self.url}/settle", {"pay_by": "2027-05-10"})
        self.paid = f"{self.url}/settlement/paid"

    def pay(self, who, **body):
        return self.call("POST", self.paid, {"to": self.ann, **body}, who=who)

    def mine(self, who, member=None):
        view = self.ok("GET", f"{self.url}/settlement", who=1)
        return next(p for p in view["payments"] if p["from"] == (member or who))

    def test_parts_add_up(self):
        self.assertEqual(self.pay(self.bob, amount="3.50")[0], 200)
        p = self.mine(self.bob)
        self.assertEqual((p["amount_pence"], p["paid_so_far_pence"], p["left_pence"], p["paid"]),
                         (1000, 350, 650, False))
        self.assertEqual([x["amount_pence"] for x in p["parts"]], [350])
        self.assertTrue(p["parts"][0]["at"])
        self.pay(self.bob, amount=6.5)
        p = self.mine(self.bob)
        self.assertEqual((p["paid_so_far_pence"], p["left_pence"], p["paid"], len(p["parts"])), (1000, 0, True, 2))

    def test_without_amount_pays_remainder_and_adds_no_part(self):
        self.pay(self.bob, amount="4")
        self.pay(self.bob)
        p = self.mine(self.bob)
        self.assertEqual((p["paid"], p["left_pence"], p["paid_so_far_pence"], len(p["parts"])), (True, 0, 1000, 1))
        self.assertEqual(len(self.mails("part_paid")), 1)
        self.pay(self.cy)
        self.assertEqual(self.mine(self.cy)["parts"], [])
        self.assertEqual(len(self.mails("part_paid")), 1)

    def test_bad_amounts_and_already_paid(self):
        for bad in ("0", "abc", -1, "10.01", None, True):
            self.assertEqual(self.pay(self.bob, amount=bad)[0], 400, bad)
        self.assertEqual(self.mine(self.bob)["paid_so_far_pence"], 0)
        self.assertEqual(self.pay(self.bob, undo="yes")[0], 400)
        self.pay(self.bob)
        self.refused(409, "POST", self.paid, {"to": self.ann, "amount": "1"}, who=self.bob)

    def test_mail_to_payee(self):
        self.pay(self.bob, amount="3")
        mail = self.mails("part_paid")
        self.assertEqual(self.mailed("part_paid"), ["ann"])
        self.assertIn("Bob Ray", mail[0]["body"])
        self.assertIn("Peak walk", mail[0]["subject"] + mail[0]["body"])
        self.assertIn("Paid: £3.00", mail[0]["body"])
        self.assertIn("Still to come: £7.00", mail[0]["body"])
        self.pay(self.bob, amount="7")
        self.assertIn("Still to come: £0.00", self.mails("part_paid")[-1]["body"])

    def test_organiser_marks_for_other_no_mail_to_payer(self):
        self.ok("POST", self.paid, {"to": self.ann, "from": self.cy, "amount": "2"})
        self.assertEqual(self.mailed("part_paid"), ["ann"])
        self.assertEqual(self.mine(1, self.cy)["paid_so_far_pence"], 200)

    def test_undo(self):
        self.pay(self.bob, amount="2")
        self.pay(self.bob, amount="3")
        before = len(self.mails("part_paid"))
        self.assertEqual(self.pay(self.bob, undo=True)[0], 200)
        p = self.mine(self.bob)
        self.assertEqual((p["paid_so_far_pence"], len(p["parts"])), (200, 1))
        self.assertEqual(len(self.mails("part_paid")), before)
        self.assertEqual(self.pay(self.bob, undo=True)[0], 200)
        self.refused(409, "POST", self.paid, {"to": self.ann, "undo": True}, who=self.bob)
        self.assertEqual(self.pay(self.bob, undo=True, amount="1")[0], 400)
        self.ok("POST", self.paid, {"to": self.ann, "from": self.bob, "amount": "1"})
        self.ok("POST", self.paid, {"to": self.ann, "from": self.bob, "undo": True})
        self.assertEqual(self.mine(self.bob)["parts"], [])

    def test_undo_after_last_part_reopens_and_not_after_remainder(self):
        self.pay(self.bob, amount="10")
        self.assertTrue(self.mine(self.bob)["paid"])
        self.pay(self.bob, undo=True)
        self.assertFalse(self.mine(self.bob)["paid"])
        self.pay(self.cy, amount="1")
        self.pay(self.cy)
        self.refused(409, "POST", self.paid, {"to": self.ann, "undo": True}, who=self.cy)
        self.assertTrue(self.mine(self.cy)["paid"])

    def test_late_chase_uses_what_is_left(self):
        self.pay(self.bob, amount="4")
        self.pay(self.cy, amount="10")
        self.at("2027-05-10T23:00:00Z")
        self.assertEqual(self.mailed("pay_late"), ["bob", "cy"][:0] + ["bob"])
        self.assertIn("6.00", self.mails("pay_late")[0]["body"])
        self.assertNotIn("10.00", self.mails("pay_late")[0]["body"])

    def test_accounts_use_what_is_left(self):
        self.pay(self.bob, amount="4")
        self.pay(self.cy)
        accounts = self.ok("GET", "/accounts?year=2027")
        self.assertEqual(accounts["unpaid_pence"], 600)
        self.assertEqual(accounts["trips"][0]["unpaid_pence"], 600)
        members = {m["member_id"]: m for m in accounts["members"]}
        self.assertEqual(members[self.bob]["to_pay_pence"], 600)
        self.assertEqual(members[self.ann]["to_get_pence"], 600)
        mine = self.ok("GET", "/me/accounts", who=self.bob)
        self.assertEqual([p["amount_pence"] for p in mine["pays"]], [600])

    def test_export_keeps_parts(self):
        self.pay(self.bob, amount="4")
        payments = self.ok("GET", "/export")["ledgers"]
        self.assertIn("parts", str(payments))

    def test_old_payments_without_parts(self):
        p = self.mine(self.cy)
        self.assertEqual((p["parts"], p["left_pence"], p["paid_so_far_pence"]), ([], 1000, 0))
        self.pay(self.cy)
        self.assertEqual(self.mine(self.cy)["paid_so_far_pence"], 1000)

    def test_part_paid_not_forgettable_until_last_penny(self):
        self.pay(self.bob, amount="4")
        self.assertFalse(self.mine(self.bob)["paid"])
