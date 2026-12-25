from support import ClubTest


class PayBy(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cy = self.members("Ann Lee", "Bob Ray", "Cy Dee")
        self.walk = self.trip()
        self.url = f"/trips/{self.walk}"
        for m in (self.ann, self.bob, self.cy):
            self.join(self.walk, m)
        self.ok("POST", f"{self.url}/costs", {"description": "Hut", "amount": "30", "paid_by": self.ann})
        self.at("2027-05-02T08:00:00Z")

    def settle(self, **body):
        return self.ok("POST", f"{self.url}/settle", body)

    def view(self, who=1):
        return self.ok("GET", f"{self.url}/settlement", who=who)

    def test_pay_by_and_paid_marks(self):
        self.assertIsNone(self.view()["pay_by"])
        self.settle(pay_by="2027-05-10")
        v = self.view()
        self.assertEqual(v["pay_by"], "2027-05-10")
        self.assertEqual([p["paid"] for p in v["payments"]], [False, False])
        self.ok("POST", f"{self.url}/settlement/paid", {"to": self.ann}, who=self.bob)
        self.ok("POST", f"{self.url}/settlement/paid", {"to": self.ann}, who=self.bob)
        paid = {p["from"]: p["paid"] for p in self.view(self.bob)["payments"]}
        self.assertEqual(paid, {self.bob: True})
        self.refused(404, "POST", f"{self.url}/settlement/paid", {"to": self.cy}, who=self.bob)
        self.refused(404, "POST", f"{self.url}/settlement/paid", {"to": self.ann}, who=self.ann)
        self.refused(403, "POST", f"{self.url}/settlement/paid", {"to": self.ann, "from": self.cy}, who=self.bob)
        self.ok("POST", f"{self.url}/settlement/paid", {"to": self.ann, "from": self.cy})
        self.assertEqual([p["paid"] for p in self.view()["payments"]], [True, True])

    def test_bad_pay_by_and_not_settled(self):
        for bad in ("10/05/2027", "2027-13-01", 5, "soon"):
            self.refused(400, "POST", f"{self.url}/settle", {"pay_by": bad})
        self.refused(409, "POST", f"{self.url}/settlement/paid", {"to": self.ann}, who=self.bob)
        self.settle()
        self.assertIsNone(self.view()["pay_by"])

    def test_late_mails_once(self):
        self.settle(pay_by="2027-05-10")
        self.ok("POST", f"{self.url}/settlement/paid", {"to": self.ann}, who=self.bob)
        self.at("2027-05-10T22:59:00Z")
        self.assertEqual(self.mails("pay_late"), [])
        self.at("2027-05-10T23:00:00Z")   # midnight in London (BST)
        self.assertEqual(self.mailed("pay_late"), ["cy"])
        self.assertEqual(len(self.mails("pay_late_contacts")), 1)
        m = self.mails("pay_late")[0]
        self.assertIn("10.00", m["body"])
        self.assertIn("Ann Lee", m["body"])
        c = self.mails("pay_late_contacts")[0]
        self.assertEqual(c["to"], "boss@example.org")
        self.assertIn("Cy Dee", c["body"])
        self.at("2027-05-20T00:00:00Z")
        self.assertEqual(len(self.mails("pay_late")), 1)
        self.assertEqual(len(self.mails("pay_late_contacts")), 1)

    def test_nobody_late_when_paid_or_no_date_and_reopen_clears(self):
        self.settle()
        self.at("2027-09-01T00:00:00Z")
        self.assertEqual(self.mails("pay_late"), [])
        self.ok("POST", f"{self.url}/reopen", {})
        self.settle(pay_by="2027-09-05")
        self.ok("POST", f"{self.url}/settlement/paid", {"to": self.ann}, who=self.bob)
        self.ok("POST", f"{self.url}/settlement/paid", {"to": self.ann}, who=self.cy)
        self.at("2027-10-01T00:00:00Z")
        self.assertEqual(self.mails("pay_late"), [])
        self.ok("POST", f"{self.url}/reopen", {})
        self.assertIsNone(self.view()["pay_by"])
        self.assertEqual([p["paid"] for p in self.view()["payments"]], [False, False])

    def test_member_zone_and_export(self):
        self.ok("PATCH", "/me", {"timezone": "Pacific/Auckland"}, who=self.cy)
        self.settle(pay_by="2027-05-10")
        self.at("2027-05-10T12:00:00Z")   # midnight at the end of the 10th in Auckland (NZST)
        self.assertEqual(self.mailed("pay_late"), ["cy"])
        ledger = self.ok("GET", "/export")["ledgers"]
        led = next(iter(ledger.values())) if isinstance(ledger, dict) else ledger[0]
        self.assertEqual(led["settled"]["pay_by"], "2027-05-10")
