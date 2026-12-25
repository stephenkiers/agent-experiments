"""A budget for a trip, and the mail when the costs go over it."""

import json
import unittest

from support import AFTER, NOW, START, ClubTest


class BudgetTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cat = self.members("Ann Lee", "Bob Ray", "Cat Fox")
        self.walk = self.ok("POST", "/trips", {"title": "Peak walk", "starts_at": START, "places": 10,
                                               "budget": "60.00"})["id"]
        self.url = f"/trips/{self.walk}"
        self.join(self.walk, self.ann)
        self.join(self.walk, self.bob, guest="Gus")     # three people going, a guest included
        self.olly = self.member("Olly Oak", organiser=True)
        self.ok("PATCH", self.url, {"contacts": [1, self.olly]})

    def cost(self, amount, who=None, **extra):
        return self.ok("POST", f"{self.url}/costs", {"description": "Fuel", "amount": amount, **extra},
                       who=who or self.ann)["id"]

    def budget(self):
        return self.ok("GET", f"{self.url}/costs")["budget"]

    def over_mails(self):
        return [m for m in self.mails("over_budget") if m["to"] == self._emails[self.olly]]

    def test_shown_and_changed(self):
        self.assertEqual(self.ok("GET", self.url)["budget_pence"], 6000)
        self.assertEqual(self.ok("GET", "/trips")["trips"][0]["budget_pence"], 6000)
        self.ok("PATCH", self.url, {"budget": 45})
        self.assertEqual(self.ok("GET", self.url)["budget_pence"], 4500)
        self.ok("PATCH", self.url, {"budget": None})
        self.assertIsNone(self.ok("GET", self.url)["budget_pence"])
        self.assertIsNone(self.ok("GET", f"/trips/{self.trip()}")["budget_pence"])
        self.assertIsNone(self.budget())

    def test_bad_values(self):
        for bad in (0, "0.00", -5, "abc", "1.234", True, [5], {}, ""):
            with self.subTest(bad=bad):
                status, reply = self.call("POST", "/trips", {"title": "x", "starts_at": START, "places": 1,
                                                             "budget": bad})
                self.assertEqual(status, 400)
                self.assertIn("message", reply)
                self.refused(400, "PATCH", self.url, {"budget": bad})
        self.assertEqual(self.ok("GET", self.url)["budget_pence"], 6000)

    def test_figures_of_the_costs(self):
        self.assertEqual(self.budget(), {"per_person_pence": 6000, "people": 3, "allowed_pence": 18000,
                                         "left_pence": 18000})
        self.cost("50", category="food")
        self.cost("20.50", category="travel")
        reply = self.ok("GET", f"{self.url}/costs?category=food")
        self.assertEqual(reply["budget"]["left_pence"], 18000 - 7050)
        self.assertEqual(self.ok("GET", f"{self.url}/costs", who=self.bob)["budget"]["people"], 3)

    def test_mail_when_over(self):
        self.cost("120.00")
        self.assertEqual(self.over_mails(), [])
        self.cost("60.50")
        sent = self.over_mails()
        self.assertEqual(len(self.mails("over_budget")), 2)   # both contacts; ann did it, neither is her
        self.assertIn("Peak walk", sent[0]["subject"])
        self.assertIn("Spent: £180.50", sent[0]["body"])
        self.assertIn("Planned: £180.00", sent[0]["body"])
        self.assertEqual(self.budget()["left_pence"], -50)
        self.cost("10")
        self.assertEqual(len(self.over_mails()), 1)       # once

    def test_exactly_as_much_is_not_over(self):
        self.cost("180")
        self.assertEqual(self.over_mails(), [])
        self.assertEqual(self.budget()["left_pence"], 0)

    def test_again_only_after_being_within(self):
        first = self.cost("200")
        self.assertEqual(len(self.over_mails()), 1)
        self.ok("PATCH", f"{self.url}/costs/{first}", {"amount": "190"})
        self.assertEqual(len(self.over_mails()), 1)
        self.ok("PATCH", f"{self.url}/costs/{first}", {"amount": "150"})
        self.cost("40")                                     # 190: over again after being within
        self.assertEqual(len(self.over_mails()), 2)
        self.cost("40")
        self.assertEqual(len(self.over_mails()), 2)

    def test_a_dearer_cost(self):
        one = self.cost("100")
        self.ok("PATCH", f"{self.url}/costs/{one}", {"amount": "181"})
        self.assertIn("Spent: £181.00", self.over_mails()[0]["body"])

    def test_dropping_out_and_guest_off(self):
        self.cost("150")
        self.leave(self.walk, self.ann)                   # 2 people allow 120
        self.assertEqual(len(self.over_mails()), 1)
        self.assertIn("Planned: £120.00", self.over_mails()[0]["body"])

    def test_guest_who_stays_behind(self):
        self.cost("150")
        self.ok("POST", f"{self.url}/guest/remove", {"member_id": self.bob})
        self.assertEqual(len(self.over_mails()), 1)

    def test_a_smaller_budget(self):
        self.cost("100")
        self.ok("PATCH", self.url, {"budget": "30"})
        self.assertEqual(len(self.over_mails()), 1)
        self.assertIn("Planned: £90.00", self.over_mails()[0]["body"])

    def test_nobody_going_allows_nothing(self):
        self.leave(self.walk, self.ann)
        self.leave(self.walk, self.bob)
        self.assertEqual(self.budget()["allowed_pence"], 0)
        self.cost("1", who=1)
        self.assertEqual(len(self.over_mails()), 1)       # the other contact is told; the boss did it
        self.assertEqual(len(self.mails("over_budget")), 1)
        self.assertEqual(self.budget()["left_pence"], -100)
        self.cost("1", who=1)
        self.assertEqual(len(self.mails("over_budget")), 1)

    def test_no_budget_sends_nothing(self):
        other = self.trip()
        self.join(other, self.ann)
        self.ok("POST", f"/trips/{other}/costs", {"description": "x", "amount": 500}, who=self.ann)
        self.assertEqual(self.over_mails(), [])
        self.assertIsNone(self.ok("GET", f"/trips/{other}/costs")["budget"])

    def test_not_blocked(self):
        self.assertEqual(self.call("POST", f"{self.url}/costs", {"description": "x", "amount": "9999"},
                                   who=self.ann)[0], 201)

    def test_cancelled_then_restored(self):
        self.ok("POST", f"{self.url}/cancel")
        self.cost("500", who=1)
        self.assertEqual(self.over_mails(), [])
        self.ok("POST", f"{self.url}/restore")
        self.assertEqual(len(self.over_mails()), 1)

    def test_restored_after_being_told_and_over_ever_since(self):
        self.cost("500")
        self.assertEqual(len(self.over_mails()), 1)
        self.ok("POST", f"{self.url}/cancel")
        self.ok("POST", f"{self.url}/restore")
        self.assertEqual(len(self.over_mails()), 1)

    def test_restored_after_being_within_in_between(self):
        one = self.cost("500")
        self.ok("POST", f"{self.url}/cancel")
        self.ok("DELETE", f"{self.url}/costs/{one}", who=1)
        self.cost("500", who=1)
        self.ok("POST", f"{self.url}/restore")
        self.assertEqual(len(self.over_mails()), 2)

    def test_started_trip_sends(self):
        self.set_time(AFTER)
        self.cost("500")
        self.assertEqual(len(self.over_mails()), 1)

    def test_settled_sends_none(self):
        self.cost("100")
        self.set_time(AFTER)
        self.ok("POST", f"{self.url}/settle")
        self.ok("PATCH", self.url, {"budget": "10"})
        self.assertEqual(self.over_mails(), [])
        self.ok("POST", f"{self.url}/reopen")
        self.assertEqual(len(self.over_mails()), 1)

    def test_accounts(self):
        self.cost("200")
        other = self.trip()
        self.ok("POST", f"/trips/{other}/costs", {"description": "x", "amount": 5})
        rows = {row["id"]: row for row in self.ok("GET", "/accounts")["trips"]}
        self.assertEqual(rows[self.walk]["over_pence"], 2000)
        self.assertIsNone(rows[other]["over_pence"])
        self.ok("PATCH", f"{self.url}/costs/1", {"amount": "100"})
        rows = {row["id"]: row for row in self.ok("GET", "/accounts")["trips"]}
        self.assertEqual(rows[self.walk]["over_pence"], 0)

    def test_copy_keeps_the_budget_but_not_the_mail(self):
        self.cost("500")
        new = self.ok("POST", f"{self.url}/copy", {"starts_at": "2027-06-01T08:00:00Z", "with": ["arrangements"]})["id"]
        self.assertEqual(self.ok("GET", f"/trips/{new}")["budget_pence"], 6000)
        trips = {t["id"]: t for t in self.ok("GET", "/export")["trips"]}
        self.assertFalse(trips[new]["over_budget_sent"])
        self.assertTrue(trips[self.walk]["over_budget_sent"])

    def test_export_and_old_export(self):
        self.cost("500")
        data = self.ok("GET", "/export")
        trip = next(t for t in data["trips"] if t["id"] == self.walk)
        self.assertEqual((trip["budget_pence"], trip["over_budget_sent"]), (6000, True))
        data.pop("exported_at")
        for item in data["trips"]:
            item.pop("budget_pence"), item.pop("over_budget_sent")
        source = self.data / "old.json"
        source.write_text(json.dumps(data))
        self.data = self.data / "fresh"
        self.data.mkdir()
        self.set_time(NOW)
        self.open(IMPORT_FILE=str(source))
        self.assertIsNone(self.ok("GET", f"/trips/{self.walk}")["budget_pence"])
        self.assertEqual(self.ok("GET", "/trips")["trips"][0]["budget_pence"], None)


if __name__ == "__main__":
    unittest.main()
