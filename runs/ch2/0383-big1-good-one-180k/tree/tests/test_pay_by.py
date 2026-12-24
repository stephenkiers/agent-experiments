"""A date to pay by, paid marks and late mails."""

import json

from support import ClubTest, NOW


class PayByTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cat = self.members("Ann Lee", "Bob Ray", "Cat Fox")
        self.walk = self.trip()
        self.url = f"/trips/{self.walk}"
        for member in (self.ann, self.bob, self.cat):
            self.join(self.walk, member)
        self.ok("POST", f"{self.url}/costs", {"description": "Hut", "amount": "30", "paid_by": self.ann})
        self.at("2027-05-02T12:00:00Z")

    def settle(self, **body):
        return self.ok("POST", f"{self.url}/settle", body)

    def view(self, who=1):
        return self.ok("GET", f"{self.url}/settlement", who=who)

    def paid(self, who=1):
        return {(p["from"], p["to"]): p["paid"] for p in self.view(who)["payments"]}

    def test_pay_by_and_paid_flags(self):
        self.assertIsNone(self.view()["pay_by"])
        self.settle(pay_by="2027-05-10")
        view = self.view()
        self.assertEqual(view["pay_by"], "2027-05-10")
        self.assertEqual(self.paid(), {(self.bob, self.ann): False, (self.cat, self.ann): False})

    def test_no_pay_by_is_null(self):
        self.settle()
        self.assertIsNone(self.view()["pay_by"])

    def test_bad_pay_by(self):
        for bad in ["10/05/2027", "2027-13-01", "2027-02-30", 20270510, "2027-5-1", "", "2027-W01-1", ["x"], True]:
            with self.subTest(bad=bad):
                status, reply = self.call("POST", f"{self.url}/settle", {"pay_by": bad})[:2]
                self.assertEqual(status, 400)
                self.assertTrue(reply["message"])
        self.assertFalse(self.view()["settled"])

    def test_mark_paid_own_and_by_organiser(self):
        self.settle(pay_by="2027-05-10")
        self.ok("POST", f"{self.url}/settlement/paid", {"to": self.ann}, who=self.bob)
        self.ok("POST", f"{self.url}/settlement/paid", {"to": self.ann}, who=self.bob)
        self.assertEqual(self.paid(), {(self.bob, self.ann): True, (self.cat, self.ann): False})
        self.ok("POST", f"{self.url}/settlement/paid", {"to": self.ann, "from": self.cat})
        self.assertEqual(self.paid(self.cat), {(self.cat, self.ann): True})

    def test_member_cannot_mark_for_others(self):
        self.settle()
        self.refused(403, "POST", f"{self.url}/settlement/paid", {"to": self.ann, "from": self.cat}, who=self.bob)
        self.assertFalse(any(self.paid().values()))

    def test_missing_payments_and_unsettled(self):
        self.refused(409, "POST", f"{self.url}/settlement/paid", {"to": self.ann}, who=self.bob)
        self.settle()
        self.refused(404, "POST", f"{self.url}/settlement/paid", {"to": self.cat}, who=self.bob)
        self.refused(404, "POST", f"{self.url}/settlement/paid", {"to": self.ann}, who=self.ann)
        self.refused(404, "POST", f"{self.url}/settlement/paid", {"to": self.ann, "from": 99})
        self.refused(404, "POST", "/trips/99/settlement/paid", {"to": self.ann})
        self.refused(400, "POST", f"{self.url}/settlement/paid", {}, who=self.bob)

    def test_late_mails_once_each(self):
        self.settle(pay_by="2027-05-10")
        self.ok("POST", f"{self.url}/settlement/paid", {"to": self.ann}, who=self.cat)
        self.at("2027-05-10T22:59:00Z")
        self.assertEqual(self.mails("pay_late"), [])
        self.at("2027-05-10T23:00:00Z")
        self.assertEqual(self.mailed("pay_late"), ["bob"])
        late = self.mails("pay_late")[0]
        self.assertIn("£10.00", late["body"])
        self.assertIn("Ann Lee", late["body"])
        contacts = self.mails("pay_late_contacts")
        self.assertEqual(len(contacts), 1)
        self.assertEqual(contacts[0]["to"], "boss@example.org")
        for text in ("Bob Ray", "£10.00", "Ann Lee"):
            self.assertIn(text, contacts[0]["body"])
        self.at("2027-06-10T00:00:00Z")
        self.assertEqual((len(self.mails("pay_late")), len(self.mails("pay_late_contacts"))), (1, 1))

    def test_no_late_mail_without_date_or_when_paid(self):
        self.settle()
        self.at("2028-01-01T00:00:00Z")
        self.assertEqual(self.mails("pay_late"), [])
        self.assertEqual(self.mails("pay_late_contacts"), [])

    def test_paid_before_date_passes_means_no_mail(self):
        self.settle(pay_by="2027-05-10")
        for member in (self.bob, self.cat):
            self.ok("POST", f"{self.url}/settlement/paid", {"to": self.ann}, who=member)
        self.at("2027-06-01T00:00:00Z")
        self.assertEqual(self.mails("pay_late"), [])

    def test_reopen_clears_and_settling_again_is_fresh(self):
        self.settle(pay_by="2027-05-10")
        self.ok("POST", f"{self.url}/settlement/paid", {"to": self.ann}, who=self.bob)
        self.ok("POST", f"{self.url}/reopen")
        view = self.view()
        self.assertEqual((view["settled"], view["pay_by"]), (False, None))
        self.assertFalse(any(self.paid().values()))
        self.at("2027-06-01T00:00:00Z")
        self.assertEqual(self.mails("pay_late"), [])
        self.settle(pay_by="2027-06-05")
        self.assertEqual(self.view()["pay_by"], "2027-06-05")
        self.assertFalse(any(self.paid().values()))
        self.at("2027-06-06T00:00:00Z")
        self.assertEqual(sorted(self.mailed("pay_late")), ["bob", "cat"])

    def test_export_carries_and_old_exports_load(self):
        self.settle(pay_by="2027-05-10")
        self.ok("POST", f"{self.url}/settlement/paid", {"to": self.ann}, who=self.bob)
        exported = self.ok("GET", "/export")
        settled = exported["ledgers"][str(self.walk)]["settled"]
        self.assertEqual(settled["pay_by"], "2027-05-10")
        self.assertEqual([p["paid"] for p in settled["payments"]], [True, False])
        settled.pop("pay_by"), settled.pop("late_told")
        for payment in settled["payments"]:
            del payment["paid"]
        exported.pop("exported_at", None)
        source = self.data.parent / "old.json"
        source.write_text(json.dumps(exported))
        self.data = self.data / "fresh"
        self.data.mkdir()
        self.set_time("2027-05-02T12:00:00Z")
        self.open(IMPORT_FILE=str(source))
        view = self.view()
        self.assertEqual(view["pay_by"], None)
        self.assertEqual(self.paid(), {(self.bob, self.ann): False, (self.cat, self.ann): False})
