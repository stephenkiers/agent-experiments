"""Cancelling a trip frees its kit, lifts and duties."""

import json
import unittest

from support import NOW, START, ClubTest

LEAVES = "2027-05-01T06:00:00Z"
KIT = [{"name": "Helmet", "count": 3}, {"name": "Ice axe", "count": 2}]
DUTIES = [{"name": "Washing up", "people": 2}, {"name": "Fire", "people": 1}]


class CancelGivesBackTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cat, self.dan, self.eve = self.members("Ann Lee", "Bob Ray", "Cat Fox",
                                                                         "Dan Poe", "Eve Moss")
        self.walk = self.ok("POST", "/trips", {"title": "Ice", "starts_at": START, "places": 5,
                                               "kit": KIT, "duties": DUTIES})["id"]
        self.url = f"/trips/{self.walk}"
        self.join(self.walk, self.ann, guest="Gus")
        for one in (self.bob, self.cat, self.dan):
            self.join(self.walk, one)
        self.join(self.walk, self.eve)   # waiting
        self.ok("POST", self.url + "/kit/take", {"name": "Helmet", "count": 2}, who=self.ann)
        self.ok("POST", self.url + "/kit/take", {"name": "Ice axe", "count": 1}, who=self.ann)
        self.ok("POST", self.url + "/duties", {"name": "Fire"}, who=self.ann)
        self.ok("POST", self.url + "/duties", {"name": "Washing up"}, who=self.ann)
        self.ok("POST", self.url + "/kit/take", {"name": "Helmet", "count": 1}, who=self.cat)
        self.car = self.ok("POST", self.url + "/cars", {"seats": 2, "from": "S", "leaves_at": LEAVES},
                           who=self.bob)["id"]
        self.ok("POST", f"{self.url}/cars/{self.car}/ride", {}, who=self.cat)
        self.before = len(self.mails())

    def body(self, kind, name):
        return next(m["body"] for m in self.mails(kind) if m["to"].startswith(name + "@"))

    def free(self):
        return {i["name"]: i["free"] for i in self.ok("GET", self.url, who=self.dan)["kit"]}

    def test_all_freed_and_lists_stay(self):
        self.assertEqual(self.free(), {"Helmet": 0, "Ice axe": 1})
        self.ok("POST", self.url + "/cancel", {})
        self.assertEqual(self.free(), {"Helmet": 3, "Ice axe": 2})
        self.assertEqual(self.ok("GET", self.url + "/cars")["cars"], [])
        duties = self.ok("GET", self.url + "/duties")["duties"]
        self.assertEqual([(d["name"], d["people"], d["done_by"]) for d in duties],
                         [("Washing up", 2, []), ("Fire", 1, [])])
        self.assertEqual(len(self.ok("GET", self.url)["kit"]), 2)

    def test_the_cancelled_mail(self):
        self.ok("POST", self.url + "/cancel", {})
        self.assertEqual(self.body("cancelled", "ann").split("\n")[4],
                         "No longer yours: Helmet 2, Ice axe 1, Washing up, Fire")
        self.assertIn("No longer yours: your car\n", self.body("cancelled", "bob"))
        self.assertIn("No longer yours: Helmet 1, a seat in a car\n", self.body("cancelled", "cat"))
        self.assertNotIn("No longer yours", self.body("cancelled", "dan"))
        self.assertNotIn("No longer yours", self.body("cancelled", "eve"))
        self.assertEqual(self.body("cancelled", "dan"),
                         "Hello Dan Poe,\n\nIce, Saturday 1 May 2027 at 09:00, has been cancelled.\n\nboss\n")
        self.assertEqual(len(self.mails("cancelled")), 5)
        self.assertEqual(self.mails("car_gone"), [])
        self.assertEqual(len(self.mails("car_rider")), 1)   # only the one from taking the seat

    def test_restore_gives_nothing_back(self):
        self.ok("POST", self.url + "/cancel", {})
        self.leave(self.walk, self.cat)
        self.ok("POST", self.url + "/restore", {})
        self.assertEqual(self.free(), {"Helmet": 3, "Ice axe": 2})
        self.assertEqual(self.ok("GET", self.url + "/cars")["cars"], [])
        self.assertTrue(all(d["done_by"] == [] for d in self.ok("GET", self.url + "/duties")["duties"]))
        again = "Please take your kit, lift and duties again."
        self.assertIn(again, self.body("reopened", "ann"))
        self.assertIn(again, self.body("reopened", "bob"))
        self.assertNotIn(again, self.body("reopened", "dan"))
        self.assertNotIn(again, self.body("reopened", "eve"))
        self.assertEqual(self.body("reopened", "dan"),
                         "Hello Dan Poe,\n\nIce, Saturday 1 May 2027 at 09:00, is back on after all.\n\nboss\n")
        self.assertEqual(sorted(m["to"].split("@")[0] for m in self.mails("reopened")),
                         ["ann", "bob", "dan", "eve"])   # cat left meanwhile
        self.ok("POST", self.url + "/kit/take", {"name": "Helmet", "count": 1}, who=self.dan)
        self.ok("POST", self.url + "/cars", {"seats": 1, "from": "S", "leaves_at": LEAVES}, who=self.bob)

    def test_second_cancel_follows_the_new_rule(self):
        self.ok("POST", self.url + "/cancel", {})
        self.ok("POST", self.url + "/restore", {})
        self.ok("POST", self.url + "/kit/take", {"name": "Ice axe", "count": 1}, who=self.dan)
        self.ok("POST", self.url + "/cancel", {})
        self.assertEqual(self.free(), {"Helmet": 3, "Ice axe": 2})
        self.assertEqual(len(self.mails("cancelled")), 10)
        self.assertIn("No longer yours: Ice axe 1\n", self.body_last("cancelled", "dan"))
        self.ok("POST", self.url + "/restore", {})
        again = "Please take your kit, lift and duties again."
        last = {m["to"].split("@")[0]: m["body"] for m in self.mails("reopened")[4:]}
        self.assertEqual([name for name, text in sorted(last.items()) if again in text], ["dan"])

    def body_last(self, kind, name):
        return [m["body"] for m in self.mails(kind) if m["to"].startswith(name + "@")][-1]

    def test_cancelled_by_series_and_by_too_few(self):
        made = self.ok("POST", "/trips", {"title": "Rep", "starts_at": START, "places": 4, "kit": KIT,
                                          "repeat": {"every_days": 7, "times": 3}})
        first, second, third = made["ids"]
        for one in (second, third):
            self.join(one, self.ann)
            self.ok("POST", f"/trips/{one}/kit/take", {"name": "Helmet", "count": 1}, who=self.ann)
        self.ok("POST", f"/trips/{first}/cancel", {"series": "rest"})
        for one in (second, third):
            view = self.ok("GET", f"/trips/{one}", who=self.dan)
            self.assertEqual([i["free"] for i in view["kit"]], [3, 2])
        short = self.ok("POST", "/trips", {"title": "Coach", "starts_at": "2027-05-20T08:00:00Z", "places": 5,
                                           "kit": KIT, "needs_at_least": 3, "decide_by": "2027-04-20",
                                           "cancel_if_short": True})["id"]
        self.join(short, self.ann, guest="Gus")
        self.ok("POST", f"/trips/{short}/kit/take", {"name": "Helmet", "count": 2}, who=self.ann)
        self.at("2027-04-21T12:00:00Z")
        view = self.ok("GET", f"/trips/{short}", who=self.dan)
        self.assertTrue(view["cancelled"])
        self.assertEqual([i["free"] for i in view["kit"]], [3, 2])
        mail = next(m for m in self.mails("cancelled") if "Coach" in m["subject"])
        self.assertIn("No longer yours: Helmet 2", mail["body"])

    def test_old_cancelled_trip_keeps_things_and_loses_them_on_a_new_cancel(self):
        data = self.ok("GET", "/export")
        data.pop("exported_at")
        trip = next(t for t in data["trips"] if t["id"] == self.walk)
        trip["cancelled"] = True
        trip.pop("gave_back")
        source = self.data / "old.json"
        source.write_text(json.dumps(data))
        self.data = self.data / "fresh"
        self.data.mkdir()
        self.set_time(NOW)
        self.open(IMPORT_FILE=str(source))
        self.assertEqual(self.free(), {"Helmet": 0, "Ice axe": 1})   # kept while cancelled
        n = len(self.mails("reopened"))
        self.ok("POST", self.url + "/restore", {})
        self.assertEqual(self.free(), {"Helmet": 0, "Ice axe": 1})
        self.assertEqual(len(self.ok("GET", self.url + "/cars")["cars"]), 1)
        for mail in self.mails("reopened")[n:]:
            self.assertNotIn("Please take", mail["body"])
        self.ok("POST", self.url + "/cancel", {})
        self.assertEqual(self.free(), {"Helmet": 3, "Ice axe": 2})
        self.assertEqual(self.ok("GET", self.url + "/cars")["cars"], [])

    def test_export_carries_it(self):
        self.ok("POST", self.url + "/cancel", {})
        data = self.ok("GET", "/export")
        self.assertEqual(sorted(next(t for t in data["trips"] if t["id"] == self.walk)["gave_back"]),
                         [self.ann, self.bob, self.cat])
        data.pop("exported_at")
        source = self.data / "new.json"
        source.write_text(json.dumps(data))
        self.data = self.data / "fresh"
        self.data.mkdir()
        self.set_time(NOW)
        self.open(IMPORT_FILE=str(source))
        self.ok("POST", self.url + "/restore", {})
        again = "Please take your kit, lift and duties again."
        self.assertEqual(sorted(m["to"].split("@")[0] for m in self.mails("reopened") if again in m["body"]),
                         ["ann", "bob", "cat"])


if __name__ == "__main__":
    unittest.main()
