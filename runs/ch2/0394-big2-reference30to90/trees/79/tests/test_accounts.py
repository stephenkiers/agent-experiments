"""The year's accounts for the treasurer, and a member's own accounts."""

import unittest

from support import AFTER, ClubTest


class AccountsTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cat = self.members("Ann Lee", "Bob Ray", "Cat Moss")
        self.walk = self.trip()
        for who in (self.ann, self.bob):
            self.join(self.walk, who)
        self.join(self.walk, self.cat, guest="Guest")
        self.cost(self.walk, "Hut", 30, "beds", self.ann)
        self.cost(self.walk, "Fuel", 10.01, None, self.ann)

    def cost(self, trip, what, amount, category, who):
        body = {"description": what, "amount": amount}
        if category:
            body["category"] = category
        self.ok("POST", f"/trips/{trip}/costs", body, who=who)

    def settle(self, trip):
        self.set_time(AFTER)
        self.ok("POST", f"/trips/{trip}/settle", {})

    def test_members_are_refused_and_bad_years_too(self):
        self.refused(403, "GET", "/accounts", who=self.ann)
        self.refused(401, "GET", "/accounts", who=None)
        for bad in ["20", "20270", "abc", "", "2027&year=2028"]:
            with self.subTest(bad=bad):
                self.assertTrue(self.refused(400, "GET", f"/accounts?year={bad}"))

    def test_year_and_default(self):
        reply = self.ok("GET", "/accounts?year=2027")
        self.assertEqual(reply["year"], 2027)
        self.assertEqual(self.ok("GET", "/accounts")["year"], 2027)  # the clock says 2027
        empty = self.ok("GET", "/accounts?year=2026")
        self.assertEqual((empty["trips"], empty["total_pence"], empty["category_totals_pence"],
                          empty["unpaid_pence"], empty["members"]), ([], 0, {}, 0, []))

    def test_trip_lines_and_totals(self):
        quiet = self.trip(title="No costs")
        reply = self.ok("GET", "/accounts?year=2027")
        self.assertEqual([t["id"] for t in reply["trips"]], [self.walk])
        line = reply["trips"][0]
        self.assertEqual((line["title"], line["date"], line["cancelled"]), ("Peak walk", "2027-05-01", False))
        self.assertEqual(line["total_pence"], 4001)
        self.assertEqual(line["category_totals_pence"]["beds"], 3000)
        self.assertEqual(sum(line["category_totals_pence"].values()), 4001)
        self.assertEqual(line["people"], 4)
        self.assertEqual(line["per_person_pence"], 1000)  # 4001 / 4, rounded
        self.assertEqual((line["settled"], line["unpaid_pence"]), (False, None))
        self.assertEqual(reply["total_pence"], 4001)
        self.assertEqual(reply["unpaid_pence"], 0)
        self.assertEqual(reply["members"], [])
        self.assertNotIn(quiet, [t["id"] for t in reply["trips"]])

    def test_date_is_in_club_zone_and_order(self):
        late = self.trip(starts_at="2027-12-31T23:30:00Z", title="New year")  # 2027-12-31 in London
        early = self.trip(starts_at="2026-12-31T23:30:00Z", title="Old")      # 2026-12-31 London
        edge = self.trip(starts_at="2028-12-31T23:30:00Z")
        for t in (late, early, edge):
            self.cost(t, "x", 5, "food", self.ann)
        ids = [t["id"] for t in self.ok("GET", "/accounts?year=2027")["trips"]]
        self.assertEqual(ids, [self.walk, late])
        self.assertEqual([t["id"] for t in self.ok("GET", "/accounts?year=2026")["trips"]], [early])
        winter = self.trip(starts_at="2027-01-01T00:30:00Z")  # still 2027 in London
        self.cost(winter, "x", 5, "food", self.ann)
        self.assertEqual(self.ok("GET", "/accounts?year=2027")["trips"][0]["id"], winter)

    def test_cancelled_trip_with_costs_is_listed(self):
        other = self.trip(title="Off")
        self.cost(other, "Deposit", 12, "other", self.ann)
        self.ok("POST", f"/trips/{other}/cancel", {})
        line = [t for t in self.ok("GET", "/accounts?year=2027")["trips"] if t["id"] == other][0]
        self.assertTrue(line["cancelled"])
        self.assertEqual(line["total_pence"], 1200)
        if line["people"] == 0:
            self.assertIsNone(line["per_person_pence"])

    def test_settled_unpaid_and_members(self):
        self.settle(self.walk)
        pay = self.ok("GET", f"/trips/{self.walk}/settlement")["payments"]
        self.assertTrue(pay)
        total = sum(p["amount_pence"] for p in pay)
        reply = self.ok("GET", "/accounts?year=2027")
        self.assertEqual(reply["trips"][0]["unpaid_pence"], total)
        self.assertTrue(reply["trips"][0]["settled"])
        self.assertEqual(reply["unpaid_pence"], total)
        self.assertEqual(sum(m["to_pay_pence"] for m in reply["members"]), total)
        self.assertEqual(sum(m["to_get_pence"] for m in reply["members"]), total)
        ids = [m["member_id"] for m in reply["members"]]
        self.assertEqual(ids, sorted(ids))
        self.assertTrue(all(m["to_pay_pence"] or m["to_get_pence"] for m in reply["members"]))
        # one pays: it goes at once
        first = pay[0]
        self.ok("POST", f"/trips/{self.walk}/settlement/paid", {"from": first["from"], "to": first["to"]})
        again = self.ok("GET", "/accounts?year=2027")
        self.assertEqual(again["unpaid_pence"], total - first["amount_pence"])
        # reopening takes the trip's payments out
        self.ok("POST", f"/trips/{self.walk}/reopen", {})
        reopened = self.ok("GET", "/accounts?year=2027")
        self.assertEqual((reopened["unpaid_pence"], reopened["members"]), (0, []))
        self.assertIsNone(reopened["trips"][0]["unpaid_pence"])
        self.assertFalse(reopened["trips"][0]["settled"])

    def test_left_member_still_listed_and_not_netted(self):
        self.settle(self.walk)
        self.ok("DELETE", f"/members/{self.bob}")
        names = {m["member_id"]: m for m in self.ok("GET", "/accounts?year=2027")["members"]}
        self.assertIn(self.ann, names)
        self.assertIn(self.bob, names)
        self.assertTrue(names[self.bob]["name"])

    def test_my_accounts(self):
        self.assertEqual(self.ok("GET", "/me/accounts", who=self.bob), {"pays": [], "gets": []})
        self.refused(401, "GET", "/me/accounts", who=None)
        later = self.trip(starts_at="2028-03-01T08:00:00Z", title="Next year")
        self.join(later, self.ann)
        self.join(later, self.bob)
        self.cost(later, "Hut", 20, "beds", self.bob)
        self.settle(self.walk)
        self.set_time("2028-03-02T08:00:00Z")
        self.ok("POST", f"/trips/{later}/settle", {"pay_by": "2028-04-01"})
        mine = self.ok("GET", "/me/accounts", who=self.ann)
        self.assertEqual([p["trip_id"] for p in mine["pays"] + mine["gets"]], [self.walk, later])
        ann_later = [p for p in mine["pays"] if p["trip_id"] == later][0]
        self.assertEqual(ann_later["amount_pence"], 1000)
        self.assertEqual(ann_later["pay_by"], "2028-04-01")
        self.assertEqual(ann_later["to_name"], "Bob Ray")
        self.assertTrue(all("from_name" in g and "to_name" not in g for g in mine["gets"]))
        self.assertTrue(all("to_name" in g and "from_name" not in g for g in mine["pays"]))
        bob = self.ok("GET", "/me/accounts", who=self.bob)
        got = [g for g in bob["gets"] if g["trip_id"] == later][0]
        self.assertEqual(got["from_name"], "Ann Lee")
        self.ok("POST", f"/trips/{later}/settlement/paid", {"to": self.bob}, who=self.ann)
        self.assertEqual([g for g in self.ok("GET", "/me/accounts", who=self.bob)["gets"]
                          if g["trip_id"] == later], [])
        self.ok("POST", f"/trips/{self.walk}/reopen", {})
        after = self.ok("GET", "/me/accounts", who=self.ann)
        self.assertNotIn(self.walk, [p["trip_id"] for p in after["pays"] + after["gets"]])


if __name__ == "__main__":
    unittest.main()
