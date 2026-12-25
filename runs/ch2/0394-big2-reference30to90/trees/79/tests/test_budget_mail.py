"""A trip's budget: what it allows, the figures with the costs, and the mail when it is passed."""

import json
import unittest

from support import AFTER, START, ClubTest


class TripBudgetTest(ClubTest):
    def setUp(self):
        super().setUp()
        # Dee, another organiser, makes the calls: the trip's only contact (the boss) is not the one who caused them.
        self.stand_in = self.member("Dee Ash", organiser=True)
        self.ann, self.bob, self.cy = self.members("Ann Lee", "Bob Ray", "Cy Poe")
        self.walk = self.trip()
        self.url = f"/trips/{self.walk}"
        self.ok("PATCH", self.url, {"budget": "60.00"})
        self.join(self.walk, self.ann, guest="Gus")
        self.join(self.walk, self.bob)
        self.join(self.walk, self.cy)

    def cost(self, amount, who=1):
        return self.ok("POST", f"{self.url}/costs", {"description": "x", "amount": amount}, who=who)["id"]

    def figures(self):
        return self.ok("GET", f"{self.url}/costs")["budget"]

    def test_field_is_kept_listed_and_checked(self):
        self.assertEqual(self.ok("GET", self.url)["budget_pence"], 6000)
        self.assertEqual(self.ok("GET", "/trips")["trips"][0]["budget_pence"], 6000)
        made = self.ok("POST", "/trips", {"title": "T", "starts_at": START, "places": 4, "budget": 12.5})["id"]
        self.assertEqual(self.ok("GET", f"/trips/{made}")["budget_pence"], 1250)
        self.ok("PATCH", f"/trips/{made}", {"title": "U"})
        self.assertEqual(self.ok("GET", f"/trips/{made}")["budget_pence"], 1250)
        self.ok("PATCH", f"/trips/{made}", {"budget": None})
        self.assertIsNone(self.ok("GET", f"/trips/{made}")["budget_pence"])
        self.assertIsNone(self.ok("GET", f"/trips/{self.trip()}")["budget_pence"])
        for bad in ["", "abc", "0", 0, "-5", "1.234", True, [], {}]:
            with self.subTest(bad=bad):
                self.assertTrue(self.refused(400, "PATCH", self.url, {"budget": bad}))
                self.assertTrue(self.refused(400, "POST", "/trips",
                                             {"title": "T", "starts_at": START, "places": 4, "budget": bad}))
        self.assertEqual(self.ok("GET", self.url)["budget_pence"], 6000)

    def test_costs_show_the_figures(self):
        self.assertEqual(self.figures(), {"per_person_pence": 6000, "people": 4,
                                          "allowed_pence": 24000, "left_pence": 24000})
        self.cost("100.00")
        self.ok("POST", f"{self.url}/costs", {"description": "y", "amount": "50", "category": "food",
                                              "shared_by": [self.bob]})
        self.assertEqual(self.figures()["left_pence"], 9000)
        both = self.ok("GET", f"{self.url}/costs?category=food")
        self.assertEqual(both["budget"]["left_pence"], 9000)
        self.ok("PATCH", f"/trips/{self.walk}", {"budget": None})
        self.assertIsNone(self.figures())

    def test_example_from_the_club(self):
        self.cost("200.00")
        self.leave(self.walk, self.bob)
        self.assertEqual(self.figures(), {"per_person_pence": 6000, "people": 3,
                                          "allowed_pence": 18000, "left_pence": -2000})
        self.assertEqual(len(self.mails("over_budget")), 1)

    def test_exactly_the_allowed_sum_is_not_over(self):
        self.cost("240.00")
        self.assertEqual(self.mails("over_budget"), [])
        self.cost("0.01")
        mail = self.mails("over_budget")
        self.assertEqual(len(mail), 1)
        self.assertIn("Peak walk", mail[0]["subject"])
        self.assertIn("Spent: £240.01\n", mail[0]["body"])
        self.assertIn("Planned: £240.00\n", mail[0]["body"])

    def test_sent_once_until_within_budget_again(self):
        first = self.cost("250.00")
        self.cost("10.00")
        self.assertEqual(len(self.mails("over_budget")), 1)
        self.ok("DELETE", f"{self.url}/costs/{first}")
        self.assertEqual(len(self.mails("over_budget")), 1)
        self.cost("300.00")
        self.assertEqual(len(self.mails("over_budget")), 2)

    def test_other_ways_of_going_over(self):
        cost = self.cost("230.00")
        self.ok("PATCH", f"{self.url}/costs/{cost}", {"amount": "241"})
        self.assertEqual(len(self.mails("over_budget")), 1)
        self.ok("PATCH", f"{self.url}/costs/{cost}", {"amount": "100"})
        self.ok("PATCH", self.url, {"budget": "20"})  # smaller budget
        self.assertEqual(len(self.mails("over_budget")), 2)
        self.ok("PATCH", self.url, {"budget": "60"})
        self.leave(self.walk, self.ann)  # and her guest: 120 allowed, 100 spent
        self.assertEqual(len(self.mails("over_budget")), 2)
        self.cost("21.00")
        self.assertEqual(len(self.mails("over_budget")), 3)

    def test_nobody_going_allows_nothing(self):
        for member in (self.ann, self.bob, self.cy):
            self.leave(self.walk, member)
        self.assertEqual(self.figures()["allowed_pence"], 0)
        self.cost("1.00")
        self.assertEqual(len(self.mails("over_budget")), 1)

    def test_no_budget_no_mail_and_nobody_is_stopped(self):
        other = self.trip()
        self.ok("POST", f"/trips/{other}/costs", {"description": "x", "amount": "999"})
        self.assertEqual(self.mails("over_budget"), [])
        self.cost("999.00")  # over, and still recorded
        self.assertEqual(len(self.mails("over_budget")), 1)

    def test_goes_to_contacts(self):
        self.cost("300")
        self.assertEqual([m["to"] for m in self.mails("over_budget")], ["boss@example.org"])  # the contact

    def test_started_trip_is_written_about(self):
        self.cost("100")
        self.at(AFTER)
        self.cost("200")
        self.assertEqual(len(self.mails("over_budget")), 1)

    def test_settled_trip_sends_none_but_reopened_one_does(self):
        self.cost("100")
        self.at(AFTER)
        self.ok("POST", f"{self.url}/settle")
        self.ok("PATCH", self.url, {"budget": "1"})
        self.assertEqual(self.mails("over_budget"), [])
        self.ok("POST", f"{self.url}/reopen")
        self.at("2027-05-02T09:00:00Z")
        self.assertEqual(len(self.mails("over_budget")), 1)

    def test_cancelled_and_restored(self):
        self.cost("300")
        self.assertEqual(len(self.mails("over_budget")), 1)
        self.ok("POST", f"{self.url}/cancel")
        self.ok("POST", f"{self.url}/restore")
        self.assertEqual(len(self.mails("over_budget")), 1)  # over all along
        # over while cancelled: mail when restored
        other = self.trip()
        self.join(other, self.ann)
        self.ok("PATCH", f"/trips/{other}", {"budget": "50"})
        self.ok("POST", f"/trips/{other}/costs", {"description": "x", "amount": "40"})
        self.ok("POST", f"/trips/{other}/cancel")
        self.ok("POST", f"/trips/{other}/costs", {"description": "y", "amount": "20"})
        self.assertEqual(len(self.mails("over_budget")), 1)
        self.ok("POST", f"/trips/{other}/restore")
        self.assertEqual(len(self.mails("over_budget")), 2)

    def test_accounts_show_over_pence(self):
        self.cost("250.00")
        trips = {t["id"]: t for t in self.ok("GET", "/accounts?year=2027")["trips"]}
        self.assertEqual(trips[self.walk]["over_pence"], 1000)
        self.cost("1.00")
        other = self.trip()
        self.join(other, self.ann)
        self.ok("POST", f"/trips/{other}/costs", {"description": "x", "amount": "5"})
        trips = {t["id"]: t for t in self.ok("GET", "/accounts?year=2027")["trips"]}
        self.assertEqual(trips[self.walk]["over_pence"], 1100)
        self.assertIsNone(trips[other]["over_pence"])
        self.ok("PATCH", f"/trips/{other}", {"budget": "10"})
        self.assertEqual(self.ok("GET", "/accounts?year=2027")["trips"][-1]["over_pence"], 0)

    def test_export_keeps_budget_and_mail_and_older_exports_load(self):
        self.cost("300")
        data = self.ok("GET", "/export")
        trip = next(t for t in data["trips"] if t["id"] == self.walk)
        self.assertEqual(trip["budget_pence"], 6000)
        self.assertTrue(trip["over_budget_told"])
        for t in data["trips"]:
            del t["budget_pence"], t["over_budget_told"]
        source = self.data / "old.json"
        source.write_text(json.dumps(data))
        fresh = self.data / "fresh"
        fresh.mkdir()
        self.data = fresh
        self.set_time("2027-04-01T12:00:00Z")
        self.open(IMPORT_FILE=str(source))
        self.assertIsNone(self.ok("GET", self.url)["budget_pence"])


if __name__ == "__main__":
    unittest.main()
