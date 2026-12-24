"""Change 24: a date to pay by."""

import json

from support import BOSS, ClubTest

AFTER_TRIP = "2027-05-02T08:00:00Z"


class PayByTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cat = self.members("Ann Lee", "Bob Ray", "Cat Fox")
        self.walk = self.trip()
        self.url = f"/trips/{self.walk}"
        for member in (self.ann, self.bob, self.cat):
            self.join(self.walk, member)
        self.ok("POST", f"{self.url}/costs", {"description": "Hut", "amount": "30", "paid_by": self.ann})
        self.set_time(AFTER_TRIP)

    def settlement(self, who=1):
        return self.ok("GET", f"{self.url}/settlement", who=who)

    def settle(self, **body):
        self.ok("POST", f"{self.url}/settle", body)

    def test_pay_by_is_kept_and_payments_start_unpaid(self):
        self.assertIsNone(self.settlement()["pay_by"])
        self.settle(pay_by="2027-05-10")
        view = self.settlement()
        self.assertEqual(view["pay_by"], "2027-05-10")
        self.assertEqual([p["paid"] for p in view["payments"]], [False, False])
        self.assertEqual([p["paid"] for p in self.settlement(self.bob)["payments"]], [False])

    def test_without_pay_by_it_is_null(self):
        self.settle()
        self.assertIsNone(self.settlement()["pay_by"])
        self.assertEqual(self.mails("pay_late"), [])
        self.set_time("2028-01-01T00:00:00Z")
        self.office.tick()
        self.assertEqual(self.mails("pay_late"), [])

    def test_a_bad_date_is_refused_and_nothing_is_settled(self):
        for bad in ["soon", "2027-02-30", "10/05/2027", 20270510, ["2027-05-10"], True, ""]:
            with self.subTest(bad=bad):
                self.refused(400, "POST", f"{self.url}/settle", {"pay_by": bad})
        self.assertFalse(self.settlement()["settled"])
        self.assertEqual(self.mails("owe"), [])

    def test_the_owe_mails_still_go(self):
        self.settle(pay_by="2027-05-10")
        self.assertEqual(sorted(self.mailed("owe")), ["bob", "cat"])

    def test_marking_a_payment_paid(self):
        self.refused(409, "POST", f"{self.url}/settlement/paid", {"to": self.ann}, who=self.bob)
        self.settle()
        self.ok("POST", f"{self.url}/settlement/paid", {"to": self.ann}, who=self.bob)
        self.ok("POST", f"{self.url}/settlement/paid", {"to": self.ann}, who=self.bob)          # twice: nothing new
        paid = {p["from"]: p["paid"] for p in self.settlement()["payments"]}
        self.assertEqual(paid, {self.bob: True, self.cat: False})
        self.assertEqual({p["from"]: p["paid"] for p in self.settlement(self.cat)["payments"]}, {self.cat: False})

    def test_who_may_mark_what(self):
        self.settle()
        self.refused(404, "POST", f"{self.url}/settlement/paid", {"to": self.cat}, who=self.bob)     # no such payment
        self.refused(404, "POST", f"{self.url}/settlement/paid", {"to": self.ann}, who=self.ann)
        self.refused(403, "POST", f"{self.url}/settlement/paid", {"to": self.ann, "from": self.cat}, who=self.bob)
        self.ok("POST", f"{self.url}/settlement/paid", {"to": self.ann, "from": self.bob}, who=self.bob)
        self.ok("POST", f"{self.url}/settlement/paid", {"to": self.ann, "from": self.cat})              # an organiser
        self.refused(404, "POST", f"{self.url}/settlement/paid", {"to": self.ann, "from": 99})
        self.refused(400, "POST", f"{self.url}/settlement/paid", {})
        self.refused(400, "POST", f"{self.url}/settlement/paid", {"to": "x"})
        self.assertEqual({p["from"]: p["paid"] for p in self.settlement()["payments"]},
                         {self.bob: True, self.cat: True})

    def test_late_mails_go_once_when_the_date_is_over(self):
        self.settle(pay_by="2027-05-10")
        self.at("2027-05-10T22:59:59Z")                    # still the 10th in London
        self.assertEqual(self.mails("pay_late"), [])
        self.at("2027-05-10T23:00:00Z")
        self.assertEqual(sorted(self.mailed("pay_late")), ["bob", "cat"])
        bob = [m for m in self.mails("pay_late") if m["to"] == "bob@example.org"][0]
        self.assertIn("£10.00", bob["body"])
        self.assertIn("Ann Lee", bob["body"])
        contacts = self.mails("pay_late_contacts")
        self.assertEqual(sorted("Bob Ray" if "Bob Ray" in m["subject"] else "Cat Fox" for m in contacts),
                         ["Bob Ray", "Cat Fox"])
        self.assertTrue(all("£10.00" in m["body"] and "Ann Lee" in m["body"] for m in contacts))
        self.assertEqual({m["to"] for m in contacts}, {BOSS})
        self.assertEqual(len(contacts), 2)
        self.at("2027-05-12T00:00:00Z")
        self.office.tick()
        self.assertEqual((len(self.mails("pay_late")), len(self.mails("pay_late_contacts"))), (2, 2))

    def test_only_those_who_have_not_paid_are_chased(self):
        self.settle(pay_by="2027-05-10")
        self.ok("POST", f"{self.url}/settlement/paid", {"to": self.ann}, who=self.bob)
        self.at("2027-05-11T00:00:00Z")
        self.assertEqual(self.mailed("pay_late"), ["cat"])
        self.assertIn("Cat Fox", self.mails("pay_late_contacts")[0]["body"])
        self.assertNotIn("Bob Ray", self.mails("pay_late_contacts")[0]["body"])

    def test_the_date_is_where_the_member_is(self):
        self.ok("PATCH", "/me", {"timezone": "Asia/Bishkek"}, who=self.bob)        # UTC+6
        self.settle(pay_by="2027-05-10")
        self.at("2027-05-10T18:00:00Z")                                              # midnight in Bishkek
        self.assertEqual(self.mailed("pay_late"), ["bob"])
        self.at("2027-05-10T23:00:00Z")
        self.assertEqual(sorted(self.mailed("pay_late")), ["bob", "cat"])

    def test_every_contact_hears_about_a_late_member(self):
        zed = self.member("Zed Poe", organiser=True)
        self.ok("PATCH", self.url, {"contacts": [1, zed]})
        self.settle(pay_by="2027-05-10")
        self.at("2027-05-11T00:00:00Z")
        self.assertEqual(sorted(m["to"] for m in self.mails("pay_late_contacts")),
                         sorted([BOSS, "zed@example.org"] * 2))

    def test_a_date_already_over_chases_at_once(self):
        self.settle(pay_by="2027-05-01")
        self.assertEqual(sorted(self.mailed("pay_late")), ["bob", "cat"])

    def test_reopening_starts_afresh(self):
        self.settle(pay_by="2027-05-10")
        self.ok("POST", f"{self.url}/settlement/paid", {"to": self.ann}, who=self.bob)
        self.at("2027-05-11T00:00:00Z")
        self.ok("POST", f"{self.url}/reopen")
        view = self.settlement()
        self.assertEqual((view["settled"], view["pay_by"]), (False, None))
        self.assertEqual([p["paid"] for p in view["payments"]], [False, False])
        self.refused(409, "POST", f"{self.url}/settlement/paid", {"to": self.ann}, who=self.bob)
        self.settle(pay_by="2027-06-10")
        self.assertEqual(self.settlement()["pay_by"], "2027-06-10")
        self.assertEqual([p["paid"] for p in self.settlement()["payments"]], [False, False])
        self.at("2027-05-20T00:00:00Z")
        self.assertEqual(len(self.mails("pay_late")), 1)                            # no new ones yet
        self.at("2027-06-11T00:00:00Z")
        self.assertEqual(len(self.mails("pay_late")), 3)

    def test_export_carries_them_and_old_exports_load(self):
        self.settle(pay_by="2027-05-10")
        self.ok("POST", f"{self.url}/settlement/paid", {"to": self.ann}, who=self.bob)
        data = self.ok("GET", "/export")
        settled = data["ledgers"][str(self.walk)]["settled"]
        self.assertEqual(settled["pay_by"], "2027-05-10")
        self.assertEqual(sorted(p["paid"] for p in settled["payments"]), [False, True])
        del settled["pay_by"], settled["late_told"]
        for payment in settled["payments"]:
            del payment["paid"]
        source = self.data / "old.json"
        source.write_text(json.dumps(data))
        fresh = self.data / "fresh"
        fresh.mkdir()
        self.data = fresh
        self.set_time("2027-04-01T12:00:00Z")
        self.open(IMPORT_FILE=str(source))
        self.set_time("2028-01-01T00:00:00Z")
        view = self.settlement()
        self.assertEqual((view["pay_by"], [p["paid"] for p in view["payments"]]), (None, [False, False]))
        self.assertEqual(self.mails("pay_late"), [])
