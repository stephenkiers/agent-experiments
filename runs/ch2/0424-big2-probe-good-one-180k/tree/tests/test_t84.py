import json

from club.settings import StartupProblem
from support import ClubTest, AFTER, START


class KitBack(ClubTest):
    config = {"kit_back_days": 3}

    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cy = self.members("Ann Lee", "Bob Ray", "Cy Dee")
        self.walk = self.trip(places=5)
        self.url = f"/trips/{self.walk}"
        self.ok("PATCH", self.url, {"kit": [{"name": "Helmet", "count": 4}, {"name": "Ice axe", "count": 2}]})
        for m in (self.ann, self.bob):
            self.join(self.walk, m, guest="Zed" if m == self.ann else None)
        self.take(self.ann, "Helmet", 2)
        self.take(self.bob, "Helmet", 1)
        self.take(self.bob, "Ice axe", 1)

    def take(self, who, name, count):
        return self.ok("POST", f"{self.url}/kit/take", {"name": name, "count": count}, who=who)

    def back(self, who=1, **body):
        return self.call("POST", f"{self.url}/kit/returned", body, who=who)

    def lost(self, who=1, **body):
        return self.call("POST", f"{self.url}/kit/lost", body, who=who)

    def taken_by(self, name="Helmet"):
        kit = self.ok("GET", f"{self.url}/kit")["kit"]
        return next(i for i in kit if i["name"] == name)

    def test_nothing_out_before_start(self):
        self.assertEqual(self.ok("GET", "/kit/out"), {"out": []})
        self.assertEqual([t["out"] for t in self.taken_by()["taken_by"]], [0, 0])
        self.refused(409, "POST", f"{self.url}/kit/returned", {"member_id": self.ann, "name": "Helmet", "count": 1})
        self.refused(409, "POST", f"{self.url}/kit/lost", {"member_id": self.ann, "name": "Helmet", "count": 1,
                                                          "price": "5", "paid_by": 1})

    def test_out_after_start_and_returned(self):
        self.at(AFTER)
        out = self.ok("GET", "/kit/out")["out"]
        self.assertEqual([(o["member_id"], o["item"], o["count"], o["trip_id"], o["title"]) for o in out],
                         [(self.ann, "Helmet", 2, self.walk, "Peak walk"), (self.bob, "Helmet", 1, self.walk, "Peak walk"),
                          (self.bob, "Ice axe", 1, self.walk, "Peak walk")])
        self.assertEqual(out[0]["name"], "Ann Lee")
        self.assertEqual(self.back(member_id=self.ann, name="helmet", count=1)[0], 200)
        row = self.taken_by()["taken_by"][0]
        self.assertEqual((row["count"], row["returned"], row["lost"], row["out"]), (2, 1, 0, 1))
        self.back(member_id=self.ann, name="HELMET", count=2)       # put right by doing it again
        self.assertEqual(self.taken_by()["taken_by"][0]["out"], 0)
        self.back(member_id=self.ann, name="Helmet", count=0)
        self.assertEqual(self.taken_by()["taken_by"][0]["out"], 2)
        item = self.taken_by()
        self.assertEqual((item["count"], item["free"]), (4, 1))

    def test_who_may(self):
        self.at(AFTER)
        self.assertEqual(self.back(who=self.cy, member_id=self.ann, name="Helmet", count=1)[0], 403)
        self.assertEqual(self.back(who=self.ann, member_id=self.ann, name="Helmet", count=1)[0], 403)
        self.assertEqual(self.lost(who=self.cy, member_id=self.ann, name="Helmet", count=1, price="1", paid_by=1)[0], 403)
        self.assertEqual(self.call("GET", "/kit/out", who=self.cy)[0], 403)

    def test_leader_may_mark_returned(self):
        self.ok("PUT", f"{self.url}/leader", {"member_id": self.bob})
        self.at(AFTER)
        self.assertEqual(self.back(who=self.bob, member_id=self.ann, name="Helmet", count=1)[0], 200)
        self.assertEqual(self.lost(who=self.bob, member_id=self.ann, name="Helmet", count=1, price="1", paid_by=1)[0], 403)

    def test_bad_and_unknown(self):
        self.at(AFTER)
        good = {"member_id": self.ann, "name": "Helmet", "count": 1}
        for bad in ({"count": -1}, {"count": 1.5}, {"count": True}, {"count": "1"}, {"count": None}, {"name": 3},
                    {"member_id": None}):
            self.assertEqual(self.back(**{**good, **bad})[0], 400, bad)
        for bad in ({"count": 0}, {"price": "x"}, {"price": 0}, {"price": None}, {"paid_by": None},
                    {"paid_by": 99}, {"paid_by": True}):
            body = {**good, "price": "5", "paid_by": 1, **bad}
            self.assertEqual(self.lost(**body)[0], 400, bad)
        self.assertEqual(self.back(**{**good, "member_id": 99})[0], 404)
        self.assertEqual(self.back(**{**good, "name": "Rope"})[0], 404)
        self.assertEqual(self.call("POST", "/trips/99/kit/returned", good)[0], 404)
        self.assertEqual(self.lost(**{**good, "name": "Rope", "price": "1", "paid_by": 1})[0], 404)
        self.assertEqual(self.taken_by()["taken_by"][0]["returned"], 0)

    def test_too_many_is_409(self):
        self.at(AFTER)
        self.refused(409, "POST", f"{self.url}/kit/returned", {"member_id": self.ann, "name": "Helmet", "count": 3})
        self.refused(409, "POST", f"{self.url}/kit/returned", {"member_id": self.cy, "name": "Helmet", "count": 1})
        self.lost(member_id=self.ann, name="Helmet", count=1, price="5", paid_by=1)
        self.refused(409, "POST", f"{self.url}/kit/returned", {"member_id": self.ann, "name": "Helmet", "count": 2})
        self.assertEqual(self.back(member_id=self.ann, name="Helmet", count=1)[0], 200)
        self.refused(409, "POST", f"{self.url}/kit/lost",
                     {"member_id": self.ann, "name": "Helmet", "count": 1, "price": "5", "paid_by": 1})

    def test_lost_makes_a_cost(self):
        self.at(AFTER)
        status, reply = self.lost(member_id=self.ann, name="helmet", count=2, price="12.50", paid_by=self.bob)
        self.assertEqual(status, 200)
        costs = self.ok("GET", f"{self.url}/costs")["costs"]
        cost = next(c for c in costs if c["id"] == reply["cost_id"])
        self.assertEqual((cost["description"], cost["category"], cost["amount_pence"], cost["paid_by"]),
                         ("Lost: Helmet", "other", 2500, self.bob))
        self.assertEqual(cost["split"], [{"member_id": self.ann, "percent": 100}])
        row = self.taken_by()["taken_by"][0]
        self.assertEqual((row["lost"], row["out"], row["returned"]), (2, 0, 0))
        self.assertEqual(self.taken_by()["free"], 1)
        self.ok("DELETE", f"{self.url}/costs/{reply['cost_id']}")
        self.assertEqual(self.taken_by()["taken_by"][0]["out"], 0)
        self.assertEqual([o["item"] for o in self.ok("GET", "/kit/out")["out"]], ["Helmet", "Ice axe"])

    def test_each_lost_call_is_a_cost_and_settled_refuses(self):
        self.at(AFTER)
        a = self.lost(member_id=self.bob, name="Helmet", count=1, price="3", paid_by=1)[1]["cost_id"]
        b = self.lost(member_id=self.bob, name="Ice axe", count=1, price="4", paid_by=1)[1]["cost_id"]
        self.assertNotEqual(a, b)
        self.ok("POST", f"{self.url}/settle", {})
        self.refused(409, "POST", f"{self.url}/kit/lost",
                     {"member_id": self.ann, "name": "Helmet", "count": 1, "price": "5", "paid_by": 1})
        self.assertEqual(self.taken_by()["taken_by"][0]["lost"], 0)
        self.assertEqual(self.back(member_id=self.ann, name="Helmet", count=1)[0], 200)

    def test_cancelled_refused(self):
        self.ok("POST", f"{self.url}/cancel", {})
        self.at(AFTER)
        self.refused(409, "POST", f"{self.url}/kit/returned", {"member_id": self.ann, "name": "Helmet", "count": 0})

    def test_late_mail_once(self):
        self.at(AFTER)
        self.back(member_id=self.bob, name="Helmet", count=1)
        self.at("2027-05-04T22:59:00Z")        # trip on 1 May; 3 days after: end of 4 May in London
        self.assertEqual(self.mails("kit_late"), [])
        self.at("2027-05-04T23:00:00Z")
        self.assertEqual(self.mailed("kit_late"), ["ann", "bob"])
        mail, bobs = self.mails("kit_late")
        self.assertIn("helmet: 2", mail["body"].lower())
        self.assertIn("Peak walk", mail["subject"] + mail["body"])
        self.assertNotIn("ice axe", mail["body"].lower())
        self.assertIn("ice axe: 1", bobs["body"].lower())
        self.assertNotIn("helmet", bobs["body"].lower())
        self.at("2027-06-01T00:00:00Z")
        self.assertEqual(len(self.mails("kit_late")), 2)

    def test_forget_refused_while_kit_is_out(self):
        self.at(AFTER)
        self.ok("DELETE", f"/members/{self.ann}")
        self.assertEqual([o["member_id"] for o in self.ok("GET", "/kit/out")["out"]][:1], [self.ann])
        self.refused(409, "POST", f"/members/{self.ann}/forget", None)
        self.back(member_id=self.ann, name="Helmet", count=2)
        self.assertEqual(self.call("POST", f"/members/{self.ann}/forget", None)[0], 200)

    def test_export_and_old_export(self):
        self.at(AFTER)
        self.back(member_id=self.ann, name="Helmet", count=1)
        self.lost(member_id=self.bob, name="Helmet", count=1, price="2", paid_by=1)
        exported = self.ok("GET", "/export")
        text = json.dumps(exported)
        self.assertIn("kit_returned", text)
        self.assertIn("kit_lost", text)
        for trip in exported["trips"]:
            trip.pop("kit_returned", None)
            trip.pop("kit_lost", None)
            trip.pop("kit_late_told", None)
        source = self.data / "old.json"
        source.write_text(json.dumps(exported))
        fresh = self.data / "fresh"
        fresh.mkdir()
        self.data = fresh
        self.set_time(AFTER)
        self.open(IMPORT_FILE=str(source))
        self.assertEqual(self.taken_by()["taken_by"][0]["returned"], 0)
        self.assertEqual(self.taken_by()["taken_by"][0]["out"], 2)

    def test_bad_setting(self):
        for bad in (0, 61, 1.5, "3", True, [], -1):
            (self.data / "config.json").write_text(json.dumps({"kit_back_days": bad}))
            with self.assertRaises(StartupProblem) as caught:
                self.open()
            self.assertNotIn("\n", str(caught.exception))
        for good in (1, 60, None):
            (self.data / "config.json").write_text(json.dumps({"kit_back_days": good}))
            self.open()


class KitBackDefault(ClubTest):
    def test_nothing_sent_without_the_setting(self):
        ann, = self.members("Ann Lee")
        walk = self.trip()
        self.ok("PATCH", f"/trips/{walk}", {"kit": [{"name": "Helmet", "count": 2}]})
        self.join(walk, ann)
        self.ok("POST", f"/trips/{walk}/kit/take", {"name": "Helmet", "count": 1}, who=ann)
        self.at("2028-01-01T00:00:00Z")
        self.assertEqual(self.mails("kit_late"), [])
        self.assertEqual(len(self.ok("GET", "/kit/out")["out"]), 1)
