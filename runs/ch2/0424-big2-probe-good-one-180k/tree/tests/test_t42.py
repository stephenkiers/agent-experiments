import json

from support import ClubTest


class Deposits(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cy, self.dan = self.members("Ann Lee", "Bob Ray", "Cy Dee", "Dan Fox")
        self.walk = self.trip(places=3)
        self.url = f"/trips/{self.walk}"
        self.ok("PATCH", self.url, {"deposit": "10"})
        self.join(self.walk, self.ann)
        self.join(self.walk, self.bob, guest="Zed")
        self.join(self.walk, self.cy)   # waiting

    def put(self, member, held_by, who=1, **more):
        return self.call("POST", f"{self.url}/deposits", {"member_id": member, "held_by": held_by, **more}, who=who)

    def rows(self, who=1):
        return self.ok("GET", f"{self.url}/deposits", who=who)

    def test_trip_shows_deposit_and_validates(self):
        self.assertEqual(self.ok("GET", self.url)["deposit_pence"], 1000)
        self.assertEqual(self.ok("GET", "/trips")["trips"][0]["deposit_pence"], 1000)
        self.ok("PATCH", self.url, {"deposit": "12.50"})
        self.assertEqual(self.ok("GET", self.url)["deposit_pence"], 1250)
        self.ok("PATCH", self.url, {"deposit": None})
        self.assertIsNone(self.ok("GET", self.url)["deposit_pence"])
        for bad in ("0", 0, "abc", "1.234", True, [], "-3", "0.00"):
            self.refused(400, "PATCH", self.url, {"deposit": bad})
            self.refused(400, "POST", "/trips", {"title": "T", "starts_at": "2027-06-01T08:00:00Z", "places": 3,
                                                  "deposit": bad})
        made = self.ok("POST", "/trips", {"title": "T", "starts_at": "2027-06-01T08:00:00Z", "places": 3,
                                          "deposit": 5})["id"]
        self.assertEqual(self.ok("GET", f"/trips/{made}")["deposit_pence"], 500)
        self.assertIsNone(self.trip() and self.ok("GET", "/trips/3")["deposit_pence"])

    def test_copy_takes_the_deposit(self):
        copy = self.ok("POST", f"{self.url}/copy", {"starts_at": "2027-09-01T08:00:00Z", "with": ["arrangements"]})["id"]
        self.assertEqual(self.ok("GET", f"/trips/{copy}")["deposit_pence"], 1000)

    def test_recording_amounts(self):
        status, reply = self.put(self.ann, self.ann)
        self.assertEqual((status, reply), (200, {"amount_pence": 1000}))
        self.assertEqual(self.put(self.bob, self.ann)[1], {"amount_pence": 2000})   # a guest: twice
        self.assertEqual(self.put(self.cy, self.ann, amount="3.50")[1], {"amount_pence": 350})
        self.assertEqual(self.put(self.ann, self.bob, amount=4)[1], {"amount_pence": 400})   # replaced
        rows = self.rows()["deposits"]
        self.assertEqual(rows[0], {"member_id": self.ann, "name": "Ann Lee", "due_pence": 1000,
                                   "paid_pence": 400, "late": False, "held_by": self.bob})

    def test_refusals(self):
        self.assertEqual(self.put(self.ann, self.ann, who=self.ann)[0], 403)
        self.assertEqual(self.call("GET", f"{self.url}/deposits", who=self.dan)[0], 403)
        self.assertEqual(self.call("DELETE", f"{self.url}/deposits/{self.ann}", who=self.ann)[0], 403)
        self.assertEqual(self.call("POST", "/trips/99/deposits", {"member_id": 2, "held_by": 2})[0], 404)
        for body in ({}, {"member_id": self.ann}, {"held_by": self.ann}, {"member_id": 99, "held_by": self.ann},
                     {"member_id": self.ann, "held_by": 99}, {"member_id": "2", "held_by": 2},
                     {"member_id": True, "held_by": 2}, {"member_id": self.ann, "held_by": None}):
            status, reply = self.call("POST", f"{self.url}/deposits", body)
            self.assertEqual(status, 400, body)
            self.assertTrue(reply["message"])
        for amount in ("x", 0, "1.234", [1], True):
            self.assertEqual(self.put(self.ann, self.ann, amount=amount)[0], 400, amount)
        status, reply = self.put(self.dan, self.ann)
        self.assertEqual(status, 409)
        self.assertTrue(reply["message"])
        self.ok("PATCH", self.url, {"deposit": None})
        status, reply = self.put(self.ann, self.ann)
        self.assertEqual(status, 409)
        self.assertTrue(reply["message"])
        self.assertEqual(self.put(self.ann, self.ann, amount=5)[0], 200)
        self.assertEqual(self.rows()["deposits"][0]["paid_pence"], 500)

    def test_delete(self):
        self.refused(404, "DELETE", f"{self.url}/deposits/{self.ann}")
        self.put(self.ann, self.bob)
        self.ok("DELETE", f"{self.url}/deposits/{self.ann}")
        self.assertEqual(self.rows()["deposits"][0]["paid_pence"], 0)
        self.refused(404, "DELETE", f"{self.url}/deposits/{self.ann}")
        self.refused(404, "DELETE", "/trips/99/deposits/2")

    def test_listing_order_and_members_view(self):
        self.put(self.cy, self.ann)
        self.put(self.bob, self.ann)
        self.leave(self.walk, self.bob)   # bob out; cy moves up
        rows = self.rows()["deposits"]
        self.assertEqual([r["member_id"] for r in rows], [self.ann, self.cy, self.bob])
        self.assertEqual([r["due_pence"] for r in rows], [1000, 1000, 0])
        self.assertEqual([r["paid_pence"] for r in rows], [0, 1000, 2000])
        self.assertEqual([r["held_by"] for r in rows], [None, self.ann, self.ann])
        self.assertEqual(self.rows(self.ann), {"due_pence": 1000, "paid_pence": 0, "late": False, "deposit_by": None})
        self.assertEqual(self.rows(self.bob), {"due_pence": 0, "paid_pence": 2000, "late": False, "deposit_by": None})
        self.assertEqual(self.call("GET", f"{self.url}/deposits", who=self.dan)[0], 403)
        self.assertEqual(self.put(self.bob, self.ann)[0], 409)    # no longer booked

    def test_waiting_with_deposit_listed_after_going(self):
        self.leave(self.walk, self.ann)      # bob(2) + cy: both going now? places=3, bob has guest
        self.join(self.walk, self.dan)
        self.assertEqual([b["member_id"] for b in self.ok("GET", self.url)["waiting"]], [self.dan])
        self.put(self.dan, self.bob)
        rows = self.rows()["deposits"]
        self.assertEqual([r["member_id"] for r in rows], [self.bob, self.cy, self.dan])
        self.assertEqual(rows[2]["due_pence"], 0)
        self.assertEqual(rows[2]["paid_pence"], 1000)

    def settlement(self, who=1):
        return self.ok("GET", f"{self.url}/settlement", who=who)

    def test_settlement_counts_deposits_as_money_passed_on(self):
        self.ok("POST", f"{self.url}/costs", {"description": "Hut", "amount": 30}, who=self.ann)
        before = self.settlement()
        self.put(self.bob, self.ann, amount=10)
        after = self.settlement()
        self.assertEqual(after["total_pence"], before["total_pence"])
        by = {s["member_id"]: s for s in after["shares"]}
        base = {s["member_id"]: s for s in before["shares"]}
        self.assertEqual(by[self.bob]["paid_pence"], base[self.bob]["paid_pence"] + 1000 if self.bob in base else 1000)
        self.assertEqual(by[self.ann]["paid_pence"], base[self.ann]["paid_pence"] - 1000)
        self.assertEqual(by[self.bob]["owes_pence"], base[self.bob]["owes_pence"])
        self.assertEqual(sum(s["balance_pence"] for s in after["shares"]), 0)
        self.assertEqual(len(self.ok("GET", f"{self.url}/costs")["costs"]), 1)

    def test_holder_may_go_below_zero(self):
        self.put(self.ann, self.dan, amount=10)
        shares = {s["member_id"]: s for s in self.settlement()["shares"]}
        self.assertEqual(shares[self.dan]["paid_pence"], -1000)
        self.assertEqual(shares[self.ann]["paid_pence"], 1000)
        pay = self.settlement()["payments"]
        self.assertEqual([(p["from"], p["to"], p["amount_pence"]) for p in pay], [(self.dan, self.ann, 1000)])

    def test_own_holding_changes_nothing(self):
        self.ok("POST", f"{self.url}/costs", {"description": "Hut", "amount": 30}, who=self.ann)
        before = self.settlement()
        self.put(self.ann, self.ann)
        self.assertEqual(self.settlement(), before)

    def test_left_member_gets_money_back_and_sees_it(self):
        self.ok("POST", f"{self.url}/costs", {"description": "Hut", "amount": 30}, who=self.ann)
        self.put(self.cy, self.ann)
        self.leave(self.walk, self.cy)
        self.assertEqual(self.call("GET", f"{self.url}/costs", who=self.cy)[0], 403)
        seen = self.settlement(self.cy)
        self.assertEqual([s["member_id"] for s in seen["shares"]], [self.cy])
        self.assertEqual(seen["shares"][0]["paid_pence"], 1000)
        self.assertEqual([(p["from"], p["to"]) for p in seen["payments"]], [(self.bob, self.cy)])   # bob owes most
        self.assertEqual(self.call("GET", f"{self.url}/settlement", who=self.dan)[0], 403)

    def test_changing_the_trips_deposit_changes_nothing_recorded(self):
        self.put(self.ann, self.bob)
        self.ok("PATCH", self.url, {"deposit": 99})
        row = self.rows()["deposits"][0]
        self.assertEqual((row["paid_pence"], row["due_pence"]), (1000, 9900))

    def test_settled_accounts_refuse_changes(self):
        self.put(self.ann, self.bob)
        self.at("2027-05-02T00:00:00Z")
        self.ok("POST", f"{self.url}/settle", {})
        status, reply = self.put(self.ann, self.bob, amount=3)
        self.assertEqual(status, 409)
        self.assertTrue(reply["message"])
        self.assertEqual(self.call("POST", f"{self.url}/deposits", {"member_id": self.cy, "held_by": 1})[0], 409)
        self.refused(409, "DELETE", f"{self.url}/deposits/{self.ann}")
        self.assertEqual(self.rows()["deposits"][0]["paid_pence"], 1000)
        self.ok("POST", f"{self.url}/reopen")
        self.ok("DELETE", f"{self.url}/deposits/{self.ann}")

    def test_organiser_log(self):
        start = len(self.ok("GET", "/export")["log"])
        self.put(self.ann, self.bob)
        self.put(self.ann, self.bob)           # the same again: nothing changes
        self.put(self.dan, self.bob)           # refused: logged as refused (Change 79)
        self.ok("DELETE", f"{self.url}/deposits/{self.ann}")
        self.refused(404, "DELETE", f"{self.url}/deposits/{self.ann}")
        self.assertEqual(len(self.ok("GET", "/export")["log"]), start + 3)

    def test_export_and_old_export(self):
        self.put(self.ann, self.bob, amount=7)
        export = self.ok("GET", "/export")
        self.assertEqual(export["trips"][0]["deposit_pence"], 1000)
        self.assertEqual(export["ledgers"][str(self.walk)]["deposits"],
                         {str(self.ann): {"amount_pence": 700, "held_by": self.bob}})
        del export["trips"][0]["deposit_pence"]
        del export["ledgers"][str(self.walk)]["deposits"]
        (self.data / "old.json").write_text(json.dumps(export))
        (self.data / "state.json").unlink()
        self.open(IMPORT_FILE=str(self.data / "old.json"))
        self.assertIsNone(self.ok("GET", self.url)["deposit_pence"])
        self.assertEqual(self.rows()["deposits"][0]["paid_pence"], 0)
        self.put(self.ann, self.bob, amount=2)
        self.open()
        self.assertEqual(self.rows()["deposits"][0]["paid_pence"], 200)
