"""Did the kit come back: returned, lost, what is out, the late mail, forgetting and the export."""

import json
import unittest

from club.settings import StartupProblem
from support import ClubTest, START

KIT = [{"name": "Helmet", "count": 3}, {"name": "ice axe", "count": 1}]
DURING = "2027-05-01T10:00:00Z"
LATE_DAY = "2027-05-04T22:30:00Z"   # a one day trip on 1 May; 3 days after it are over at midnight (BST) on 5 May
AFTER_LATE = "2027-05-04T23:30:00Z"


class KitBackTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cy = self.members("Ann Lee", "Bob Ray", "Cy Poe")
        self.walk = self.trip()
        self.ok("PATCH", f"/trips/{self.walk}", {"kit": KIT})
        self.join(self.walk, self.ann)
        self.join(self.walk, self.bob, guest="Gus")
        self.ok("POST", f"/trips/{self.walk}/kit/take", {"name": "helmet", "count": 1}, who=self.ann)
        self.ok("POST", f"/trips/{self.walk}/kit/take", {"name": "helmet", "count": 2}, who=self.bob)
        self.ok("POST", f"/trips/{self.walk}/kit/take", {"name": "ice axe", "count": 1}, who=self.bob)

    def back(self, name, count, member=None, who=1, walk=None):
        return self.call("POST", f"/trips/{walk or self.walk}/kit/returned",
                         {"member_id": member or self.bob, "name": name, "count": count}, who=who)

    def lose(self, name, count, price="12.50", member=None, paid_by="ann", who=1, **extra):
        return self.call("POST", f"/trips/{self.walk}/kit/lost",
                         {"member_id": member or self.bob, "name": name, "count": count, "price": price,
                          "paid_by": self.ann if paid_by == "ann" else paid_by, **extra}, who=who)

    def taken_by(self, who=1):
        return {(e["name"], t["member_id"]): t for e in self.ok("GET", f"/trips/{self.walk}/kit", who=who)["kit"]
                for t in e.get("taken_by", [])}

    # ----- returned --------------------------------------------------------------------------------

    def test_nothing_is_out_before_the_start_and_returning_waits_for_it(self):
        self.assertEqual(self.back("helmet", 1)[0], 409)
        self.assertEqual(self.lose("helmet", 1)[0], 409)
        entry = self.taken_by()[("Helmet", self.bob)]
        self.assertEqual((entry["count"], entry["returned"], entry["lost"], entry["out"]), (2, 0, 0, 0))
        self.assertEqual(self.ok("GET", "/kit/out")["out"], [])

    def test_return_sets_and_can_be_put_right(self):
        self.set_time(DURING)
        self.assertEqual(self.back("HELMET ", 1), (200, {}))
        entry = self.taken_by()[("Helmet", self.bob)]
        self.assertEqual((entry["returned"], entry["lost"], entry["out"]), (1, 0, 1))
        self.assertEqual(self.back("helmet", 2)[0], 200)
        self.assertEqual(self.taken_by()[("Helmet", self.bob)]["out"], 0)
        self.assertEqual(self.back("helmet", 0)[0], 200)  # put right
        self.assertEqual(self.taken_by()[("Helmet", self.bob)]["out"], 2)
        free = {k["name"]: (k["count"], k["free"]) for k in self.ok("GET", f"/trips/{self.walk}")["kit"]}
        self.assertEqual(free, {"Helmet": (3, 0), "ice axe": (1, 0)})

    def test_return_refusals(self):
        self.set_time(DURING)
        self.assertEqual(self.back("helmet", 3)[0], 409)
        self.assertEqual(self.back("helmet", 1, member=self.cy)[0], 409)  # took none
        for bad in (-1, 1.5, "1", True, None):
            self.assertEqual(self.back("helmet", bad)[0], 400)
        self.assertEqual(self.call("POST", f"/trips/{self.walk}/kit/returned", {"name": "helmet", "count": 1})[0], 400)
        self.assertEqual(self.back("rope", 1)[0], 404)
        self.assertEqual(self.back("helmet", 1, member=99)[0], 404)
        self.assertEqual(self.back("helmet", 1, walk=99)[0], 404)
        reply = self.call("POST", f"/trips/{self.walk}/kit/returned", {"member_id": self.bob, "name": "x", "count": 1})
        self.assertTrue(reply[1]["message"])
        self.assertEqual(self.back("helmet", 1, who=self.cy)[0], 403)
        self.assertEqual(self.back("helmet", 1, who=self.bob)[0], 403)

    def test_the_leader_may_record_returns_but_not_losses(self):
        self.ok("PUT", f"/trips/{self.walk}/leader", {"member_id": self.ann})
        self.set_time(DURING)
        self.assertEqual(self.back("helmet", 1, who=self.ann)[0], 200)
        self.assertEqual(self.lose("helmet", 1, who=self.ann)[0], 403)

    def test_cancelled_trip_refuses(self):
        self.set_time(DURING)
        self.ok("POST", f"/trips/{self.walk}/cancel")
        self.assertEqual(self.back("helmet", 1)[0], 409)
        self.assertEqual(self.lose("helmet", 1)[0], 409)

    # ----- lost ------------------------------------------------------------------------------------

    def test_lost_records_a_cost_owed_by_the_one_who_lost_it(self):
        self.set_time(DURING)
        status, reply = self.lose("helmet", 2, price="12.50")
        self.assertEqual(status, 200)
        costs = self.ok("GET", f"/trips/{self.walk}/costs")["costs"]
        cost = [c for c in costs if c["id"] == reply["cost_id"]][0]
        self.assertEqual((cost["description"], cost["category"], cost["amount_pence"], cost["paid_by"]),
                         ("Lost: Helmet", "other", 2500, self.ann))
        self.assertEqual(cost["split"], [{"member_id": self.bob, "percent": 100}])
        entry = self.taken_by()[("Helmet", self.bob)]
        self.assertEqual((entry["lost"], entry["out"]), (2, 0))
        self.assertEqual(self.lose("helmet", 1)[0], 409)  # nothing left to lose

    def test_each_loss_is_a_cost_and_deleting_it_does_not_bring_the_kit_back(self):
        self.set_time(DURING)
        first = self.lose("helmet", 1)[1]["cost_id"]
        second = self.lose("helmet", 1)[1]["cost_id"]
        self.assertNotEqual(first, second)
        self.ok("DELETE", f"/trips/{self.walk}/costs/{first}")
        self.assertEqual(self.taken_by()[("Helmet", self.bob)]["lost"], 2)

    def test_returned_and_lost_together_cannot_pass_what_was_taken(self):
        self.set_time(DURING)
        self.back("helmet", 1)
        self.assertEqual(self.lose("helmet", 2)[0], 409)
        self.assertEqual(self.lose("helmet", 1)[0], 200)
        self.assertEqual(self.back("helmet", 2)[0], 409)  # 2 + 1 lost
        self.assertEqual(self.back("helmet", 1)[0], 200)

    def test_lost_refusals(self):
        self.set_time(DURING)
        for bad in (0, -1, 1.5, "1", True, None):
            self.assertEqual(self.lose("helmet", bad)[0], 400)
        for price in ("x", "", "0", None, True, "1.234", -3):
            self.assertEqual(self.lose("helmet", 1, price=price)[0], 400, price)
        for paid_by in (None, 99, "1", True, self.cy + 50):
            self.assertEqual(self.lose("helmet", 1, paid_by=paid_by)[0], 400, paid_by)
        self.assertEqual(self.call("POST", f"/trips/{self.walk}/kit/lost", {
            "member_id": self.bob, "name": "helmet", "count": 1, "price": 5})[0], 400)
        self.assertEqual(self.lose("rope", 1)[0], 404)
        self.assertEqual(self.lose("helmet", 1, member=99)[0], 404)
        self.assertEqual(self.lose("helmet", 1, who=self.bob)[0], 403)
        self.assertEqual(len(self.ok("GET", f"/trips/{self.walk}/costs")["costs"]), 0)

    def test_lost_is_refused_once_settled(self):
        self.set_time(DURING)
        self.ok("POST", f"/trips/{self.walk}/costs", {"description": "Fuel", "amount": 10})
        self.ok("POST", f"/trips/{self.walk}/settle")
        status, reply = self.lose("helmet", 1)
        self.assertEqual(status, 409)
        self.assertTrue(reply["message"])
        self.assertEqual(self.taken_by()[("Helmet", self.bob)]["lost"], 0)
        self.assertEqual(self.back("helmet", 1)[0], 200)  # returning does not touch the accounts

    # ----- what is out -----------------------------------------------------------------------------

    def test_kit_out_lists_everything_in_order_and_is_for_organisers(self):
        other = self.trip(starts_at="2027-04-20T08:00:00Z", title="Earlier")
        self.ok("PATCH", f"/trips/{other}", {"kit": [{"name": "Rope", "count": 2}]})
        self.join(other, self.cy)
        self.ok("POST", f"/trips/{other}/kit/take", {"name": "rope", "count": 1}, who=self.cy)
        self.set_time(DURING)
        self.back("helmet", 1)
        self.assertEqual(self.ok("GET", "/kit/out")["out"], [
            {"trip_id": other, "title": "Earlier", "member_id": self.cy, "name": "Cy Poe", "item": "Rope", "count": 1},
            {"trip_id": self.walk, "title": "Peak walk", "member_id": self.ann, "name": "Ann Lee",
             "item": "Helmet", "count": 1},
            {"trip_id": self.walk, "title": "Peak walk", "member_id": self.bob, "name": "Bob Ray",
             "item": "Helmet", "count": 1},
            {"trip_id": self.walk, "title": "Peak walk", "member_id": self.bob, "name": "Bob Ray",
             "item": "ice axe", "count": 1}])
        self.assertEqual(self.call("GET", "/kit/out", who=self.ann)[0], 403)

    def test_a_member_who_left_is_still_listed_and_cannot_be_forgotten(self):
        self.set_time(DURING)
        self.ok("DELETE", f"/members/{self.ann}")
        names = [(e["member_id"], e["item"]) for e in self.ok("GET", "/kit/out")["out"]]
        self.assertIn((self.ann, "Helmet"), names)
        reply = self.call("POST", f"/members/{self.ann}/forget")
        self.assertEqual(reply[0], 409)
        self.assertTrue(reply[1]["message"])
        self.back("helmet", 1, member=self.ann)
        self.assertEqual(self.call("POST", f"/members/{self.ann}/forget")[0], 200)

    def test_copying_a_trip_does_not_copy_what_came_back(self):
        self.set_time(DURING)
        self.back("helmet", 2)
        copy = self.ok("POST", f"/trips/{self.walk}/copy", {"starts_at": "2027-09-01T08:00:00Z", "with": ["arrangements"]})["id"]
        self.assertEqual([e["free"] for e in self.ok("GET", f"/trips/{copy}/kit")["kit"]], [3, 1])

    # ----- the late mail ---------------------------------------------------------------------------

    def test_setting_is_checked(self):
        for value in (0, 61, 1.5, "3", True, [], -1):
            with self.subTest(value=value):
                (self.data / "config.json").write_text(json.dumps({"kit_back_days": value}))
                with self.assertRaises(StartupProblem) as stopped:
                    self.open()
                self.assertNotIn("\n", str(stopped.exception))
        for value in (1, 60, None):
            (self.data / "config.json").write_text(json.dumps({"kit_back_days": value}))
            self.open()

    def test_no_late_mail_by_default(self):
        self.at("2028-01-01T00:00:00Z")
        self.assertEqual(self.mails("kit_late"), [])

    def test_late_mail_goes_once_to_those_with_kit_out(self):
        (self.data / "config.json").write_text(json.dumps({"kit_back_days": 3}))
        self.open()
        self.at(DURING)
        self.back("helmet", 2)
        self.back("ice axe", 1)
        self.at(LATE_DAY)  # 3 days after 1 May are over at midnight on 5 May
        self.assertEqual(self.mails("kit_late"), [])
        self.at(AFTER_LATE)
        self.assertEqual(self.mailed("kit_late"), ["ann"])
        mail = self.mails("kit_late")[0]
        self.assertIn("helmet: 1".lower(), mail["body"].lower())
        self.assertIn("Peak walk", mail["subject"])
        self.at("2027-06-01T00:00:00Z")
        self.back("helmet", 0, member=self.bob)  # out again after the mail
        self.at("2027-07-01T00:00:00Z")
        self.assertEqual(self.mailed("kit_late"), ["ann"])

    def test_late_mail_lists_each_item(self):
        (self.data / "config.json").write_text(json.dumps({"kit_back_days": 1}))
        self.open()
        self.at("2027-05-03T00:30:00Z")
        bodies = {m["to"]: m["body"] for m in self.mails("kit_late")}
        self.assertIn("Helmet: 2", bodies["bob@example.org"])
        self.assertIn("ice axe: 1", bodies["bob@example.org"])

    def test_no_mail_when_everything_is_back_or_lost(self):
        (self.data / "config.json").write_text(json.dumps({"kit_back_days": 1}))
        self.open()
        self.at(DURING)
        self.back("helmet", 1, member=self.ann)
        self.back("helmet", 1)
        self.lose("helmet", 1)
        self.back("ice axe", 1)
        self.at("2027-05-10T00:00:00Z")
        self.assertEqual(self.mails("kit_late"), [])


class KitBackExportTest(ClubTest):
    def test_export_carries_returned_and_lost_and_old_exports_load(self):
        ann, bob = self.members("Ann Lee", "Bob Ray")
        walk = self.trip()
        self.ok("PATCH", f"/trips/{walk}", {"kit": KIT})
        self.join(walk, ann)
        self.join(walk, bob)
        self.ok("POST", f"/trips/{walk}/kit/take", {"name": "helmet", "count": 1}, who=ann)
        self.ok("POST", f"/trips/{walk}/kit/take", {"name": "helmet", "count": 1}, who=bob)
        self.set_time(DURING)
        self.ok("POST", f"/trips/{walk}/kit/returned", {"member_id": ann, "name": "helmet", "count": 1})
        self.ok("POST", f"/trips/{walk}/kit/lost",
                {"member_id": bob, "name": "helmet", "count": 1, "price": 5, "paid_by": ann})
        data = self.ok("GET", "/export")
        item = data["trips"][0]["kit"][0]
        self.assertEqual(item["returned"], [{"member_id": ann, "count": 1}])
        self.assertEqual(item["lost"], [{"member_id": bob, "count": 1}])
        for old in data["trips"]:
            for kit in old["kit"]:
                del kit["returned"], kit["lost"]
        source = self.data / "export.json"
        source.write_text(json.dumps(data))
        fresh = self.data / "fresh"
        fresh.mkdir()
        self.data = fresh
        self.set_time(DURING)
        self.open(IMPORT_FILE=str(source))
        outs = self.ok("GET", "/kit/out")["out"]
        self.assertEqual([(o["member_id"], o["count"]) for o in outs], [(ann, 1), (bob, 1)])


if __name__ == "__main__":
    unittest.main()
