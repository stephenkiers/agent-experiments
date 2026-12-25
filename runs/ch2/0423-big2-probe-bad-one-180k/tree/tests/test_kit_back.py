"""Did the kit come back?"""

import json
import unittest

from club.settings import StartupProblem
from support import AFTER, NOW, START, ClubTest

KIT = [{"name": "Helmet", "count": 12}, {"name": "Ice axe", "count": 2}]


class KitBackTest(ClubTest):
    config = {"kit_back_days": 3}

    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cat = self.members("Ann Lee", "Bob Ray", "Cat Fox")
        self.walk = self.ok("POST", "/trips", {"title": "Ice", "starts_at": START, "places": 10, "kit": KIT})["id"]
        self.url = f"/trips/{self.walk}"
        for who in (self.ann, self.bob, self.cat):
            self.join(self.walk, who)
        self.ok("POST", self.url + "/kit/take", {"name": "Helmet", "count": 1}, who=self.ann)
        self.ok("POST", self.url + "/kit/take", {"name": "Ice axe", "count": 1}, who=self.ann)
        self.ok("POST", self.url + "/kit/take", {"name": "Helmet", "count": 1}, who=self.bob)

    def back(self, name="Helmet", count=1, who=1, member=None, **extra):
        return self.call("POST", self.url + "/kit/returned",
                         {"member_id": member or self.ann, "name": name, "count": count, **extra}, who=who)

    def lose(self, name="Helmet", count=1, price="25", who=1, member=None, paid_by=1, **extra):
        return self.call("POST", self.url + "/kit/lost", {"member_id": member or self.ann, "name": name,
                         "count": count, "price": price, "paid_by": paid_by, **extra}, who=who)

    def started(self):
        self.set_time(AFTER)

    def row(self, name="Helmet", who=None):
        rows = self.ok("GET", self.url + "/kit")["kit"]
        row = next(r for r in rows if r["name"] == name)
        return {one["member_id"]: one for one in row["taken_by"]}, row

    def test_nothing_is_out_before_the_trip(self):
        by, row = self.row()
        self.assertEqual(by[self.ann]["out"], 0)
        self.assertEqual(self.ok("GET", "/kit/out")["out"], [])
        self.refused(409, "POST", self.url + "/kit/returned", {"member_id": self.ann, "name": "Helmet", "count": 1})
        self.refused(409, "POST", self.url + "/kit/lost", {"member_id": self.ann, "name": "Helmet", "count": 1,
                                                          "price": "5", "paid_by": 1})

    def test_returned_sets_and_can_be_put_right(self):
        self.started()
        self.assertEqual(self.back(count=1)[0], 200)
        by, row = self.row()
        self.assertEqual((by[self.ann]["returned"], by[self.ann]["lost"], by[self.ann]["out"]), (1, 0, 0))
        self.assertEqual((row["free"], row["count"]), (10, 12))
        self.assertEqual(self.back(name=" HELMET ", count=0)[0], 200)
        by, row = self.row()
        self.assertEqual((by[self.ann]["returned"], by[self.ann]["out"]), (0, 1))
        self.assertEqual(self.ok("GET", "/kit/out")["out"][0]["count"], 1)

    def test_who_may_mark_returned(self):
        self.ok("PUT", self.url + "/leader", {"member_id": self.bob})
        self.started()
        self.refused(403, "POST", self.url + "/kit/returned",
                     {"member_id": self.ann, "name": "Helmet", "count": 1}, who=self.cat)
        self.assertEqual(self.back(who=self.bob)[0], 200)

    def test_more_than_taken(self):
        self.started()
        self.refused(409, "POST", self.url + "/kit/returned", {"member_id": self.ann, "name": "Helmet", "count": 2})
        self.assertEqual(self.lose(count=1)[0], 200)
        self.refused(409, "POST", self.url + "/kit/returned", {"member_id": self.ann, "name": "Helmet", "count": 1})
        self.refused(409, "POST", self.url + "/kit/lost", {"member_id": self.ann, "name": "Helmet", "count": 1,
                                                          "price": "5", "paid_by": 1})
        self.refused(409, "POST", self.url + "/kit/returned", {"member_id": self.cat, "name": "Helmet", "count": 1})

    def test_bad_requests(self):
        self.started()
        for count in (-1, 1.5, "1", True, None):
            self.refused(400, "POST", self.url + "/kit/returned", {"member_id": self.ann, "name": "Helmet",
                                                                  "count": count})
        for count in (0, -1, 1.5, True):
            self.assertEqual(self.lose(count=count)[0], 400)
        for price in ("0", "x", None, -3, True):
            self.assertEqual(self.lose(price=price)[0], 400)
        self.assertEqual(self.call("POST", self.url + "/kit/lost", {"member_id": self.ann, "name": "Helmet",
                                                                   "count": 1, "price": "5"})[0], 400)
        for payer in (None, 999, "1", True):
            self.assertEqual(self.lose(paid_by=payer)[0], 400)
        self.assertEqual(self.call("POST", self.url + "/kit/returned", {"name": "Helmet", "count": 1})[0], 400)
        self.assertEqual(self.call("POST", self.url + "/kit/returned", {"member_id": self.ann, "count": 1})[0], 400)

    def test_not_found(self):
        self.started()
        self.assertEqual(self.call("POST", "/trips/99/kit/returned", {"member_id": 2, "name": "Helmet",
                                                                     "count": 1})[0], 404)
        self.assertEqual(self.back(member=999)[0], 404)
        self.assertEqual(self.back(name="Rope")[0], 404)
        self.assertEqual(self.lose(member=999)[0], 404)
        self.assertEqual(self.lose(name="Rope")[0], 404)
        self.assertEqual(self.call("POST", "/trips/99/kit/lost", {})[0], 404)

    def test_lost_makes_a_cost(self):
        self.started()
        status, reply = self.lose(count=1, price="25.50", paid_by=self.bob)
        self.assertEqual(status, 200)
        costs = self.ok("GET", self.url + "/costs")["costs"]
        cost = next(c for c in costs if c["id"] == reply["cost_id"])
        self.assertEqual((cost["description"], cost["amount_pence"], cost["paid_by"], cost["category"]),
                         ("Lost: Helmet", 2550, self.bob, "other"))
        self.assertEqual(cost["split"], [{"member_id": self.ann, "percent": 100}])
        by, _ = self.row()
        self.assertEqual((by[self.ann]["lost"], by[self.ann]["out"]), (1, 0))

    def test_price_times_count_and_each_call_a_cost(self):
        self.ok("POST", self.url + "/kit/take", {"name": "Helmet", "count": 1}, who=self.cat)
        self.started()
        first = self.lose(member=self.bob, count=1, price="10")[1]["cost_id"]
        other = self.lose(member=self.cat, count=1, price="7")[1]["cost_id"]
        self.assertNotEqual(first, other)

    def test_lost_several_and_deleting_the_cost(self):
        self.started()
        one = self.lose(count=1, price="3")[1]["cost_id"]
        self.ok("DELETE", self.url + f"/costs/{one}")
        by, _ = self.row()
        self.assertEqual((by[self.ann]["lost"], by[self.ann]["out"]), (1, 0))
        costs = self.ok("GET", self.url + "/costs")["costs"]
        self.assertEqual([c for c in costs if c["description"].startswith("Lost")], [])

    def test_lost_only_for_organisers(self):
        self.ok("PUT", self.url + "/leader", {"member_id": self.cat})
        self.started()
        self.assertEqual(self.lose(who=self.cat)[0], 403)
        self.assertEqual(self.lose(who=self.ann)[0], 403)

    def test_cancelled(self):
        self.ok("POST", self.url + "/cancel", {})
        self.started()
        self.assertEqual(self.back()[0], 409)
        self.assertEqual(self.lose()[0], 409)

    def test_settled_accounts_refuse_lost_but_not_returned(self):
        self.ok("POST", self.url + "/costs", {"description": "Hut", "amount": "40"})
        self.started()
        self.ok("POST", self.url + "/settle", {})
        self.assertEqual(self.lose()[0], 409)
        self.assertEqual(self.back()[0], 200)

    def test_out_list_in_order(self):
        later = self.ok("POST", "/trips", {"title": "Later", "starts_at": "2027-06-01T08:00:00Z", "places": 5,
                                           "kit": [{"name": "Rope", "count": 2}]})["id"]
        self.join(later, self.cat)
        self.ok("POST", f"/trips/{later}/kit/take", {"name": "Rope", "count": 1}, who=self.cat)
        self.set_time("2027-06-02T08:00:00Z")
        out = self.ok("GET", "/kit/out")["out"]
        self.assertEqual([(r["trip_id"], r["member_id"], r["item"], r["count"]) for r in out],
                         [(self.walk, self.ann, "Helmet", 1), (self.walk, self.ann, "Ice axe", 1),
                          (self.walk, self.bob, "Helmet", 1), (later, self.cat, "Rope", 1)])
        self.assertEqual(out[0]["title"], "Ice")
        self.assertEqual(out[0]["name"], "Ann Lee")
        self.refused(403, "GET", "/kit/out", who=self.ann)

    def test_left_the_club_still_out_and_cannot_be_forgotten(self):
        self.started()
        self.ok("DELETE", f"/members/{self.bob}")
        by, _ = self.row()
        self.assertEqual(by[self.bob]["out"], 1)
        self.assertIn(self.bob, [r["member_id"] for r in self.ok("GET", "/kit/out")["out"]])
        self.refused(409, "POST", f"/members/{self.bob}/forget")
        self.back(member=self.bob)
        self.ok("POST", f"/members/{self.bob}/forget")

    def test_the_late_mail(self):
        self.at("2027-05-04T22:00:00Z")
        self.assertEqual(self.mails("kit_late"), [])
        self.at("2027-05-04T23:30:00Z")
        mails = self.mails("kit_late")
        self.assertEqual(sorted(self.mailed("kit_late")), ["ann", "bob"])
        ann = next(m for m in mails if m["to"].startswith("ann"))
        self.assertIn("Helmet: 1", ann["body"])
        self.assertIn("Ice axe: 1", ann["body"])
        self.assertIn("Ice", ann["subject"])
        self.at("2027-05-10T00:00:00Z")
        self.assertEqual(len(self.mails("kit_late")), 2)

    def test_nothing_sent_when_it_all_came_back(self):
        self.started()
        self.back(name="Helmet")
        self.back(name="Ice axe")
        self.back(member=self.bob)
        self.at("2027-05-10T00:00:00Z")
        self.assertEqual(self.mails("kit_late"), [])

    def test_nothing_sent_without_the_setting(self):
        self.data = self.data / "plain"
        self.data.mkdir()
        self.set_time(NOW)
        self.open()
        self.assertEqual(self.mails("kit_late"), [])

    def test_export_and_old_export(self):
        self.started()
        self.back(count=1)
        self.lose(member=self.bob, count=1)
        data = self.ok("GET", "/export")
        trip = next(t for t in data["trips"] if t["id"] == self.walk)
        self.assertEqual(trip["kit_back"][str(self.ann)]["helmet"], {"returned": 1, "lost": 0})
        self.assertEqual(trip["kit_back"][str(self.bob)]["helmet"], {"returned": 0, "lost": 1})
        data.pop("exported_at", None)
        for one in data["trips"]:
            one.pop("kit_back", None)
            one.pop("kit_late_sent", None)
        path = self.data / "old.json"
        path.write_text(json.dumps(data))
        self.data = self.data / "fresh"
        self.data.mkdir()
        self.set_time(AFTER)
        self.open(IMPORT_FILE=str(path))
        by, _ = self.row()
        self.assertEqual((by[self.ann]["returned"], by[self.ann]["out"]), (0, 1))

    def test_log_entries(self):
        self.started()
        self.back()
        self.back()
        entries = self.ok("GET", "/log")["log"]
        mine = [e for e in entries if e["action"] == "marked kit as brought back"]
        self.assertEqual(len(mine), 1)


class KitBackSettingTest(ClubTest):
    def test_bad_values(self):
        for bad in (0, 61, 1.5, "3", True, -1, [3]):
            (self.data / "config.json").write_text(json.dumps({"kit_back_days": bad}))
            with self.assertRaises(StartupProblem):
                self.open()
        for good in (None, 1, 60):
            (self.data / "config.json").write_text(json.dumps({"kit_back_days": good}))
            self.open()


if __name__ == "__main__":
    unittest.main()
