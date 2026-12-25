"""Change 79: a call refused with 409 leaves the entry it would have made, with `refused` its message."""

import json
import unittest

from support import ClubTest

KEYS = {"at", "by", "action", "member", "trip_id", "own", "refused"}


class RefusedLogTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.eve = self.members("Ann Lee", "Bob Ray", "Eve Poe")
        self.walk = self.trip(places=2)
        self.ok("PATCH", f"/trips/{self.walk}", {"kit": [{"name": "Helmet", "count": 3}]})
        self.join(self.walk, self.ann)
        self.base = len(self.log())

    def log(self, query=""):
        return self.ok("GET", "/log" + query)["log"]

    def new(self):
        entries = self.log()[self.base:]
        self.base += len(entries)
        return entries

    def state(self):
        """Everything the club keeps but the log."""
        data = self.ok("GET", "/export")
        data.pop("exported_at")
        data.pop("log")
        return json.dumps(data, sort_keys=True)

    def test_refused_organiser_call_is_logged_with_its_message(self):
        before, mails = self.state(), len(self.mails())
        message = self.refused(409, "POST", f"/trips/{self.walk}/deposits", {"member_id": self.eve, "held_by": 1})
        entries = self.new()
        self.assertEqual(len(entries), 1, entries)
        entry = entries[0]
        self.assertEqual(set(entry), KEYS)
        self.assertEqual((entry["by"], entry["action"], entry["member"], entry["trip_id"], entry["own"]),
                         ("boss@example.org", "recorded a deposit", "eve@example.org", self.walk, False))
        self.assertEqual(entry["refused"], message)
        self.assertEqual(self.state(), before)
        self.assertEqual(len(self.mails()), mails)

    def test_done_things_have_null(self):
        self.ok("POST", f"/trips/{self.walk}/deposits", {"member_id": self.ann, "held_by": 1, "amount": "5"})
        self.assertIsNone(self.new()[0]["refused"])
        self.assertTrue(all(entry["refused"] is None for entry in self.log()))

    def test_member_refused_for_themselves_is_own(self):
        url = f"/trips/{self.walk}/kit/take"
        message = self.refused(409, "POST", url, {"name": "Helmet", "count": 9}, who=self.ann)
        entry, = self.new()
        self.assertEqual((entry["by"], entry["member"], entry["own"], entry["refused"]),
                         ("ann@example.org", "ann@example.org", True, message))

    def test_refused_leader_and_merge_and_forget(self):
        self.refused(409, "PUT", f"/trips/{self.walk}/leader", {"member_id": self.eve})
        entry, = self.new()
        self.assertEqual((entry["member"], entry["trip_id"], entry["refused"] is not None),
                         ("eve@example.org", self.walk, True))
        self.refused(409, "POST", f"/members/{self.bob}/forget")          # still a member
        entry, = self.new()
        self.assertEqual((entry["action"], entry["member"], entry["trip_id"]), ("forgot a member", "former member", None))
        self.refused(409, "POST", "/members/1/merge", {"into": self.ann})  # the organiser cannot merge themselves
        entry, = self.new()
        self.assertEqual((entry["action"], entry["member"]), ("merged a member into another", "ann@example.org"))

    def test_group_refused_as_a_whole_has_no_member(self):
        people = [{"member_id": self.bob}, {"member_id": self.eve}]
        self.refused(409, "POST", f"/trips/{self.walk}/signups", {"people": people, "all_or_none": True})
        entry, = self.new()
        self.assertEqual((entry["action"], entry["member"], entry["trip_id"], entry["own"]),
                         ("signed up a member", None, self.walk, False))
        self.assertIn("would have to wait", entry["refused"])

    def test_other_refusals_leave_nothing(self):
        url = f"/trips/{self.walk}/deposits"
        self.refused(400, "POST", url, {"member_id": self.ann, "held_by": 1, "amount": "x"})
        self.refused(403, "POST", url, {"member_id": self.ann, "held_by": 1}, who=self.ann)
        self.refused(404, "POST", "/trips/99/deposits", {"member_id": self.ann, "held_by": 1})
        self.refused(400, "PUT", f"/trips/{self.walk}/leader", {"member_id": "x"})
        self.refused(403, "POST", f"/trips/{self.walk}/kit/take", {"name": "Helmet", "count": 1,
                                                                     "member_id": self.bob}, who=self.ann)
        self.refused(404, "POST", f"/trips/{self.walk}/kit/take", {"name": "Boots", "count": 1}, who=self.ann)
        self.assertEqual(self.new(), [])

    def test_a_call_that_changes_nothing_adds_none(self):
        self.ok("POST", f"/trips/{self.walk}/kit/take", {"name": "Helmet", "count": 0}, who=self.ann)
        self.assertEqual(self.new(), [])

    def test_filter(self):
        self.refused(409, "POST", f"/trips/{self.walk}/deposits", {"member_id": self.eve, "held_by": 1})
        self.ok("POST", f"/trips/{self.walk}/deposits", {"member_id": self.ann, "held_by": 1, "amount": "5"})
        other = self.trip()
        self.refused(409, "PUT", f"/trips/{other}/leader", {"member_id": self.ann})
        everything = self.log()
        refused = self.log("?refused=1")
        done = self.log("?refused=0")
        self.assertEqual(refused, [e for e in everything if e["refused"] is not None])
        self.assertEqual(done, [e for e in everything if e["refused"] is None])
        self.assertEqual(len(refused), 2)
        self.assertEqual([e["trip_id"] for e in self.log(f"?refused=1&trip_id={self.walk}")], [self.walk])
        self.assertEqual([e["trip_id"] for e in self.log(f"?trip_id={other}&refused=1")], [other])
        self.assertEqual([e["action"] for e in self.log(f"?refused=0&trip_id={other}")], ["created a trip"])
        for bad in ("2", "", "yes", "1&refused=1", "true"):
            with self.subTest(bad=bad):
                message = self.refused(400, "GET", f"/log?refused={bad}")
                self.assertTrue(message)
        self.refused(403, "GET", "/log?refused=1", who=self.ann)

    def test_export_carries_them_and_old_exports_load(self):
        self.refused(409, "POST", f"/trips/{self.walk}/deposits", {"member_id": self.eve, "held_by": 1})
        export = self.ok("GET", "/export")
        self.assertEqual([e["refused"] is not None for e in export["log"]][-1:], [True])
        old = json.loads(json.dumps(export))
        for entry in old["log"]:
            entry.pop("refused", None)
        fresh = self.data / "fresh"
        fresh.mkdir()
        source = self.data / "old.json"
        source.write_text(json.dumps(old))
        self.data = fresh
        self.set_time("2027-04-01T12:00:00Z")
        self.open(IMPORT_FILE=str(source))
        log = self.log()
        self.assertEqual(len(log), len(export["log"]))
        self.assertTrue(all(entry["refused"] is None for entry in log))
        self.assertEqual(self.log("?refused=0"), log)
        self.assertEqual(self.log("?refused=1"), [])

    def test_forgetting_removes_the_name_from_a_message(self):
        people = [{"member_id": self.bob}, {"member_id": self.eve}]
        message = self.refused(409, "POST", f"/trips/{self.walk}/signups", {"people": people, "all_or_none": True})
        self.assertIn("Eve Poe", message)
        self.ok("DELETE", f"/members/{self.eve}")
        self.ok("POST", f"/members/{self.eve}/forget")
        self.assertNotIn("Eve", json.dumps(self.log()))
        self.assertIn("Former member", self.log("?refused=1")[0]["refused"])

if __name__ == "__main__":
    unittest.main()
