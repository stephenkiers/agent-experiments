"""A date to pay by, marking payments as made, and the mails when one is late."""

import json

from support import AFTER, NOW, ClubTest

PAY_BY = "2027-05-10"
ON_THE_DAY = "2027-05-10T22:59:00Z"   # 23:59 in London
LATE_NOW = "2027-05-10T23:00:00Z"     # midnight in London


class PayByTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cat = self.members("Ann Lee", "Bob Ray", "Cat Fox")
        self.walk = self.trip()
        for member in (self.ann, self.bob, self.cat):
            self.join(self.walk, member)
        self.url = f"/trips/{self.walk}"
        self.ok("POST", f"{self.url}/costs", {"description": "Hut", "amount": "30"}, who=self.ann)
        self.set_time(AFTER)

    def settle(self, pay_by=PAY_BY):
        self.ok("POST", f"{self.url}/settle", {"pay_by": pay_by} if pay_by else None)

    def paid(self, who, **body):
        return self.ok("POST", f"{self.url}/settlement/paid", {"to": self.ann, **body}, who=who)

    def marks(self):
        reply = self.ok("GET", f"{self.url}/settlement")
        return reply["pay_by"], {p["from"]: p["paid"] for p in reply["payments"]}

    def test_bad_dates_are_refused_and_nothing_is_settled(self):
        for bad in ["", "soon", "2027-5-1", "20270510", "2027-02-30", "2027-05-10T00:00:00Z",
                    " 2027-05-10", 5, True, ["2027-05-10"]]:
            with self.subTest(bad=bad):
                self.refused(400, "POST", f"{self.url}/settle", {"pay_by": bad})
        self.assertFalse(self.ok("GET", f"{self.url}/settlement")["settled"])

    def test_settlement_shows_date_and_marks(self):
        self.assertEqual(self.marks(), (None, {self.bob: False, self.cat: False}))
        self.settle()
        self.paid(self.bob)
        self.paid(self.bob)
        self.assertEqual(self.marks(), (PAY_BY, {self.bob: True, self.cat: False}))
        self.paid(1, **{"from": self.cat})
        self.assertEqual(self.marks(), (PAY_BY, {self.bob: True, self.cat: True}))

    def test_refusals(self):
        url = f"{self.url}/settlement/paid"
        self.refused(409, "POST", url, {"to": self.ann}, who=self.bob)
        self.settle()
        self.refused(404, "POST", url, {"to": self.cat}, who=self.bob)
        self.refused(403, "POST", url, {"to": self.ann, "from": self.cat}, who=self.bob)
        self.refused(400, "POST", url, {}, who=self.bob)

    def test_late_mails_go_once_after_the_day_ends(self):
        self.settle()
        self.paid(self.bob)
        self.at(ON_THE_DAY)
        self.assertEqual(self.mails("pay_late"), [])
        self.at(LATE_NOW)
        self.at("2027-06-01T00:00:00Z")
        self.open()
        self.at("2027-07-01T00:00:00Z")
        self.assertEqual(self.mailed("pay_late"), ["cat"])
        self.assertIn("\u00a310.00 to Ann Lee", self.mails("pay_late")[0]["body"])
        self.assertEqual(self.mailed("pay_late_contacts"), ["boss"])
        body = self.mails("pay_late_contacts")[0]["body"]
        self.assertIn("Cat Fox", body)
        self.assertIn("\u00a310.00 to Ann Lee", body)

    def test_the_day_ends_in_the_members_own_time_zone(self):
        self.ok("PATCH", "/me", {"timezone": "Asia/Bishkek"}, who=self.bob)
        self.settle()
        self.at("2027-05-10T18:00:00Z")
        self.assertEqual(self.mailed("pay_late"), ["bob"])

    def test_no_date_no_late_mail(self):
        self.settle(None)
        self.at("2028-01-01T00:00:00Z")
        self.assertEqual(self.mails("pay_late"), [])

    def test_reopening_clears_and_settling_again_starts_afresh(self):
        self.settle()
        self.paid(self.bob)
        self.at(LATE_NOW)
        self.ok("POST", f"{self.url}/reopen")
        self.assertEqual(self.marks(), (None, {self.bob: False, self.cat: False}))
        self.settle()
        self.assertEqual(self.mailed("pay_late"), ["cat", "bob", "cat"])

    def test_export_carries_them_and_older_exports_load(self):
        self.settle()
        self.paid(self.bob)
        data = self.ok("GET", "/export")
        settled = data["ledgers"][str(self.walk)]["settled"]
        for name, expected in [("new", (PAY_BY, {self.bob: True, self.cat: False})),
                               ("old", (None, {self.bob: False, self.cat: False}))]:
            if name == "old":
                del settled["pay_by"]
                for payment in settled["payments"]:
                    payment.pop("paid", None)
            source = self.data / f"{name}.json"
            source.write_text(json.dumps(data))
            fresh = self.data / name
            fresh.mkdir()
            home, self.data = self.data, fresh
            self.set_time(NOW)
            self.open(IMPORT_FILE=str(source))
            self.assertEqual(self.marks(), expected)
            self.data = home
