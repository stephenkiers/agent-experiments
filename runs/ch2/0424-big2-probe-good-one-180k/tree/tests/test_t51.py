import json

from support import ClubTest, NOW


class WaitingOrder(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cy, self.dan = self.members("Ann Lee", "Bob Ray", "Cy Dee", "Dan Fox")
        self.walk = self.trip(places=1)
        self.url = f"/trips/{self.walk}/waiting"
        self.join(self.walk, self.ann)

    def waiting(self, who=1):
        return self.ok("GET", self.url, who=who)["waiting"]

    def ids(self):
        return [w["member_id"] for w in self.waiting()]

    def queue(self, *members):
        for m in members:
            self.join(self.walk, m)

    def test_new_order_decides_everything(self):
        self.queue(self.bob, self.cy, self.dan)
        before = len(self.mails())
        self.ok("PUT", self.url, {"member_ids": [self.dan, self.bob, self.cy]})
        self.assertEqual(self.ids(), [self.dan, self.bob, self.cy])
        self.assertEqual([self.standing(self.walk, m)["position"] for m in (self.dan, self.bob, self.cy)], [1, 2, 3])
        self.assertEqual(len(self.mails()), before)
        self.leave(self.walk, self.ann)
        self.assertEqual(self.standing(self.walk, self.dan), {"status": "going"})
        self.assertEqual(self.mailed("moved"), ["dan"])

    def test_later_signups_go_to_the_end(self):
        self.queue(self.bob, self.cy)
        self.ok("PUT", self.url, {"member_ids": [self.cy, self.bob]})
        self.queue(self.dan)
        self.assertEqual(self.ids(), [self.cy, self.bob, self.dan])

    def test_only_organisers(self):
        self.queue(self.bob)
        self.refused(403, "PUT", self.url, {"member_ids": [self.bob]}, who=self.bob)
        self.refused(403, "GET", self.url, who=self.bob)
        self.refused(404, "GET", "/trips/99/waiting")
        self.refused(404, "PUT", "/trips/99/waiting", {"member_ids": []})

    def test_bad_bodies_are_400(self):
        self.queue(self.bob, self.cy)
        for bad in (None, "x", 5, {}, [self.bob, "x"], [True, self.cy], [self.bob, 2.5], [[self.bob], self.cy]):
            self.refused(400, "PUT", self.url, {"member_ids": bad})
        self.refused(400, "PUT", self.url, {})
        self.refused(400, "PUT", self.url, [self.bob, self.cy])
        self.assertEqual(self.ids(), [self.bob, self.cy])

    def test_a_list_that_does_not_match_is_409(self):
        self.queue(self.bob, self.cy)
        for wrong in ([self.bob], [self.bob, self.cy, self.dan], [self.bob, self.bob, self.cy], [self.cy, self.dan],
                      [self.cy, self.bob, self.ann], []):
            self.assertTrue(self.refused(409, "PUT", self.url, {"member_ids": wrong}))
        self.assertEqual(self.ids(), [self.bob, self.cy])

    def test_cancelled_or_started(self):
        self.queue(self.bob, self.cy)
        self.ok("POST", f"/trips/{self.walk}/cancel", {})
        self.refused(409, "PUT", self.url, {"member_ids": [self.cy, self.bob]})
        self.ok("POST", f"/trips/{self.walk}/restore", {})
        self.ok("PUT", self.url, {"member_ids": [self.cy, self.bob]})
        self.at("2027-05-01T10:00:00Z")
        self.refused(409, "PUT", self.url, {"member_ids": [self.bob, self.cy]})
        self.assertEqual(self.ids(), [self.cy, self.bob])

    def test_since_and_names(self):
        self.queue(self.bob)
        self.set_time("2027-04-02T12:00:00Z")
        self.join(self.walk, self.cy, guest="Gus")
        w = self.waiting()
        self.assertEqual(w[0], {"member_id": self.bob, "name": "Bob Ray", "guest_name": None, "guests": [],
                                "since": NOW, "away": False, "offered": False})
        self.assertEqual((w[1]["guest_name"], w[1]["since"]), ("Gus", "2027-04-02T12:00:00Z"))
        self.ok("PUT", self.url, {"member_ids": [self.cy, self.bob]})
        self.assertEqual([(x["member_id"], x["since"]) for x in self.waiting()],
                         [(self.cy, "2027-04-02T12:00:00Z"), (self.bob, NOW)])

    def test_rejoining_gives_a_new_since(self):
        self.queue(self.bob, self.cy)
        self.set_time("2027-04-05T12:00:00Z")
        self.leave(self.walk, self.bob)
        self.set_time("2027-04-06T12:00:00Z")
        self.join(self.walk, self.bob)
        self.assertEqual([(x["member_id"], x["since"]) for x in self.waiting()],
                         [(self.cy, NOW), (self.bob, "2027-04-06T12:00:00Z")])

    def test_cancel_and_restore_keep_since_and_order(self):
        self.queue(self.bob, self.cy)
        self.ok("PUT", self.url, {"member_ids": [self.cy, self.bob]})
        was = self.waiting()
        self.set_time("2027-04-10T12:00:00Z")
        self.ok("POST", f"/trips/{self.walk}/cancel", {})
        self.ok("POST", f"/trips/{self.walk}/restore", {})
        self.assertEqual(self.waiting(), was)

    def test_held_place_stays_with_its_holder(self):
        self.leave(self.walk, self.ann)
        self.join(self.walk, self.ann)                      # ann going again
        for m, g in ((self.bob, "B2"), (self.cy, "C2"), (self.dan, "D2")):
            self.join(self.walk, m, guest=g)
        self.leave(self.walk, self.ann)                      # one place free, only pairs: held for bob
        self.assertEqual(self.mailed("claim"), ["bob"])
        self.assertEqual([w["offered"] for w in self.waiting()], [True, False, False])
        self.ok("PUT", self.url, {"member_ids": [self.dan, self.cy, self.bob]})
        self.assertEqual([w["offered"] for w in self.waiting()], [False, False, True])
        self.assertEqual(self.mailed("claim"), ["bob"])
        self.at("2027-04-02T13:00:00Z")                      # more than a day: bob's hold ran out
        self.assertEqual(self.mailed("claim"), ["bob", "dan"])
        self.at("2027-04-03T14:00:00Z")
        self.assertEqual(self.mailed("claim"), ["bob", "dan", "cy"])
        self.at("2027-04-04T15:00:00Z")                      # bob is not asked again
        self.assertEqual(self.mailed("claim"), ["bob", "dan", "cy"])

    def test_log(self):
        self.queue(self.bob, self.cy)
        before = len(self.ok("GET", "/log")["log"])
        self.ok("PUT", self.url, {"member_ids": [self.bob, self.cy]})          # no change
        self.refused(409, "PUT", self.url, {"member_ids": [self.bob]})
        self.ok("PUT", self.url, {"member_ids": [self.cy, self.bob]})
        log = self.ok("GET", "/log")["log"][before:]
        self.assertEqual(len(log), 2)           # the refused call is logged too (Change 79)
        self.assertEqual([e["refused"] is None for e in log], [False, True])
        self.assertEqual(log[1]["trip_id"], self.walk)

    def test_export_has_since_and_old_exports_load(self):
        self.queue(self.bob, self.cy)
        export = self.ok("GET", "/export")
        self.assertEqual([b["since"] for b in export["trips"][0]["waiting"]], [NOW, NOW])
        for b in export["trips"][0]["waiting"]:
            del b["since"]
        (self.data / "state.json").unlink()
        (self.data / "old.json").write_text(json.dumps(export))
        self.open(IMPORT_FILE=str(self.data / "old.json"))
        self.assertEqual([w["since"] for w in self.waiting()], [None, None])
        self.assertEqual(self.ids(), [self.bob, self.cy])
