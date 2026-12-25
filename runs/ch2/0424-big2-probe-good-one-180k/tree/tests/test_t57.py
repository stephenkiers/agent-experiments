from support import AFTER, ClubTest


class Accounts(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bo, self.cy = self.members("Ann Lee", "Bo Ray", "Cy Dee")
        self.walk = self.trip(places=10)
        self.url = f"/trips/{self.walk}"
        for m in (self.ann, self.bo, self.cy):
            self.join(self.walk, m)

    def cost(self, trip=None, amount="9", who=None, **more):
        return self.ok("POST", f"/trips/{trip or self.walk}/costs",
                       {"description": "Hut", "amount": amount, **more}, who=who or self.ann)["id"]

    def settle(self, trip=None):
        self.ok("POST", f"/trips/{trip or self.walk}/settle")

    def accounts(self, query="", who=1):
        return self.ok("GET", "/accounts" + query, who=who)

    def test_only_organisers_and_year_checks(self):
        self.refused(403, "GET", "/accounts", who=self.ann)
        for year in ("?year=27", "?year=20277", "?year=abcd", "?year=", "?year=-202"):
            self.assertTrue(self.refused(400, "GET", "/accounts" + year))
        self.refused(403, "GET", "/accounts?year=abc", who=self.ann)

    def test_empty_year_and_default_year(self):
        empty = self.accounts("?year=2026")
        self.assertEqual(empty, {"year": 2026, "trips": [], "total_pence": 0, "fund_pence": 0, "category_totals_pence": {},
                                 "unpaid_pence": 0, "members": []})
        self.cost()
        self.assertEqual(self.accounts()["year"], 2027)        # the clock says April 2027
        self.assertEqual(self.accounts()["trips"], self.accounts("?year=2027")["trips"])
        self.assertEqual(len(self.accounts("?year=2027")["trips"]), 1)

    def test_trip_lines_and_totals(self):
        self.cost(category="food")
        self.cost(amount="3.50", category="travel")
        self.cost(amount="1")
        out = self.accounts("?year=2027")
        line = out["trips"][0]
        self.assertEqual(line["id"], self.walk)
        self.assertEqual((line["title"], line["date"], line["cancelled"]), ("Peak walk", "2027-05-01", False))
        self.assertEqual(line["total_pence"], 1350)
        self.assertEqual(line["category_totals_pence"], {"food": 900, "travel": 350, "uncategorised": 100})
        self.assertEqual((line["people"], line["per_person_pence"]), (3, 450))
        self.assertEqual((line["settled"], line["unpaid_pence"]), (False, None))
        self.assertEqual(out["total_pence"], 1350)
        self.assertEqual(out["category_totals_pence"], line["category_totals_pence"])
        self.assertEqual(out["unpaid_pence"], 0)
        self.assertEqual(out["members"], [])

    def test_trips_without_costs_other_years_and_order(self):
        quiet = self.trip(places=4, title="Quiet")
        later = self.trip(places=4, title="Later", starts_at="2027-06-01T08:00:00Z")
        earlier = self.trip(places=4, title="Earlier", starts_at="2027-04-10T08:00:00Z")
        next_year = self.trip(places=4, title="Next", starts_at="2028-01-10T08:00:00Z")
        for t in (later, earlier, next_year):
            self.cost(trip=t, who=1)
        titles = [t["title"] for t in self.accounts("?year=2027")["trips"]]
        self.assertEqual(titles, ["Earlier", "Later"])
        self.assertEqual([t["title"] for t in self.accounts("?year=2028")["trips"]], ["Next"])
        self.assertNotIn(quiet, [t["id"] for t in self.accounts("?year=2027")["trips"]])

    def test_date_is_in_the_club_zone(self):
        night = self.trip(places=4, title="Night", starts_at="2027-12-31T23:30:00Z")
        self.cost(trip=night, who=1)
        self.assertEqual(self.accounts("?year=2027")["trips"][-1]["date"], "2027-12-31")
        self.assertEqual(self.accounts("?year=2028")["trips"], [])
        (self.data / "config.json").write_text('{"timezone": "Pacific/Auckland"}')
        self.open()
        self.assertEqual(self.accounts("?year=2028")["trips"][0]["date"], "2028-01-01")
        self.assertNotIn("Night", [t["title"] for t in self.accounts("?year=2027")["trips"]])
        self.refused(403, "GET", "/accounts?year=2028", who=self.ann)

    def test_nobody_going_and_cancelled(self):
        empty = self.trip(places=4, title="Empty", starts_at="2027-06-01T08:00:00Z")
        self.cost(trip=empty, who=1)
        line = [t for t in self.accounts()["trips"] if t["id"] == empty][0]
        self.assertEqual((line["people"], line["per_person_pence"]), (0, None))
        self.cost(amount="7")
        self.ok("POST", f"{self.url}/cancel", {})
        line = [t for t in self.accounts()["trips"] if t["id"] == self.walk][0]
        self.assertTrue(line["cancelled"])
        self.assertEqual(line["total_pence"], 700)

    def test_per_person_rounds_half_down(self):
        self.cost(amount="0.05")                  # 5p over 3 people: 1.67p
        self.assertEqual(self.accounts()["trips"][0]["per_person_pence"], 2)
        self.cost(amount="0.01")                  # 6p over 3
        self.assertEqual(self.accounts()["trips"][0]["per_person_pence"], 2)

    def test_guests_count_as_people(self):
        other = self.trip(places=10, title="Guests", starts_at="2027-06-01T08:00:00Z")
        self.join(other, self.ann, guest="Gus")
        self.join(other, self.bo)
        self.cost(trip=other, amount="9", who=self.ann)
        line = [t for t in self.accounts()["trips"] if t["id"] == other][0]
        self.assertEqual((line["people"], line["per_person_pence"]), (3, 300))

    def test_settled_unpaid_members_and_paid(self):
        self.cost()
        self.at(AFTER)
        self.settle()
        out = self.accounts("?year=2027")
        self.assertEqual(out["trips"][0]["settled"], True)
        self.assertEqual(out["trips"][0]["unpaid_pence"], 600)
        self.assertEqual(out["unpaid_pence"], 600)
        self.assertEqual(out["members"], [
            {"member_id": self.ann, "name": "Ann Lee", "to_pay_pence": 0, "to_get_pence": 600},
            {"member_id": self.bo, "name": "Bo Ray", "to_pay_pence": 300, "to_get_pence": 0},
            {"member_id": self.cy, "name": "Cy Dee", "to_pay_pence": 300, "to_get_pence": 0}])
        self.ok("POST", f"{self.url}/settlement/paid", {"to": self.ann}, who=self.bo)
        out = self.accounts("?year=2027")
        self.assertEqual(out["unpaid_pence"], 300)
        self.assertEqual([m["member_id"] for m in out["members"]], [self.ann, self.cy])
        self.assertEqual(out["members"][0]["to_get_pence"], 300)
        self.ok("POST", f"{self.url}/settlement/paid", {"to": self.ann}, who=self.cy)
        out = self.accounts("?year=2027")
        self.assertEqual((out["unpaid_pence"], out["members"]), (0, []))
        self.assertEqual(out["trips"][0]["unpaid_pence"], 0)

    def test_unsettled_trip_adds_nothing_and_reopen(self):
        self.cost()
        other = self.trip(places=10, title="Other", starts_at="2027-04-20T08:00:00Z")
        self.join(other, self.ann)
        self.join(other, self.bo)
        self.cost(trip=other, amount="4", who=self.ann)
        self.at(AFTER)
        self.settle(other)
        self.assertEqual(self.accounts()["unpaid_pence"], 200)
        self.assertEqual(self.ok("GET", "/me/accounts", who=self.bo)["pays"][0]["trip_id"], other)
        self.settle()
        self.assertEqual(self.accounts()["unpaid_pence"], 800)
        self.ok("POST", f"{self.url}/reopen", {})
        self.assertEqual(self.accounts()["unpaid_pence"], 200)
        self.assertEqual([p["trip_id"] for p in self.ok("GET", "/me/accounts", who=self.bo)["pays"]], [other])

    def test_former_member_listed(self):
        self.cost()
        self.at(AFTER)
        self.settle()
        self.ok("DELETE", f"/members/{self.cy}")
        self.assertIn(self.cy, [m["member_id"] for m in self.accounts()["members"]])

    def test_me_accounts(self):
        self.assertEqual(self.ok("GET", "/me/accounts", who=self.bo), {"pays": [], "gets": []})
        self.cost()
        self.assertEqual(self.ok("GET", "/me/accounts", who=self.bo), {"pays": [], "gets": []})   # not settled
        self.at(AFTER)
        self.ok("POST", f"{self.url}/settle", {"pay_by": "2027-06-01"})
        mine = self.ok("GET", "/me/accounts", who=self.bo)
        self.assertEqual(mine["gets"], [])
        self.assertEqual(mine["pays"], [{"trip_id": self.walk, "title": "Peak walk", "amount_pence": 300,
                                         "pay_by": "2027-06-01", "to_name": "Ann L."}])
        got = self.ok("GET", "/me/accounts", who=self.ann)
        self.assertEqual(got["pays"], [])
        self.assertEqual([(g["from_name"], g["amount_pence"]) for g in got["gets"]],
                         [("Bo R.", 300), ("Cy D.", 300)])
        self.assertEqual(got["gets"][0]["pay_by"], "2027-06-01")
        self.ok("POST", f"{self.url}/settlement/paid", {"to": self.ann}, who=self.bo)
        self.assertEqual(self.ok("GET", "/me/accounts", who=self.bo)["pays"], [])
        self.assertEqual(len(self.ok("GET", "/me/accounts", who=self.ann)["gets"]), 1)

    def test_me_accounts_every_year_in_trip_order_and_no_pay_by(self):
        old = self.trip(places=4, title="Old", starts_at="2027-04-05T08:00:00Z")
        self.join(old, self.ann)
        self.join(old, self.bo)
        self.cost(trip=old, amount="2", who=self.ann)
        self.cost()
        self.at(AFTER)
        self.settle(old)
        self.settle()
        pays = self.ok("GET", "/me/accounts", who=self.bo)["pays"]
        self.assertEqual([p["title"] for p in pays], ["Old", "Peak walk"])
        self.assertIsNone(pays[0]["pay_by"])

    def test_export_unchanged(self):
        self.cost()
        self.assertNotIn("accounts", self.ok("GET", "/export"))
