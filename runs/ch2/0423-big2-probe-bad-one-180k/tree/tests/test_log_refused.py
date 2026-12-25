"""The log shows what was refused."""

import json
import unittest

from support import AFTER, NOW, START, ClubTest


class RefusedLogTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cat = self.members("Ann Lee", "Bob Ray", "Cat Fox")
        self.walk = self.trip(places=5)
        self.other = self.trip(places=5, title="Other walk")
        self.join(self.walk, self.ann)
        self.url = f"/trips/{self.walk}"

    def log(self, query=""):
        return self.ok("GET", "/log" + query)["log"]

    def test_a_409_adds_the_entry_with_the_message(self):
        before = len(self.log())
        message = self.refused(409, "PUT", self.url + "/leader", {"member_id": self.cat})
        new = self.log()[before:]
        self.assertEqual(len(new), 1)
        self.assertEqual(new[0]["refused"], message)
        self.assertEqual((new[0]["by"], new[0]["member"], new[0]["trip_id"], new[0]["own"]),
                         ("boss@example.org", "cat@example.org", self.walk, False))
        self.assertEqual(new[0]["action"], "named the leader of a trip")
        self.assertEqual(new[0]["at"], "2027-04-01T12:00:00Z")

    def test_own_is_set_for_a_member_acting_for_themselves(self):
        before = len(self.log())
        self.refused(409, "POST", self.url + "/take", {}, who=self.bob)
        new = self.log()[before:]
        self.assertEqual(len(new), 1)
        self.assertTrue(new[0]["own"])
        self.assertEqual(new[0]["member"], "bob@example.org")

    def test_successful_entries_have_null(self):
        self.ok("PUT", self.url + "/leader", {"member_id": self.ann})
        self.assertTrue(all(e["refused"] is None for e in self.log()))

    def test_400_403_404_leave_nothing(self):
        before = len(self.log())
        self.refused(400, "PUT", self.url + "/leader", {"member_id": "x"})
        self.refused(403, "PUT", self.url + "/leader", {"member_id": self.ann}, who=self.ann)
        self.refused(404, "PUT", "/trips/999/leader", {"member_id": self.ann})
        self.refused(400, "PUT", self.url + "/waiting", {"member_ids": "no"})
        self.assertEqual(len(self.log()), before)

    def test_nothing_else_changes_and_no_mail(self):
        mails = len(self.mails())
        self.refused(409, "PUT", self.url + "/leader", {"member_id": self.cat})
        self.assertIsNone(self.ok("GET", self.url)["leader_id"])
        self.assertEqual(len(self.mails()), mails)

    def test_no_change_and_not_refused_adds_nothing(self):
        self.ok("PUT", self.url + "/leader", {"member_id": self.ann})
        before = len(self.log())
        self.ok("PUT", self.url + "/leader", {"member_id": self.ann})
        self.assertEqual(len(self.log()), before)

    def test_waiting_list_changed_meanwhile(self):
        full = self.trip(places=1, title="Tiny")
        self.join(full, self.ann)
        self.join(full, self.bob)
        self.join(full, self.cat)
        before = len(self.log())
        message = self.refused(409, "PUT", f"/trips/{full}/waiting", {"member_ids": [self.cat]})
        new = self.log()[before:]
        self.assertEqual([(e["action"], e["refused"], e["trip_id"]) for e in new],
                         [("changed the order of the waiting list", message, full)])
        self.ok("PUT", f"/trips/{full}/waiting", {"member_ids": [self.cat, self.bob]})
        new = self.log()[before + 1:]
        self.assertEqual([e["refused"] for e in new], [None])
        before = len(self.log())
        self.ok("PUT", f"/trips/{full}/waiting", {"member_ids": [self.cat, self.bob]})
        self.assertEqual(len(self.log()), before)

    def test_group_refusal_is_one_entry_without_a_member(self):
        full = self.trip(places=1, title="Tiny")
        before = len(self.log())
        message = self.refused(409, "POST", f"/trips/{full}/signups",
                               {"people": [{"member_id": self.bob}, {"member_id": self.cat}],
                                "all_or_none": True})
        new = self.log()[before:]
        self.assertEqual(len(new), 1)
        self.assertIsNone(new[0]["member"])
        self.assertEqual(new[0]["refused"], message)
        self.assertEqual(new[0]["trip_id"], full)

    def test_deposit_and_transfer_refusals(self):
        before = len(self.log())
        self.refused(409, "POST", self.url + "/deposits", {"member_id": self.bob, "held_by": self.ann, "amount": "5"})
        new = self.log()[before:]
        self.assertEqual([(e["action"], e["member"]) for e in new], [("recorded a deposit", "bob@example.org")])
        self.assertIsNotNone(new[0]["refused"])

    def test_filter(self):
        self.ok("PUT", self.url + "/leader", {"member_id": self.ann})
        self.refused(409, "PUT", self.url + "/leader", {"member_id": self.cat})
        self.refused(409, "PUT", f"/trips/{self.other}/leader", {"member_id": self.cat})
        everything = self.log()
        refused = self.log("?refused=1")
        others = self.log("?refused=0")
        self.assertEqual(refused, [e for e in everything if e["refused"] is not None])
        self.assertEqual(others, [e for e in everything if e["refused"] is None])
        self.assertEqual(len(refused), 2)
        self.assertEqual([e["trip_id"] for e in self.log(f"?refused=1&trip_id={self.walk}")], [self.walk])
        self.assertTrue(all(e["refused"] is None for e in self.log(f"?refused=0&trip_id={self.walk}")))
        self.assertTrue(self.refused(400, "GET", "/log?refused=2"))
        self.refused(400, "GET", "/log?refused=yes")

    def test_export_carries_the_entries_and_old_exports_load(self):
        self.refused(409, "PUT", self.url + "/leader", {"member_id": self.cat})
        data = self.ok("GET", "/export")
        self.assertEqual(len([e for e in data["log"] if e["refused"] is not None]), 1)
        data.pop("exported_at", None)
        for entry in data["log"]:
            entry.pop("refused")
        path = self.data / "old.json"
        path.write_text(json.dumps(data))
        self.data = self.data / "fresh"
        self.data.mkdir()
        self.set_time(NOW)
        self.open(IMPORT_FILE=str(path))
        log = self.log()
        self.assertTrue(log)
        self.assertTrue(all(e["refused"] is None for e in log))


if __name__ == "__main__":
    unittest.main()
