"""What members do is in the log too: `own`, the newer calls by anybody, no contents, and ?trip_id=N."""

import json
import unittest

from support import AFTER, ClubTest

LEAVES = "2027-05-01T06:00:00Z"
KIT = [{"name": "Helmet", "count": 3}]
CRAMPONS = {"text": "Crampons?", "choices": ["Yes", "No"]}
WASH = {"name": "Washing up", "people": 2}


class MemberLogTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cy = self.members("Ann Lee", "Bob Ray", "Cy Poe")
        self.walk = self.trip()
        self.other = self.trip()
        self.ok("PATCH", f"/trips/{self.walk}", {"kit": KIT, "duties": [WASH], "questions": [CRAMPONS]})
        self.join(self.walk, self.ann)
        self.join(self.walk, self.bob, guest="Gus")
        self.base = len(self.log())

    def log(self, query=""):
        return self.ok("GET", "/log" + query)["log"]

    def new(self):
        entries = self.log()[self.base:]
        self.base += len(entries)
        return entries

    def one(self, by, member, own, action=None):
        entries = self.new()
        self.assertEqual(len(entries), 1, entries)
        entry = entries[0]
        self.assertEqual((entry["by"], entry["member"], entry["own"]), (by, member, own), entry)
        if action:
            self.assertIn(action, entry["action"])
        return entry

    def test_emergency_own_and_by_an_organiser(self):
        self.ok("PUT", "/me/emergency", {"name": "Sam Hughes", "phone": "07700 900123"}, who=self.ann)
        entry = self.one("ann@example.org", "ann@example.org", True)
        self.assertIsNone(entry["trip_id"])
        self.assertNotIn("Sam", json.dumps(self.log()))
        self.assertNotIn("07700", json.dumps(self.log()))
        self.ok("PUT", "/me/emergency", {"name": "Sam Hughes", "phone": "07700 900123"}, who=self.ann)
        self.ok("DELETE", "/me/emergency", who=self.bob)          # had none: nothing changed
        self.assertEqual(self.new(), [])
        self.ok("DELETE", "/me/emergency", who=self.ann)
        self.one("ann@example.org", "ann@example.org", True)
        self.ok("PUT", f"/members/{self.bob}/emergency", {"name": "Kim", "phone": "1"})
        self.one("boss@example.org", "bob@example.org", False)
        self.call("PUT", "/me/emergency", {"name": ""}, who=self.ann)    # refused
        self.assertEqual(self.new(), [])

    def test_kit(self):
        url = f"/trips/{self.walk}/kit/take"
        self.ok("POST", url, {"name": "Helmet", "count": 1}, who=self.ann)
        self.one("ann@example.org", "ann@example.org", True)
        self.ok("POST", url, {"name": "Helmet", "count": 1}, who=self.ann)   # same again
        self.assertEqual(self.new(), [])
        self.assertEqual(self.call("POST", url, {"name": "Helmet", "count": 9}, who=self.ann)[0], 409)
        self.assertIsNotNone(self.one("ann@example.org", "ann@example.org", True)["refused"])   # Change 79
        self.ok("POST", url, {"name": "Helmet", "count": 0, "member_id": self.ann})
        self.one("boss@example.org", "ann@example.org", False)

    def test_cars(self):
        cars = f"/trips/{self.walk}/cars"
        car = self.ok("POST", cars, {"seats": 3, "from": "Pub", "leaves_at": LEAVES}, who=self.ann)["id"]
        entry = self.one("ann@example.org", "ann@example.org", True)
        self.assertEqual(entry["trip_id"], self.walk)
        self.ok("POST", f"{cars}/{car}/ride", {}, who=self.bob)
        self.one("bob@example.org", "bob@example.org", True)
        self.ok("POST", f"{cars}/{car}/ride", {}, who=self.bob)              # already in
        self.assertEqual(self.new(), [])
        self.ok("POST", f"{cars}/{car}/ride", {"ride": False}, who=self.bob)
        self.one("bob@example.org", "bob@example.org", True)
        self.ok("POST", f"{cars}/{car}/ride", {"ride": False}, who=self.bob)  # not in
        self.assertEqual(self.new(), [])
        self.ok("POST", f"{cars}/{car}/fuel", {"amount": "10"}, who=1)        # the organiser puts it in
        self.one("boss@example.org", "ann@example.org", False, "fuel")
        self.ok("POST", f"{cars}/{car}/fuel", {"amount": "12"}, who=self.ann)
        self.one("ann@example.org", "ann@example.org", True, "fuel")
        self.assertEqual(self.call("POST", f"{cars}/{car}/fuel", {}, who=self.ann)[0], 400)
        self.assertEqual(self.call("DELETE", f"{cars}/{car}", who=self.bob)[0], 403)
        self.assertEqual(self.new(), [])
        self.ok("DELETE", f"{cars}/{car}", who=1)
        self.one("boss@example.org", "ann@example.org", False)
        car = self.ok("POST", cars, {"seats": 3, "from": "Pub", "leaves_at": LEAVES}, who=self.ann)["id"]
        self.new()
        self.ok("DELETE", f"{cars}/{car}", who=self.ann)
        self.one("ann@example.org", "ann@example.org", True)

    def test_answers_duties_and_guest(self):
        self.ok("PUT", f"/trips/{self.walk}/answers", {"answers": {"1": "Yes"}}, who=self.ann)
        self.one("ann@example.org", "ann@example.org", True)
        self.assertNotIn("Yes", json.dumps(self.log()))
        self.ok("PUT", f"/trips/{self.walk}/answers", {"answers": {"1": "Yes"}}, who=self.ann)
        self.assertEqual(self.new(), [])
        self.ok("PUT", f"/trips/{self.walk}/answers", {"answers": {"1": "No"}, "member_id": self.ann})
        self.one("boss@example.org", "ann@example.org", False)
        duty = f"/trips/{self.walk}/duties"
        self.ok("POST", duty, {"name": "Washing up"}, who=self.bob)
        self.one("bob@example.org", "bob@example.org", True)
        self.ok("POST", duty, {"name": "Washing up"}, who=self.bob)
        self.assertEqual(self.new(), [])
        self.ok("POST", duty, {"name": "Washing up", "take": False}, who=self.bob)
        self.one("bob@example.org", "bob@example.org", True)
        self.ok("POST", f"/trips/{self.walk}/guest/remove", {}, who=self.bob)
        self.one("bob@example.org", "bob@example.org", True)
        self.assertEqual(self.call("POST", f"/trips/{self.walk}/guest/remove", {}, who=self.bob)[0], 409)
        self.assertIsNotNone(self.one("bob@example.org", "bob@example.org", True)["refused"])   # Change 79

    def test_transfer_and_watch(self):
        self.ok("POST", f"/trips/{self.walk}/transfer", {"to": self.other}, who=self.ann)
        self.one("ann@example.org", "ann@example.org", True)
        self.ok("PATCH", f"/trips/{self.other}", {"opens_on": "2027-04-20"})
        self.new()
        self.ok("POST", f"/trips/{self.other}/watch", {}, who=self.cy)
        self.one("cy@example.org", "cy@example.org", True)
        self.ok("POST", f"/trips/{self.other}/watch", {}, who=self.cy)
        self.ok("POST", f"/trips/{self.other}/watch", {"watch": False}, who=self.cy)
        self.one("cy@example.org", "cy@example.org", True)
        self.ok("POST", f"/trips/{self.other}/watch", {"watch": False}, who=self.cy)
        self.assertEqual(self.new(), [])

    def test_old_calls_are_still_left_out_and_never_own(self):
        self.ok("POST", f"/trips/{self.walk}/dropout", {}, who=self.ann)    # one's own: still not there
        self.join(self.walk, self.ann)
        self.assertEqual(self.new(), [])
        self.ok("POST", f"/trips/{self.walk}/dropout", {"member_id": self.ann})
        self.one("boss@example.org", "ann@example.org", False)
        self.ok("PATCH", f"/members/1", {"phone": "0711"})                   # an organiser, for themselves
        self.assertFalse(self.new()[0]["own"])

    def test_leader_messages_register_feedback(self):
        self.ok("PUT", f"/trips/{self.walk}/leader", {"member_id": self.ann})
        self.one("boss@example.org", "ann@example.org", False)
        self.ok("POST", f"/trips/{self.walk}/messages", {"text": "Bring a secret biscuit"}, who=self.ann)
        entry = self.one("ann@example.org", None, False, "message")
        self.assertEqual(entry["trip_id"], self.walk)
        self.assertNotIn("biscuit", json.dumps(self.log()))
        self.assertEqual(self.call("POST", f"/trips/{self.walk}/messages", {"text": "x"}, who=self.cy)[0], 403)
        self.assertEqual(self.new(), [])
        self.at("2027-05-01T07:00:00Z")
        self.ok("PUT", f"/trips/{self.walk}/register", {"present": [self.ann, self.bob]}, who=self.ann)
        self.one("ann@example.org", None, False, "register")
        self.ok("PUT", f"/trips/{self.walk}/register", {"present": [self.ann, self.bob]}, who=self.ann)
        self.assertEqual(self.new(), [])
        self.at(AFTER)
        self.ok("PUT", f"/trips/{self.walk}/feedback", {"stars": 5, "comment": "Lovely, say nothing"}, who=self.bob)
        self.one("bob@example.org", "bob@example.org", True)
        self.ok("PUT", f"/trips/{self.walk}/feedback", {"stars": 5, "comment": "Lovely, say nothing"}, who=self.bob)
        self.assertEqual(self.new(), [])
        self.assertNotIn("Lovely", json.dumps(self.log()))

    def test_old_entries_have_own_false(self):
        self.assertTrue(all(isinstance(e["own"], bool) for e in self.log()))
        self.office.record.log.append({"at": "x", "by": "a", "action": "old", "member": None, "trip_id": None})
        self.assertIs(self.log()[-1]["own"], False)

    def test_filter_by_trip(self):
        self.refused(409, "POST", f"/trips/{self.other}/watch", {}, who=self.cy)   # open already
        self.ok("PUT", f"/trips/{self.walk}/leader", {"member_id": self.ann})
        everything = self.log()
        mine = self.log(f"?trip_id={self.walk}")
        self.assertEqual(mine, [e for e in everything if e["trip_id"] == self.walk])
        self.assertTrue(mine)
        self.assertEqual(self.log("?trip_id=999"), [])
        for bad in ("abc", "", "1.5", "1&trip_id=2"):
            self.assertIn("message", self.call("GET", f"/log?trip_id={bad}")[1])
            self.assertEqual(self.call("GET", f"/log?trip_id={bad}")[0], 400)
        self.assertEqual(self.call("GET", f"/log?trip_id={self.walk}", who=self.ann)[0], 403)

    def test_export_carries_them_and_an_old_export_loads(self):
        self.ok("PUT", "/me/emergency", {"name": "Sam", "phone": "1"}, who=self.ann)
        export = self.ok("GET", "/export")
        self.assertTrue(export["log"][-1]["own"])
        old = json.loads(json.dumps(export))
        for entry in old["log"]:
            del entry["own"]
        from club.records import ClubRecord
        record = ClubRecord.from_dict(old)
        self.assertEqual(len(record.log), len(export["log"]))
        self.assertEqual(self.log(), self.ok("GET", "/log")["log"])


if __name__ == "__main__":
    unittest.main()
