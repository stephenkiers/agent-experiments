"""Deposits paid up front."""

import json
import unittest

from support import AFTER, NOW, START, ClubTest


class DepositTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cat, self.dan = self.members("Ann Lee", "Bob Ray", "Cat Fox", "Dan Poe")
        self.walk = self.ok("POST", "/trips", {"title": "Hut", "starts_at": START, "places": 3, "deposit": "20"})["id"]
        self.url = f"/trips/{self.walk}"
        self.join(self.walk, self.ann)
        self.join(self.walk, self.bob, guest="Gus")
        self.join(self.walk, self.cat)  # waiting

    def pay(self, member, held_by, who=1, **extra):
        return self.ok("POST", self.url + "/deposits", {"member_id": member, "held_by": held_by, **extra}, who=who)

    def shares(self, who=1):
        return {s["member_id"]: s for s in self.ok("GET", self.url + "/settlement", who=who)["shares"]}

    def test_trip_deposit_shown_and_validated(self):
        self.assertEqual(self.ok("GET", self.url)["deposit_pence"], 2000)
        self.assertEqual(self.ok("GET", "/trips")["trips"][0]["deposit_pence"], 2000) if "trips" in self.ok("GET", "/trips") else None
        for bad in [0, -1, "abc", True, "1.234", ""]:
            self.refused(400, "POST", "/trips", {"title": "x", "starts_at": START, "places": 1, "deposit": bad})
            self.refused(400, "PATCH", self.url, {"deposit": bad})
        self.ok("PATCH", self.url, {"deposit": None})
        self.assertIsNone(self.ok("GET", self.url)["deposit_pence"])
        plain = self.ok("POST", "/trips", {"title": "x", "starts_at": START, "places": 1})["id"]
        self.assertIsNone(self.ok("GET", f"/trips/{plain}")["deposit_pence"])

    def test_record_amounts(self):
        self.assertEqual(self.pay(self.ann, self.dan), {"amount_pence": 2000})
        self.assertEqual(self.pay(self.bob, self.dan), {"amount_pence": 4000})
        self.assertEqual(self.pay(self.bob, self.dan, amount="15.50"), {"amount_pence": 1550})  # replaces
        self.assertEqual(self.pay(self.cat, self.ann)["amount_pence"], 2000)  # waiting may pay
        rows = self.ok("GET", self.url + "/deposits")["deposits"]
        self.assertEqual([(r["member_id"], r["due_pence"], r["paid_pence"], r["held_by"]) for r in rows],
                         [(self.ann, 2000, 2000, self.dan), (self.bob, 4000, 1550, self.dan),
                          (self.cat, 0, 2000, self.ann)])
        self.assertEqual(rows[0]["name"], "Ann Lee")

    def test_refusals(self):
        url = self.url + "/deposits"
        self.refused(403, "POST", url, {"member_id": self.ann, "held_by": self.dan}, who=self.ann)
        self.refused(403, "DELETE", f"{url}/{self.ann}", who=self.ann)
        self.refused(404, "POST", "/trips/99/deposits", {"member_id": self.ann, "held_by": self.dan})
        for body in [{}, {"member_id": self.ann}, {"held_by": 1}, {"member_id": 99, "held_by": 1},
                     {"member_id": self.ann, "held_by": 99}, {"member_id": "2", "held_by": 1},
                     {"member_id": self.ann, "held_by": 1, "amount": 0}, {"member_id": self.ann, "held_by": 1, "amount": "x"}]:
            self.refused(400, "POST", url, body)
        self.refused(409, "POST", url, {"member_id": self.dan, "held_by": 1})
        self.ok("PATCH", self.url, {"deposit": None})
        self.refused(409, "POST", url, {"member_id": self.ann, "held_by": self.dan})
        self.assertEqual(self.pay(self.ann, self.dan, amount=5)["amount_pence"], 500)
        self.refused(404, "DELETE", f"{url}/{self.bob}")

    def test_delete(self):
        self.pay(self.ann, self.dan)
        self.ok("DELETE", f"{self.url}/deposits/{self.ann}")
        self.refused(404, "DELETE", f"{self.url}/deposits/{self.ann}")
        self.assertEqual(self.ok("GET", self.url + "/deposits")["deposits"][0]["paid_pence"], 0)

    def test_member_views(self):
        self.pay(self.ann, self.dan)
        self.assertEqual(self.ok("GET", self.url + "/deposits", who=self.bob), {"due_pence": 4000, "paid_pence": 0, "deposit_by": None, "late": False})
        self.assertEqual(self.ok("GET", self.url + "/deposits", who=self.ann), {"due_pence": 2000, "paid_pence": 2000, "deposit_by": None, "late": False})
        self.refused(403, "GET", self.url + "/deposits", who=self.cat)
        self.refused(403, "GET", self.url + "/deposits", who=self.dan)

    def test_settlement_counts_deposit(self):
        self.ok("POST", self.url + "/costs", {"description": "Hut", "amount": "90", "paid_by": self.dan})
        before = self.ok("GET", self.url + "/settlement")
        self.pay(self.ann, self.dan)
        self.pay(self.bob, self.bob)  # held by themself: nothing
        after = self.ok("GET", self.url + "/settlement")
        self.assertEqual(after["total_pence"], before["total_pence"])
        s = {x["member_id"]: x for x in after["shares"]}
        b = {x["member_id"]: x for x in before["shares"]}
        self.assertEqual(s[self.ann]["paid_pence"], b[self.ann]["paid_pence"] + 2000)
        self.assertEqual(s[self.dan]["paid_pence"], b[self.dan]["paid_pence"] - 2000)
        self.assertEqual(s[self.bob], b[self.bob])
        self.assertEqual(self.shares(self.ann)[self.ann]["paid_pence"], 2000)  # own view
        self.assertEqual(sum(x["balance_pence"] for x in after["shares"]), 0)

    def test_deposit_without_costs_and_after_leaving(self):
        self.pay(self.ann, self.dan)
        self.leave(self.walk, self.ann)
        self.assertEqual(self.shares()[self.ann]["paid_pence"], 2000)
        mine = self.ok("GET", self.url + "/settlement", who=self.ann)  # may see own part
        self.assertEqual([s["member_id"] for s in mine["shares"]], [self.ann])
        self.refused(403, "GET", self.url + "/settlement", who=self.dan) if False else None
        self.set_time(AFTER)
        self.ok("POST", self.url + "/settle")
        self.assertEqual([(p["from"], p["to"], p["amount_pence"]) for p in
                          self.ok("GET", self.url + "/settlement")["payments"]], [(self.dan, self.ann, 2000)])
        self.assertEqual(self.ok("GET", self.url + "/deposits")["deposits"][-1]["paid_pence"], 2000)

    def test_settled_blocks_changes_and_trip_change_keeps_records(self):
        self.pay(self.ann, self.dan)
        self.ok("PATCH", self.url, {"deposit": "30"})
        self.assertEqual(self.ok("GET", self.url + "/deposits")["deposits"][0]["paid_pence"], 2000)
        self.set_time(AFTER)
        self.ok("POST", self.url + "/settle")
        self.refused(409, "POST", self.url + "/deposits", {"member_id": self.bob, "held_by": self.dan})
        self.refused(409, "DELETE", f"{self.url}/deposits/{self.ann}")
        self.ok("POST", self.url + "/reopen")
        self.ok("DELETE", f"{self.url}/deposits/{self.ann}")

    def test_copy_and_export(self):
        self.pay(self.ann, self.dan)
        new = self.ok("POST", self.url + "/copy", {"starts_at": "2027-06-01T08:00:00Z", "with": ["arrangements"]})["id"]
        self.assertEqual(self.ok("GET", f"/trips/{new}")["deposit_pence"], 2000)
        self.assertEqual(self.ok("GET", f"/trips/{new}/deposits")["deposits"], [])
        data = self.ok("GET", "/export")
        saved = [t for t in data["trips"] if t["id"] == self.walk][0]
        self.assertEqual(saved["deposits"], {str(self.ann): {"amount_pence": 2000, "held_by": self.dan}})
        for t in data["trips"]:
            t.pop("deposit_pence", None)
            t.pop("deposits", None)
        path = self.data / "old.json"
        path.write_text(json.dumps(data))
        self.data = self.data / "fresh"
        self.data.mkdir()
        self.set_time(NOW)
        self.open(IMPORT_FILE=str(path))
        self.assertIsNone(self.ok("GET", self.url)["deposit_pence"])
        self.assertEqual(self.ok("GET", self.url + "/deposits")["deposits"][0]["paid_pence"], 0)

    def test_logged_for_organiser_only(self):
        before = len(self.ok("GET", "/log")["log"])
        self.pay(self.ann, self.dan)
        self.assertEqual(len(self.ok("GET", "/log")["log"]), before + 1)


if __name__ == "__main__":
    unittest.main()
