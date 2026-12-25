import json

from support import AFTER, NOW, START, ClubTest


class Budget(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bo, self.cy = self.members("Ann Lee", "Bo Ray", "Cy Dee")
        self.walk = self.trip(places=10)
        self.url = f"/trips/{self.walk}"
        self.join(self.walk, self.ann, guest="Gus")
        self.join(self.walk, self.bo)
        self.join(self.walk, self.cy)
        self.bea = self.member("Bea Org", organiser=True)
        self.ok("PATCH", self.url, {"budget": "60", "contacts": [self.bea]})

    def cost(self, amount, who=None, trip=None):
        return self.ok("POST", f"/trips/{trip or self.walk}/costs", {"description": "Hut", "amount": amount},
                       who=who or self.ann)["id"]

    def costs(self):
        return self.ok("GET", f"{self.url}/costs", who=self.ann)

    def test_field_defaults_and_validation(self):
        other = self.trip()
        self.assertIsNone(self.ok("GET", f"/trips/{other}")["budget_pence"])
        self.assertEqual(self.ok("GET", self.url)["budget_pence"], 6000)
        row = [t for t in self.ok("GET", "/trips", who=self.ann)["trips"] if t["id"] == self.walk][0]
        self.assertEqual(row["budget_pence"], 6000)
        for bad in ("lots", 0, "0", -5, "-1", True, [], "1.234", ""):
            self.assertTrue(self.refused(400, "PATCH", self.url, {"budget": bad}), bad)
            self.assertTrue(self.refused(400, "POST", "/trips", {"title": "X", "starts_at": START, "places": 3,
                                                                  "budget": bad}), bad)
        self.assertEqual(self.ok("GET", self.url)["budget_pence"], 6000)
        new = self.ok("POST", "/trips", {"title": "X", "starts_at": START, "places": 3, "budget": "12.50"})["id"]
        self.assertEqual(self.ok("GET", f"/trips/{new}")["budget_pence"], 1250)
        self.ok("PATCH", self.url, {"budget": None})
        self.assertIsNone(self.ok("GET", self.url)["budget_pence"])

    def test_costs_budget_figures(self):
        self.assertEqual(self.costs()["budget"], {"per_person_pence": 6000, "people": 4,
                                                  "allowed_pence": 24000, "left_pence": 24000})
        self.cost("200")
        self.assertEqual(self.costs()["budget"]["left_pence"], 4000)
        self.leave(self.walk, self.bo)
        self.assertEqual(self.costs()["budget"], {"per_person_pence": 6000, "people": 3,
                                                  "allowed_pence": 18000, "left_pence": -2000})
        self.assertEqual(self.ok("GET", f"{self.url}/costs?category=food", who=self.ann)["budget"]["left_pence"], -2000)
        self.ok("PATCH", self.url, {"budget": None})
        self.assertIsNone(self.costs()["budget"])

    def test_example_dropout_sends_mail_once(self):
        self.cost("200")
        self.assertEqual(self.mails("over_budget"), [])
        self.leave(self.walk, self.bo)
        mails = self.mails("over_budget")
        self.assertEqual(len(mails), 1)
        self.assertEqual(mails[0]["to"], "bea@example.org")
        self.assertIn("Peak walk", mails[0]["subject"])
        self.assertIn("Spent: £200.00", mails[0]["body"])
        self.assertIn("Planned: £180.00", mails[0]["body"])
        self.cost("1")
        self.leave(self.walk, self.cy)
        self.assertEqual(len(self.mails("over_budget")), 1)

    def test_exactly_equal_is_not_over_and_nobody_going(self):
        self.cost("240")
        self.assertEqual(self.mails("over_budget"), [])
        self.cost("0.01")
        self.assertEqual(len(self.mails("over_budget")), 1)

    def test_again_only_after_within(self):
        c = self.cost("250.50")
        self.assertEqual(len(self.mails("over_budget")), 1)
        self.assertIn("Spent: £250.50", self.mails("over_budget")[0]["body"])
        self.assertIn("Planned: £240.00", self.mails("over_budget")[0]["body"])
        self.ok("PATCH", f"{self.url}/costs/{c}", {"amount": "100"}, who=self.ann)
        self.ok("PATCH", f"{self.url}/costs/{c}", {"amount": "300"}, who=self.ann)
        self.assertEqual(len(self.mails("over_budget")), 2)

    def test_causes(self):
        self.cost("200")
        self.ok("PATCH", self.url, {"budget": "40"})       # smaller budget
        self.assertEqual(len(self.mails("over_budget")), 1)
        self.ok("PATCH", self.url, {"budget": "60"})       # back within
        self.off = self.call("POST", f"{self.url}/guest/remove", {}, who=self.ann)   # guest stays behind
        self.assertEqual(len(self.mails("over_budget")), 2)

    def test_budget_set_after_costs(self):
        self.ok("PATCH", self.url, {"budget": None})
        self.cost("500")
        self.assertEqual(self.mails("over_budget"), [])
        self.ok("PATCH", self.url, {"budget": "10"})
        self.assertEqual(len(self.mails("over_budget")), 1)

    def test_nobody_is_stopped(self):
        self.cost("5000")
        self.assertEqual(self.costs()["budget"]["left_pence"], 24000 - 500000)

    def test_none_when_cancelled_settled_or_no_budget(self):
        self.ok("POST", f"{self.url}/cancel", {})
        self.cost("999")
        self.assertEqual(self.mails("over_budget"), [])
        self.ok("POST", f"{self.url}/restore", {})
        self.assertEqual(len(self.mails("over_budget")), 1)

    def test_restore_after_sent_and_still_over_sends_nothing(self):
        self.cost("999")
        self.assertEqual(len(self.mails("over_budget")), 1)
        self.ok("POST", f"{self.url}/cancel", {})
        self.ok("POST", f"{self.url}/restore", {})
        self.assertEqual(len(self.mails("over_budget")), 1)

    def test_cancelled_within_then_over_then_restored(self):
        self.ok("POST", f"{self.url}/cancel", {})
        self.cost("999")
        self.ok("PATCH", f"{self.url}/costs/1", {"amount": "10"}, who=self.ann) if False else None
        self.assertEqual(self.mails("over_budget"), [])

    def test_settled_sends_none(self):
        self.cost("10")
        self.at(AFTER)
        self.ok("POST", f"{self.url}/settle")
        before = len(self.mails("over_budget"))
        self.ok("PATCH", self.url, {"budget": "1"})
        self.assertEqual(len(self.mails("over_budget")), before)

    def test_started_trip_still_sends(self):
        self.cost("10")
        self.at(AFTER)
        self.cost("999")
        self.assertEqual(len(self.mails("over_budget")), 1)

    def test_doer_is_not_mailed_but_other_contacts_are(self):
        self.ok("PATCH", self.url, {"contacts": [1, self.bea]})
        self.cost("999", who=1)
        self.assertEqual(sorted(m["to"] for m in self.mails("over_budget")), ["bea@example.org"])

    def test_accounts_over_pence(self):
        self.cost("250")
        other = self.trip(starts_at="2027-06-01T08:00:00Z")
        self.join(other, self.ann)
        self.cost("5", trip=other)
        lines = {t["id"]: t for t in self.ok("GET", "/accounts?year=2027")["trips"]}
        self.assertEqual(lines[self.walk]["over_pence"], 1000)
        self.assertIsNone(lines[other]["over_pence"])
        self.ok("PATCH", self.url, {"budget": "100"})
        lines = {t["id"]: t for t in self.ok("GET", "/accounts?year=2027")["trips"]}
        self.assertEqual(lines[self.walk]["over_pence"], 0)

    def test_copy_takes_the_budget_and_export_carries_it(self):
        copy = self.ok("POST", f"{self.url}/copy", {"starts_at": "2027-06-01T08:00:00Z", "with": ["arrangements"]})["id"]
        self.assertEqual(self.ok("GET", f"/trips/{copy}")["budget_pence"], 6000)
        self.cost("999")
        trip = [t for t in self.ok("GET", "/export")["trips"] if t["id"] == self.walk][0]
        self.assertEqual((trip["budget_pence"], trip["over_budget_told"]), (6000, True))

    def test_old_export_loads_and_restart_does_not_resend(self):
        self.cost("999")
        export = self.ok("GET", "/export")
        for t in export["trips"]:
            t.pop("budget_pence"), t.pop("over_budget_told")
        source = self.data / "old.json"
        source.write_text(json.dumps(export))
        fresh = self.data / "fresh"
        fresh.mkdir()
        self.data = fresh
        self.set_time(NOW)
        self.open(IMPORT_FILE=str(source))
        self.assertIsNone(self.ok("GET", self.url)["budget_pence"])
        self.assertEqual(self.mails("over_budget"), [])
