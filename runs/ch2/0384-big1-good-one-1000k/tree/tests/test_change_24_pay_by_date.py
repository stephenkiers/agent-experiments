"""Change 24: a date to pay by."""

import json

from support import AFTER, ClubTest


class PayByTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cat = self.members("Ann Lee", "Bob Ray", "Cat Fox")
        self.walk = self.trip()
        for member in (self.ann, self.bob, self.cat):
            self.join(self.walk, member)
        self.url = f"/trips/{self.walk}"
        self.ok("POST", f"{self.url}/costs", {"description": "Hut", "amount": "30", "paid_by": self.ann})
        self.set_time(AFTER)

    def settle(self, **body):
        return self.ok("POST", f"{self.url}/settle", body)

    def settlement(self, who=1):
        return self.ok("GET", f"{self.url}/settlement", who=who)

    def test_settlement_shows_pay_by_and_unpaid_payments(self):
        self.assertEqual(self.settlement()["pay_by"], None)
        self.settle(pay_by="2027-05-10")
        settlement = self.settlement()
        self.assertEqual(settlement["pay_by"], "2027-05-10")
        self.assertEqual([p["paid"] for p in settlement["payments"]], [False, False])
        self.assertEqual([p["paid"] for p in self.settlement(self.bob)["payments"]], [False])

    def test_no_pay_by_is_null_and_bad_ones_are_refused(self):
        for bad in ["tomorrow", "2027-02-30", 5, True, "2027-5-1", ""]:
            with self.subTest(bad=bad):
                self.assertTrue(self.refused(400, "POST", f"{self.url}/settle", {"pay_by": bad}))
        self.assertFalse(self.settlement()["settled"])
        self.settle()
        self.assertIsNone(self.settlement()["pay_by"])
        self.assertEqual(len(self.mails("owe")), 2)

    def test_marking_paid(self):
        self.settle(pay_by="2027-05-10")
        self.ok("POST", f"{self.url}/settlement/paid", {"to": self.ann}, who=self.bob)
        self.ok("POST", f"{self.url}/settlement/paid", {"to": self.ann}, who=self.bob)
        paid = {p["from"]: p["paid"] for p in self.settlement()["payments"]}
        self.assertEqual(paid, {self.bob: True, self.cat: False})
        self.ok("POST", f"{self.url}/settlement/paid", {"to": self.ann, "from": self.cat})
        self.assertTrue(all(p["paid"] for p in self.settlement()["payments"]))

    def test_marking_paid_refusals(self):
        self.refused(409, "POST", f"{self.url}/settlement/paid", {"to": self.ann}, who=self.bob)
        self.settle()
        self.refused(404, "POST", f"{self.url}/settlement/paid", {"to": self.cat}, who=self.bob)
        self.refused(404, "POST", f"{self.url}/settlement/paid", {"to": self.ann}, who=self.ann)
        self.refused(404, "POST", f"{self.url}/settlement/paid", {"to": self.ann, "from": 99})
        self.refused(403, "POST", f"{self.url}/settlement/paid", {"to": self.ann, "from": self.cat}, who=self.bob)
        self.refused(400, "POST", f"{self.url}/settlement/paid", {}, who=self.bob)
        self.refused(404, "POST", "/trips/99/settlement/paid", {"to": 1})
        self.assertFalse(any(p["paid"] for p in self.settlement()["payments"]))

    def test_late_mails_go_once_when_the_date_is_over(self):
        self.settle(pay_by="2027-05-10")
        self.ok("POST", f"{self.url}/settlement/paid", {"to": self.ann}, who=self.cat)
        self.at("2027-05-10T22:59:59Z")  # still the 10th in London
        self.assertEqual(self.mails("pay_late"), [])
        self.at("2027-05-10T23:00:00Z")
        late = self.mails("pay_late")
        self.assertEqual([m["to"] for m in late], ["bob@example.org"])
        self.assertIn("£10.00", late[0]["body"])
        self.assertIn("Ann Lee", late[0]["body"])
        contacts = self.mails("pay_late_contacts")
        self.assertEqual([m["to"] for m in contacts], ["boss@example.org"])
        for text in ("Bob Ray", "£10.00", "Ann Lee"):
            self.assertIn(text, contacts[0]["body"])
        self.at("2027-06-10T12:00:00Z")
        self.assertEqual((len(self.mails("pay_late")), len(self.mails("pay_late_contacts"))), (1, 1))
        self.open()
        self.office.tick()
        self.assertEqual(len(self.mails("pay_late")), 1)

    def test_nothing_if_everyone_paid_in_time(self):
        self.settle(pay_by="2027-05-10")
        self.ok("POST", f"{self.url}/settlement/paid", {"to": self.ann}, who=self.cat)
        self.ok("POST", f"{self.url}/settlement/paid", {"to": self.ann}, who=self.bob)
        self.at("2027-06-10T12:00:00Z")
        self.assertEqual(self.mails("pay_late"), [])
        self.assertEqual(self.mails("pay_late_contacts"), [])

    def test_the_date_is_where_the_member_is(self):
        self.ok("PATCH", "/me", {"timezone": "Asia/Bishkek"}, who=self.bob)
        self.settle(pay_by="2027-05-10")
        self.at("2027-05-10T18:00:00Z")  # midnight in Bishkek
        self.assertEqual([m["to"] for m in self.mails("pay_late")], ["bob@example.org"])
        self.at("2027-05-10T23:00:00Z")
        self.assertEqual([m["to"] for m in self.mails("pay_late")], ["bob@example.org", "cat@example.org"])
        self.assertIn("(Asia/Bishkek)", self.mails("pay_late")[0]["body"])

    def test_no_pay_by_means_no_chasing(self):
        self.settle()
        self.at("2028-01-01T12:00:00Z")
        self.assertEqual(self.mails("pay_late"), [])

    def test_reopening_clears_pay_by_and_marks_and_settling_again_starts_afresh(self):
        self.settle(pay_by="2027-05-10")
        self.ok("POST", f"{self.url}/settlement/paid", {"to": self.ann}, who=self.bob)
        self.at("2027-05-11T12:00:00Z")
        self.assertEqual(len(self.mails("pay_late")), 1)
        self.ok("POST", f"{self.url}/reopen")
        settlement = self.settlement()
        self.assertEqual((settlement["settled"], settlement["pay_by"]), (False, None))
        self.assertFalse(any(p["paid"] for p in settlement["payments"]))
        self.settle(pay_by="2027-05-12")
        self.assertFalse(any(p["paid"] for p in self.settlement()["payments"]))
        self.at("2027-05-13T12:00:00Z")
        self.assertEqual(len(self.mails("pay_late")), 3)  # earlier one, then both owing again
        self.assertEqual(len(self.mails("pay_late_contacts")), 3)

    def test_export_carries_them_and_old_exports_load(self):
        self.settle(pay_by="2027-05-10")
        self.ok("POST", f"{self.url}/settlement/paid", {"to": self.ann}, who=self.bob)
        data = self.ok("GET", "/export")
        settled = data["ledgers"][str(self.walk)]["settled"]
        self.assertEqual(settled["pay_by"], "2027-05-10")
        self.assertEqual([p["paid"] for p in settled["payments"]].count(True), 1)
        del settled["pay_by"]
        for payment in settled["payments"]:
            del payment["paid"]
        source = self.data / "old.json"
        source.write_text(json.dumps(data))
        fresh = self.data / "fresh"
        fresh.mkdir()
        self.data = fresh
        self.set_time(AFTER)
        self.open(IMPORT_FILE=str(source))
        settlement = self.settlement()
        self.assertEqual((settlement["settled"], settlement["pay_by"]), (True, None))
        self.assertFalse(any(p["paid"] for p in settlement["payments"]))
        self.at("2028-01-01T12:00:00Z")
        self.assertEqual(self.mails("pay_late"), [])
