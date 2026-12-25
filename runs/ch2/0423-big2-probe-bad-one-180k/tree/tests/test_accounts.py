"""The year's accounts and a member's own payments."""

import unittest

from support import AFTER, START, ClubTest

NEXT_YEAR = "2028-03-01T08:00:00Z"


class AccountsTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cat = self.members("Ann Lee", "Bob Ray", "Cat Fox")
        self.walk = self.trip(title="Peak walk")
        self.join(self.walk, self.ann)
        self.join(self.walk, self.bob, guest="Gus")
        self.ok("POST", f"/trips/{self.walk}/costs", {"description": "Fuel", "amount": "30", "paid_by": self.ann,
                                                       "category": "travel"})
        self.ok("POST", f"/trips/{self.walk}/costs", {"description": "Tea", "amount": "3", "paid_by": self.ann})
        self.set_time(AFTER)

    def settle(self, walk=None, **body):
        self.ok("POST", f"/trips/{walk or self.walk}/settle", body)

    def test_not_for_members(self):
        self.refused(403, "GET", "/accounts", who=self.ann)
        for bad in ("27", "20277", "abcd", "2027-1"):
            self.refused(400, "GET", f"/accounts?year={bad}")

    def test_year_unsettled(self):
        got = self.ok("GET", "/accounts?year=2027")
        self.assertEqual(got["year"], 2027)
        row = got["trips"][0]
        self.assertEqual((row["id"], row["title"], row["date"], row["cancelled"]), (self.walk, "Peak walk", "2027-05-01", False))
        self.assertEqual((row["total_pence"], row["people"], row["per_person_pence"]), (3300, 3, 1100))
        self.assertEqual(row["category_totals_pence"], {"travel": 3000, "uncategorised": 300})
        self.assertEqual((row["settled"], row["unpaid_pence"]), (False, None))
        self.assertEqual((got["total_pence"], got["unpaid_pence"], got["members"]), (3300, 0, []))
        self.assertEqual(got["category_totals_pence"], {"travel": 3000, "uncategorised": 300})
        self.assertEqual(self.ok("GET", "/accounts?year=2026")["trips"], [])

    def test_default_year_is_present(self):
        self.assertEqual(self.ok("GET", "/accounts")["year"], 2027)
        self.assertEqual(len(self.ok("GET", "/accounts")["trips"]), 1)

    def test_only_trips_with_costs_and_order(self):
        self.trip(title="No costs")
        late = self.trip(starts_at="2027-03-01T08:00:00Z", title="Earlier")
        self.ok("POST", f"/trips/{late}/costs", {"description": "Fuel", "amount": "10"})
        self.assertEqual([t["title"] for t in self.ok("GET", "/accounts")["trips"]], ["Earlier", "Peak walk"])
        self.assertEqual(self.ok("GET", "/accounts")["trips"][0]["per_person_pence"], None)

    def test_cancelled_listed(self):
        self.ok("POST", f"/trips/{self.walk}/cancel", {})
        self.assertTrue(self.ok("GET", "/accounts")["trips"][0]["cancelled"])

    def test_settled_unpaid_and_members(self):
        self.settle()
        got = self.ok("GET", "/accounts")
        self.assertEqual(got["trips"][0]["settled"], True)
        self.assertEqual(got["trips"][0]["unpaid_pence"], 2200)
        self.assertEqual(got["unpaid_pence"], 2200)
        self.assertEqual(got["members"], [
            {"member_id": self.ann, "name": "Ann Lee", "to_pay_pence": 0, "to_get_pence": 2200},
            {"member_id": self.bob, "name": "Bob Ray", "to_pay_pence": 2200, "to_get_pence": 0}])

    def test_paid_disappears_and_reopen(self):
        self.settle(pay_by="2027-06-01")
        mine = self.ok("GET", "/me/accounts", who=self.bob)
        self.assertEqual(mine["pays"], [{"trip_id": self.walk, "title": "Peak walk", "amount_pence": 2200,
                                         "pay_by": "2027-06-01", "to_name": "Ann L."}])
        self.assertEqual(mine["gets"], [])
        got = self.ok("GET", "/me/accounts", who=self.ann)
        self.assertEqual(got["gets"][0]["from_name"], "Bob R.")
        self.assertEqual(self.ok("GET", "/me/accounts", who=self.cat), {"pays": [], "gets": []})
        self.ok("POST", f"/trips/{self.walk}/settlement/paid", {"to": self.ann}, who=self.bob)
        self.assertEqual(self.ok("GET", "/me/accounts", who=self.bob)["pays"], [])
        self.assertEqual(self.ok("GET", "/me/accounts", who=self.ann)["gets"], [])
        got = self.ok("GET", "/accounts")
        self.assertEqual((got["unpaid_pence"], got["members"]), (0, []))
        self.assertEqual(got["trips"][0]["unpaid_pence"], 0)

    def test_reopen_removes(self):
        self.settle()
        self.ok("POST", f"/trips/{self.walk}/reopen", {})
        self.assertEqual(self.ok("GET", "/me/accounts", who=self.bob)["pays"], [])
        got = self.ok("GET", "/accounts")
        self.assertEqual((got["unpaid_pence"], got["members"], got["trips"][0]["unpaid_pence"]), (0, [], None))
        self.settle()
        self.assertEqual(len(self.ok("GET", "/me/accounts", who=self.bob)["pays"]), 1)

    def test_me_accounts_every_year_in_order(self):
        self.set_time("2027-03-01T08:00:00Z")
        other = self.trip(starts_at="2027-04-10T08:00:00Z", title="Early")
        self.join(other, self.ann)
        self.join(other, self.bob)
        self.ok("POST", f"/trips/{other}/costs", {"description": "Fuel", "amount": "10", "paid_by": self.ann})
        self.set_time(AFTER)
        self.settle(other)
        self.settle()
        titles = [row["title"] for row in self.ok("GET", "/me/accounts", who=self.bob)["pays"]]
        self.assertEqual(titles, ["Early", "Peak walk"])
        self.assertIsNone(self.ok("GET", "/me/accounts", who=self.bob)["pays"][0]["pay_by"])


if __name__ == "__main__":
    unittest.main()
