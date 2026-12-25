"""Deposits: the trip's deposit, recording who paid and who holds it, and the settlement."""

import json
import unittest

from support import AFTER, START, ClubTest


class DepositTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cy, self.dee = self.members("Ann Lee", "Bob Ray", "Cy Poe", "Dee Fox")
        self.walk = self.trip(places=3)
        self.ok("PATCH", f"/trips/{self.walk}", {"deposit": "10.00"})
        self.join(self.walk, self.ann)
        self.join(self.walk, self.bob, guest="Gus")
        self.join(self.walk, self.cy)
        self.join(self.walk, self.dee)  # waiting
        self.url = f"/trips/{self.walk}/deposits"

    def pay(self, member, held_by=1, who=1, **extra):
        return self.call("POST", self.url, {"member_id": member, "held_by": held_by, **extra}, who=who)

    def balances(self, who=1):
        return {s["member_id"]: s["paid_pence"] for s in self.ok("GET", f"/trips/{self.walk}/settlement", who=who)["shares"]}

    def test_trip_deposit_field(self):
        self.assertEqual(self.ok("GET", f"/trips/{self.walk}")["deposit_pence"], 1000)
        other = self.trip()
        self.assertIsNone(self.ok("GET", f"/trips/{other}", who=self.ann)["deposit_pence"])
        listed = {t["id"]: t["deposit_pence"] for t in self.ok("GET", "/trips")["trips"]}
        self.assertEqual(listed, {self.walk: 1000, other: None})
        made = self.ok("POST", "/trips", {"title": "T", "starts_at": START, "places": 4, "deposit": "£7,5"})["id"]
        self.assertEqual(self.ok("GET", f"/trips/{made}")["deposit_pence"], 750)
        self.ok("PATCH", f"/trips/{made}", {"title": "U"})
        self.assertEqual(self.ok("GET", f"/trips/{made}")["deposit_pence"], 750)
        self.ok("PATCH", f"/trips/{made}", {"deposit": None})
        self.assertIsNone(self.ok("GET", f"/trips/{made}")["deposit_pence"])

    def test_bad_trip_deposit(self):
        for bad in [0, "0.00", "-1", "abc", "1.005", True, [], {}]:
            with self.subTest(bad=bad):
                self.refused(400, "PATCH", f"/trips/{self.walk}", {"deposit": bad})
                self.refused(400, "POST", "/trips", {"title": "T", "starts_at": START, "places": 4, "deposit": bad})
        self.assertEqual(self.ok("GET", f"/trips/{self.walk}")["deposit_pence"], 1000)

    def test_record_amounts(self):
        self.assertEqual(self.pay(self.ann), (200, {"amount_pence": 1000}))
        self.assertEqual(self.pay(self.bob, self.ann), (200, {"amount_pence": 2000}))
        self.assertEqual(self.pay(self.cy, self.cy, amount="3.50"), (200, {"amount_pence": 350}))
        self.assertEqual(self.pay(self.dee, self.ann), (200, {"amount_pence": 1000}))  # waiting counts
        self.assertEqual(self.pay(self.ann, self.bob), (200, {"amount_pence": 1000}))  # replaces
        shown = self.ok("GET", self.url)["deposits"]
        self.assertEqual([(d["member_id"], d["paid_pence"], d["held_by"]) for d in shown],
                         [(self.ann, 1000, self.bob), (self.bob, 2000, self.ann), (self.cy, 350, self.cy),
                          (self.dee, 1000, self.ann)])

    def test_refusals(self):
        self.assertEqual(self.pay(self.ann, who=self.ann)[0], 403)
        self.assertEqual(self.pay(self.ann, who=None)[0], 401)
        self.assertEqual(self.pay(self.ann, held_by=self.ann, who=self.bob)[0], 403)
        self.refused(409, "POST", self.url, {"member_id": 1, "held_by": 1})  # not booked
        for body in [{}, {"held_by": 1}, {"member_id": self.ann}, {"member_id": 99, "held_by": 1},
                     {"member_id": self.ann, "held_by": 99}, {"member_id": "1", "held_by": 1},
                     {"member_id": True, "held_by": 1}, {"member_id": self.ann, "held_by": None}]:
            with self.subTest(body=body):
                self.assertEqual(self.call("POST", self.url, body)[0], 400)
        for amount in [0, "0", "-3", "x", "1.234", True, []]:
            with self.subTest(amount=amount):
                self.assertEqual(self.pay(self.ann, amount=amount)[0], 400)
        bare = self.trip()
        self.join(bare, self.ann)
        self.refused(409, "POST", f"/trips/{bare}/deposits", {"member_id": self.ann, "held_by": 1})
        self.assertEqual(self.call("POST", f"/trips/{bare}/deposits",
                                   {"member_id": self.ann, "held_by": 1, "amount": "5"})[1], {"amount_pence": 500})
        self.assertEqual(self.call("GET", "/trips/99/deposits")[0], 404)
        self.assertEqual(self.ok("GET", self.url)["deposits"][0]["paid_pence"], 0)

    def test_delete(self):
        self.refused(404, "DELETE", f"{self.url}/{self.ann}")
        self.pay(self.ann)
        self.refused(403, "DELETE", f"{self.url}/{self.ann}", who=self.ann)
        self.ok("DELETE", f"{self.url}/{self.ann}")
        self.refused(404, "DELETE", f"{self.url}/{self.ann}")

    def test_listing(self):
        self.pay(self.ann)
        self.leave(self.walk, self.bob)
        self.pay(self.dee, self.cy, amount="2")
        shown = self.ok("GET", self.url)["deposits"]
        self.assertEqual([(d["member_id"], d["name"], d["due_pence"], d["paid_pence"], d["held_by"]) for d in shown],
                         [(self.ann, "Ann Lee", 1000, 1000, 1), (self.cy, "Cy Poe", 1000, 0, None),
                          (self.dee, "Dee Fox", 1000, 200, self.cy)])  # Dee took Bob's place
        self.assertEqual(self.ok("GET", self.url, who=self.ann), {"due_pence": 1000, "paid_pence": 1000, "late": False, "deposit_by": None})
        self.assertEqual(self.ok("GET", self.url, who=self.cy), {"due_pence": 1000, "paid_pence": 0, "late": False, "deposit_by": None})
        self.assertEqual(self.ok("GET", self.url, who=self.dee), {"due_pence": 1000, "paid_pence": 200, "late": False, "deposit_by": None})
        self.refused(403, "GET", self.url, who=self.bob)
        self.assertEqual([d["due_pence"] for d in self.ok("GET", self.url)["deposits"]][:1], [1000])

    def test_guest_doubles_due_and_record_stays_when_leaving(self):
        self.assertEqual(self.ok("GET", self.url)["deposits"][1]["due_pence"], 2000)
        self.pay(self.bob)
        self.leave(self.walk, self.bob)
        self.assertEqual(self.ok("GET", self.url, who=self.bob), {"due_pence": 0, "paid_pence": 2000, "late": False, "deposit_by": None})
        self.pay(self.bob, amount="1")  # but no new one for someone who left
        self.assertEqual(self.pay(self.bob)[0], 409)

    def test_trip_deposit_change_leaves_records(self):
        self.pay(self.ann)
        self.ok("PATCH", f"/trips/{self.walk}", {"deposit": "20"})
        self.assertEqual(self.ok("GET", self.url, who=self.ann), {"due_pence": 2000, "paid_pence": 1000, "late": False, "deposit_by": None})
        self.ok("PATCH", f"/trips/{self.walk}", {"deposit": None})
        self.assertEqual(self.ok("GET", self.url, who=self.ann), {"due_pence": 0, "paid_pence": 1000, "late": False, "deposit_by": None})

    def test_settlement(self):
        self.at(AFTER)
        self.ok("POST", f"/trips/{self.walk}/costs", {"description": "Hut", "amount": "40.00"}, who=self.ann)
        before = self.ok("GET", f"/trips/{self.walk}/settlement")
        self.pay(self.ann, self.bob)            # Ann's 10 goes to Bob
        self.pay(self.bob, self.bob)            # held by the payer: nothing changes
        self.pay(self.cy, self.ann, amount="4")
        after = self.ok("GET", f"/trips/{self.walk}/settlement")
        self.assertEqual(after["total_pence"], before["total_pence"])
        paid = {s["member_id"]: s["paid_pence"] for s in after["shares"]}
        self.assertEqual(paid, {self.ann: 4000 + 1000 - 400, self.bob: -1000, self.cy: 400})
        self.assertEqual({s["member_id"]: s["owes_pence"] for s in after["shares"] if s["owes_pence"]},
                         {s["member_id"]: s["owes_pence"] for s in before["shares"]})
        self.assertEqual(sum(s["balance_pence"] for s in after["shares"]), 0)
        # someone who left keeps their deposit and may see their own part
        self.ok("POST", f"/trips/{self.walk}/settle")
        self.refused(409, "POST", self.url, {"member_id": self.ann, "held_by": 1})
        self.refused(409, "DELETE", f"{self.url}/{self.ann}")
        self.ok("POST", f"/trips/{self.walk}/reopen")
        self.ok("DELETE", f"{self.url}/{self.cy}")

    def test_leaver_sees_own_settlement(self):
        self.pay(self.dee, self.ann)
        self.at(AFTER)
        mine = self.ok("GET", f"/trips/{self.walk}/settlement", who=self.dee)
        self.assertEqual([(s["member_id"], s["paid_pence"]) for s in mine["shares"]], [(self.dee, 1000)])
        holder = self.ok("GET", f"/trips/{self.walk}/settlement", who=self.ann)
        self.assertEqual(holder["shares"][0]["paid_pence"], -1000)

    def test_copy_keeps_the_trip_deposit_only(self):
        self.pay(self.ann)
        later = self.ok("POST", f"/trips/{self.walk}/copy", {"starts_at": "2027-06-01T08:00:00Z", "with": ["arrangements"]})["id"]
        self.assertEqual(self.ok("GET", f"/trips/{later}")["deposit_pence"], 1000)
        self.assertEqual(self.ok("GET", f"/trips/{later}/deposits")["deposits"], [])

    def test_export_and_old_export(self):
        self.pay(self.ann, self.bob)
        data = self.ok("GET", "/export")
        self.assertEqual(data["ledgers"][str(self.walk)]["deposits"],
                         {str(self.ann): {"amount_pence": 1000, "held_by": self.bob}})
        self.assertEqual([t["deposit_pence"] for t in data["trips"]], [1000])
        for number, expected in enumerate([(1000, 1000), (None, 0)]):
            if number:  # an export made before deposits existed
                for trip in data["trips"]:
                    del trip["deposit_pence"]
                for ledger in data["ledgers"].values():
                    del ledger["deposits"]
            source = self.data / f"export{number}.json"
            source.write_text(json.dumps(data))
            fresh = self.data / f"fresh{number}"
            fresh.mkdir()
            (fresh / "now.txt").write_text("2027-04-01T12:00:00Z")
            self.open(DATA_DIR=str(fresh), IMPORT_FILE=str(source))
            self.assertEqual(self.ok("GET", f"/trips/{self.walk}")["deposit_pence"], expected[0])
            self.assertEqual(self.ok("GET", self.url, who=self.ann)["paid_pence"], expected[1])


if __name__ == "__main__":
    unittest.main()
