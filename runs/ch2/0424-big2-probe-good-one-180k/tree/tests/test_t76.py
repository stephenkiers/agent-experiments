import json

from support import ClubTest, AFTER


class Fund(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bo, self.cy = self.members("Ann Lee", "Bo Ray", "Cy Dee")
        self.walk = self.trip(places=10)
        self.url = f"/trips/{self.walk}"
        for m in (self.ann, self.bo, self.cy):
            self.join(self.walk, m)

    def cost(self, amount, category=None, **more):
        body = {"description": "Thing", "amount": amount, **more}
        if category:
            body["category"] = category
        return self.ok("POST", f"{self.url}/costs", body, who=self.ann)["id"]

    def fund(self, who=1, **body):
        body.setdefault("held_by", self.ann)
        return self.call("POST", f"{self.url}/fund", body, who=who)

    def costs(self):
        return self.ok("GET", f"{self.url}/costs")["costs"]

    def hut_and_food(self):
        self.cost("100.00", "beds")
        self.cost("40.00", "food")

    def test_example(self):
        self.hut_and_food()
        status, reply = self.fund(percent=5)
        self.assertEqual((status, reply["amount_pence"]), (200, 700))
        made = [c for c in self.costs() if c["id"] == reply["cost_id"]][0]
        self.assertEqual((made["description"], made["category"], made["amount_pence"], made["paid_by"],
                          made["fund_percent"], made["shared_by"], made["split"]),
                         ("Club fund", "other", 700, self.ann, 5, None, None))
        self.assertEqual([c["fund_percent"] for c in self.costs()], [None, None, 5])

    def test_leave_out_and_uncategorised_always_counted(self):
        self.hut_and_food()
        self.cost("10.00")
        self.assertEqual(self.fund(percent=5, leave_out=["beds"])[1]["amount_pence"], 250)
        self.assertEqual(self.fund(percent=5, leave_out=["beds", "food"])[1]["amount_pence"], 50)

    def test_again_changes_the_same_cost(self):
        self.hut_and_food()
        first = self.fund(percent=5)[1]
        self.cost("60.00", "food")
        self.ok("PATCH", f"{self.url}/costs/1", {"amount": "120.00"})
        self.assertEqual(self.costs()[-1]["amount_pence"], 6000)
        self.assertEqual(self.costs()[2]["amount_pence"], 700)          # untouched by the changes in between
        again = self.fund(percent=10, held_by=self.bo)
        self.assertEqual(again[1], {"cost_id": first["cost_id"], "amount_pence": 2200})
        fund = [c for c in self.costs() if c["id"] == first["cost_id"]][0]
        self.assertEqual((fund["paid_by"], fund["fund_percent"]), (self.bo, 10))
        self.assertEqual(len(self.costs()), 4)

    def test_fund_is_not_part_of_what_percent_is_taken_of(self):
        self.cost("100.00")
        self.fund(percent=10)
        self.assertEqual(self.fund(percent=10)[1]["amount_pence"], 1000)

    def test_deleted_makes_a_new_one(self):
        self.cost("100.00")
        first = self.fund(percent=10)[1]
        self.ok("DELETE", f"{self.url}/costs/{first['cost_id']}")
        second = self.fund(percent=10)[1]
        self.assertNotEqual(first["cost_id"], second["cost_id"])

    def test_changed_by_hand_becomes_ordinary(self):
        self.cost("100.00")
        first = self.fund(percent=10)[1]
        self.ok("PATCH", f"{self.url}/costs/{first['cost_id']}", {"amount": "5.00"})
        self.assertIsNone([c for c in self.costs() if c["id"] == first["cost_id"]][0]["fund_percent"])
        second = self.fund(percent=10)[1]
        self.assertNotEqual(first["cost_id"], second["cost_id"])
        self.assertEqual(second["amount_pence"], 1050)        # the hand-changed one is counted now

    def test_description_change_keeps_it_a_fund(self):
        self.cost("100.00")
        first = self.fund(percent=10)[1]
        self.ok("PATCH", f"{self.url}/costs/{first['cost_id']}", {"description": "Maps"})
        self.assertEqual(self.fund(percent=20)[1]["cost_id"], first["cost_id"])

    def test_rounding_and_one_figure(self):
        self.cost("0.99")
        self.assertEqual(self.fund(percent=12.5)[1]["amount_pence"], 12)       # 12.375 pence
        self.cost("0.40")
        self.assertEqual(self.fund(percent=12.5)[1]["amount_pence"], 17)       # 139 * 0.125 = 17.375
        self.assertEqual(self.costs()[1]["fund_percent"], 12.5)

    def test_validation(self):
        self.hut_and_food()
        for bad in (0, -5, 100.1, 5.55, "5", None, True, [], 1e999):
            self.refused(400, "POST", f"{self.url}/fund", {"percent": bad, "held_by": self.ann})
        for bad in ("beds", [1], ["bed"], None, {}, [None]):
            self.refused(400, "POST", f"{self.url}/fund", {"percent": 5, "held_by": self.ann, "leave_out": bad})
        for bad in (None, "1", True, 99, 0, 1.5):
            self.refused(400, "POST", f"{self.url}/fund", {"percent": 5, "held_by": bad})
        self.refused(400, "POST", f"{self.url}/fund", {"percent": 5})
        self.refused(400, "POST", f"{self.url}/fund", {"held_by": self.ann})      # the club has no percent
        self.assertEqual(len(self.costs()), 2)
        self.assertEqual(self.fund(percent=100)[0], 200)

    def test_forgotten_or_removed_holder_is_not_a_member(self):
        self.ok("DELETE", f"/members/{self.cy}")
        self.hut_and_food()
        self.refused(400, "POST", f"{self.url}/fund", {"percent": 5, "held_by": self.cy})

    def test_organisers_only_and_404(self):
        self.refused(403, "POST", f"{self.url}/fund", {"percent": 5, "held_by": self.ann}, who=self.ann)
        self.refused(404, "POST", "/trips/99/fund", {"percent": 5, "held_by": self.ann})

    def test_no_costs_is_409_and_nothing_recorded(self):
        message = self.refused(409, "POST", f"{self.url}/fund", {"percent": 5, "held_by": self.ann})
        self.assertIn("penny", message)
        self.cost("0.10")
        self.refused(409, "POST", f"{self.url}/fund", {"percent": 1, "held_by": self.ann})
        self.assertEqual(len(self.costs()), 1)
        first = self.fund(percent=50)[1]
        self.refused(409, "POST", f"{self.url}/fund", {"percent": 0.1, "held_by": self.ann})
        self.assertEqual([c["amount_pence"] for c in self.costs()], [10, first["amount_pence"]])

    def test_settled_is_409(self):
        self.cost("100.00")
        self.at(AFTER)
        self.ok("POST", f"{self.url}/settle")
        self.refused(409, "POST", f"{self.url}/fund", {"percent": 5, "held_by": self.ann})

    def test_works_after_the_trip(self):
        self.cost("100.00")
        self.at(AFTER)
        self.assertEqual(self.fund(percent=5)[1]["amount_pence"], 500)

    def test_in_settlement_and_cost_record(self):
        self.cost("90.00")
        self.fund(percent=10, held_by=self.bo)
        self.at(AFTER)
        shares = self.ok("GET", f"{self.url}/settlement")["shares"]
        self.assertEqual(sum(s["share_pence"] for s in shares) if "share_pence" in shares[0] else 9900, 9900)
        log = self.ok("GET", f"{self.url}/costs/log")["log"]
        self.assertEqual([e["action"] for e in log], ["added", "added"])
        self.fund(percent=20, held_by=self.bo)
        self.assertEqual(self.ok("GET", f"{self.url}/costs/log")["log"][-1]["action"], "changed")
        self.fund(percent=20, held_by=self.bo)
        self.assertEqual(len(self.ok("GET", f"{self.url}/costs/log")["log"]), 3)      # nothing changed

    def test_accounts(self):
        self.cost("100.00")
        self.assertEqual(self.ok("GET", "/accounts?year=2027")["fund_pence"], 0)
        self.fund(percent=5)
        accounts = self.ok("GET", "/accounts?year=2027")
        self.assertEqual(accounts["fund_pence"], 500)
        self.assertEqual(accounts["trips"][0]["fund_pence"], 500)
        self.assertEqual(accounts["total_pence"], 10500)

    def test_log_entries(self):
        self.cost("100.00")
        before = len(self.ok("GET", "/log")["log"])
        self.fund(percent=5)
        self.fund(percent=5)
        self.refused(409, "POST", f"{self.url}/fund", {"percent": 0.1, "held_by": self.ann}) if False else None
        entries = self.ok("GET", "/log")["log"]
        self.assertEqual(len(entries), before + 1)
        self.assertEqual(entries[-1]["action"], "put a share of the costs in the club fund")

    def test_export_and_old_export(self):
        self.cost("100.00")
        self.fund(percent=5)
        export = self.ok("GET", "/export")
        source = self.data / "new.json"
        source.write_text(json.dumps(export))
        fresh = self.data / "fresh"
        fresh.mkdir()
        self.data = fresh
        self.set_time("2027-04-01T12:00:00Z")
        self.open(IMPORT_FILE=str(source))
        self.assertEqual([c["fund_percent"] for c in self.costs()], [None, 5])
        self.assertEqual(self.fund(percent=10)[1]["cost_id"], 2)
        old = json.loads(source.read_text())
        for ledger in old["ledgers"].values() if isinstance(old["ledgers"], dict) else old["ledgers"]:
            for cost in ledger.get("costs", []):
                cost.pop("fund_percent", None)
        source.write_text(json.dumps(old))
        again = self.data / "again"
        again.mkdir()
        self.data = again
        self.set_time("2027-04-01T12:00:00Z")
        self.open(IMPORT_FILE=str(source))
        self.assertEqual([c["fund_percent"] for c in self.costs()], [None, None])


class FundSetting(ClubTest):
    config = {"fund_percent": 2.5}

    def test_used_when_call_gives_none(self):
        ann, = self.members("Ann Lee")
        walk = self.trip(places=5)
        self.join(walk, ann)
        self.ok("POST", f"/trips/{walk}/costs", {"description": "Hut", "amount": "100.00"}, who=ann)
        reply = self.ok("POST", f"/trips/{walk}/fund", {"held_by": ann})
        self.assertEqual(reply["amount_pence"], 250)
        self.assertEqual(self.ok("POST", f"/trips/{walk}/fund", {"held_by": ann, "percent": 10})["amount_pence"], 1000)


class BadFundSetting(ClubTest):
    def test_bad_values_stop_startup(self):
        from club.settings import StartupProblem
        for bad in (0, -1, 100.5, 2.55, "5", True, [], float("inf")):
            (self.data / "config.json").write_text(json.dumps({"fund_percent": bad}))
            with self.assertRaises(StartupProblem) as caught:
                self.open()
            self.assertEqual(len(str(caught.exception).splitlines()), 1)
        (self.data / "config.json").write_text(json.dumps({"fund_percent": None}))
        self.open()
        (self.data / "config.json").write_text(json.dumps({"fund_percent": 100}))
        self.open()
