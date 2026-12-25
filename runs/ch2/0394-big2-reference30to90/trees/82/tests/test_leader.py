"""A leader for each trip: naming one, what members see, the mails, the sheet and the log."""

import json
import unittest

from support import AFTER, ClubTest


class LeaderTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cat = self.members("Ann Lee", "Bob Ray", "Cat Poe")
        self.walk = self.trip()
        for member in (self.ann, self.bob):
            self.join(self.walk, member)

    def name(self, member, who=1, trip=None):
        return self.call("PUT", f"/trips/{trip or self.walk}/leader", {"member_id": member}, who=who)

    def leader(self, who=1):
        trip = self.ok("GET", f"/trips/{self.walk}", who=who)
        return trip["leader_id"], trip["leader_name"]

    def test_no_leader_at_first(self):
        self.assertEqual(self.leader(), (None, None))
        listed = self.ok("GET", "/trips")["trips"][0]
        self.assertEqual((listed["leader_id"], listed["leader_name"]), (None, None))

    def test_name_and_clear(self):
        self.assertEqual(self.name(self.ann)[0], 200)
        self.assertEqual(self.leader(), (self.ann, "Ann Lee"))
        listed = self.ok("GET", "/trips", who=self.bob)["trips"][0]
        self.assertEqual((listed["leader_id"], listed["leader_name"]), (self.ann, "Ann L."))
        self.assertEqual(self.leader(who=self.ann), (self.ann, "Ann Lee"))
        self.assertEqual(self.name(None)[0], 200)
        self.assertEqual(self.leader(), (None, None))

    def test_refusals(self):
        self.assertEqual(self.name(self.ann, who=self.bob)[0], 403)
        self.assertEqual(self.call("PUT", "/trips/99/leader", {"member_id": None})[0], 404)
        for body in ({}, {"member_id": "1"}, {"member_id": 1.5}, {"member_id": True}, {"member_id": [1]}):
            status, reply = self.call("PUT", f"/trips/{self.walk}/leader", body)
            self.assertEqual(status, 400, body)
            self.assertTrue(reply["message"])
        status, reply = self.name(self.cat)
        self.assertEqual(status, 409)
        self.assertTrue(reply["message"])
        self.assertEqual(self.name(999)[0], 409)
        self.assertEqual(self.leader(), (None, None))

    def test_no_change_when_cancelled_or_started(self):
        self.name(self.ann)
        self.ok("POST", f"/trips/{self.walk}/cancel")
        self.assertEqual(self.name(self.bob)[0], 409)
        self.assertEqual(self.name(None)[0], 409)
        self.assertEqual(self.leader(), (self.ann, "Ann Lee"))
        self.ok("POST", f"/trips/{self.walk}/restore")
        self.assertEqual(self.leader()[0], self.ann)
        self.set_time(AFTER)
        self.assertEqual(self.name(self.bob)[0], 409)

    def test_mails(self):
        self.name(self.ann)
        self.assertEqual(self.mailed("leader_named"), ["ann"])
        self.assertIn("Peak walk", self.mails("leader_named")[0]["subject"])
        self.name(self.ann)                      # same leader: nothing
        self.name(self.bob)                      # the old one is not told
        self.assertEqual(self.mailed("leader_named"), ["ann", "bob"])
        self.name(None)
        self.assertEqual(self.mailed("leader_named"), ["ann", "bob"])
        self.assertEqual(self.mails("leader_gone"), [])

    def test_organiser_naming_themself_gets_no_mail(self):
        self.join(self.walk, 1)
        self.name(1)
        self.assertEqual(self.leader()[0], 1)
        self.assertEqual(self.mails("leader_named"), [])
        self.assertEqual(self.ok("GET", "/log")["log"][-1]["action"], "named a trip's leader")

    def test_leader_who_drops_out_stops_leading(self):
        self.name(self.ann)
        self.leave(self.walk, self.ann)
        self.assertEqual(self.leader(), (None, None))
        gone = self.mails("leader_gone")
        self.assertEqual([m["to"] for m in gone], ["boss@example.org"])
        self.assertIn("Ann Lee", gone[0]["body"])
        self.assertIn("Peak walk", gone[0]["body"])

    def test_leader_dropped_by_organiser_or_removed(self):
        self.name(self.ann)
        self.ok("POST", f"/trips/{self.walk}/dropout", {"member_id": self.ann})
        self.assertEqual(self.leader()[0], None)
        self.name(self.bob)
        self.ok("DELETE", f"/members/{self.bob}")
        self.assertEqual(self.leader()[0], None)
        self.assertEqual(len(self.mails("leader_gone")), 2)

    def test_cancelled_trip_keeps_leader_and_restores_it(self):
        self.name(self.ann)
        self.ok("POST", f"/trips/{self.walk}/cancel")
        self.assertEqual(self.leader()[0], self.ann)
        self.ok("POST", f"/trips/{self.walk}/restore")
        self.assertEqual(self.leader()[0], self.ann)
        self.assertEqual(self.mails("leader_gone"), [])

    def test_leader_removed_while_cancelled_is_gone_on_restore(self):
        self.name(self.ann)
        self.ok("POST", f"/trips/{self.walk}/cancel")
        self.ok("DELETE", f"/members/{self.ann}")
        self.assertEqual(self.mails("leader_gone"), [])
        self.ok("POST", f"/trips/{self.walk}/restore")
        self.assertEqual(self.leader()[0], None)
        self.assertEqual(len(self.mails("leader_gone")), 1)

    def test_sheet_for_the_leader(self):
        self.refused(403, "GET", f"/trips/{self.walk}/sheet", who=self.ann)
        self.name(self.ann)
        self.ok("PUT", f"/trips/{self.walk}/rooms", {"rooms": [{"name": "Oak", "beds": 2}]})
        text = self.ok("GET", f"/trips/{self.walk}/sheet", who=self.ann)["text"]
        self.assertIn("Ann Lee, Oak\nBob R., ", text)
        self.refused(403, "GET", f"/trips/{self.walk}/sheet", who=self.bob)
        self.refused(403, "GET", "/trips/99/sheet", who=self.ann)
        self.assertIn("Bob Ray", self.ok("GET", f"/trips/{self.walk}/sheet")["text"])

    def test_sheet_while_rooms_held(self):
        self.ok("PUT", f"/trips/{self.walk}/rooms", {"rooms": [{"name": "Oak", "beds": 2}]})
        self.ok("POST", f"/trips/{self.walk}/cabins/hold")
        self.name(self.ann)
        text = self.ok("GET", f"/trips/{self.walk}/sheet", who=self.ann)["text"]
        self.assertIn("Ann Lee, no room\nBob R., no room\n", text)

    def test_log(self):
        self.name(self.ann)
        self.name(self.ann)                       # nothing changed
        self.name(self.cat)                       # refused with 409: logged as refused (Change 79)
        self.name(self.bob, who=self.ann)         # refused with 403: nothing
        self.name(None)
        self.name(None)                           # nothing changed
        entries = [e for e in self.ok("GET", "/log")["log"] if "leader" in e["action"]]
        self.assertEqual([(e["by"], e["member"], e["trip_id"]) for e in entries],
                         [("boss@example.org", "ann@example.org", self.walk),
                          ("boss@example.org", "cat@example.org", self.walk),
                          ("boss@example.org", "ann@example.org", self.walk)])
        self.assertEqual([e["refused"] is not None for e in entries], [False, True, False])
        self.assertEqual(set(entries[0]), {"at", "by", "action", "member", "trip_id", "own", "refused"})

    def test_export_and_old_export(self):
        self.name(self.ann)
        export = self.ok("GET", "/export")
        self.assertEqual(export["trips"][0]["leader_id"], self.ann)
        old = json.loads(json.dumps(export))
        for trip in old["trips"]:
            del trip["leader_id"]
        self.open()
        from club.records import ClubRecord
        record = ClubRecord.from_dict(old)
        self.assertIsNone(record.trips[self.walk].leader_id)
        self.assertEqual(ClubRecord.from_dict(export).trips[self.walk].leader_id, self.ann)


if __name__ == "__main__":
    unittest.main()
