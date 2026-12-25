import json

from support import ClubTest, START


class RefusedInTheLog(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cy = self.members("Ann Lee", "Bob Ray", "Cy Dee")
        self.walk = self.trip(places=2)
        self.url = f"/trips/{self.walk}"
        self.join(self.walk, self.ann)

    def log(self, query=""):
        return self.ok("GET", "/log" + query)["log"]

    def last_refused(self, before):
        entries = self.log()
        self.assertEqual(len(entries), before + 1, entries[before:])
        self.assertIsNotNone(entries[-1]["refused"])
        return entries[-1]

    def test_old_entries_have_null(self):
        self.assertTrue(all(e["refused"] is None for e in self.log()))

    def test_leader_refused(self):
        before = len(self.log())
        status, reply = self.call("PUT", f"{self.url}/leader", {"member_id": self.bob})
        self.assertEqual(status, 409)
        entry = self.last_refused(before)
        self.assertEqual(entry["refused"], reply["message"])
        self.assertEqual((entry["action"], entry["member"], entry["trip_id"], entry["by"], entry["own"]),
                         ("named a leader", "bob@example.org", self.walk, "boss@example.org", False))

    def test_bad_value_403_404_leave_nothing(self):
        before = len(self.log())
        self.refused(400, "PUT", f"{self.url}/leader", {"member_id": "x"})
        self.refused(403, "PUT", f"{self.url}/leader", {"member_id": self.ann}, who=self.ann)
        self.refused(404, "PUT", "/trips/99/leader", {"member_id": self.ann})
        self.refused(400, "POST", f"{self.url}/duties", {"name": ""}, who=self.ann)
        self.assertEqual(len(self.log()), before)

    def test_kit_refused_by_the_member(self):
        self.ok("PATCH", self.url, {"kit": [{"name": "Rope", "count": 1}]})
        before = len(self.log())
        self.join(self.walk, self.bob)
        before = len(self.log())
        self.assertEqual(self.call("POST", f"{self.url}/kit/take", {"name": "Rope", "count": 1}, who=self.cy)[0], 409)
        entry = self.last_refused(before)
        self.assertEqual((entry["by"], entry["member"], entry["own"]), ("cy@example.org", "cy@example.org", True))

    def test_no_change_no_refusal_adds_nothing(self):
        before = len(self.log())
        self.ok("PUT", f"{self.url}/leader", {"member_id": None})
        self.assertEqual(len(self.log()), before)

    def test_refused_sends_no_mail(self):
        self.refused(409, "PUT", f"{self.url}/leader", {"member_id": self.bob})
        self.assertEqual(self.mails("leader_named"), [])

    def test_deposit_refused(self):
        before = len(self.log())
        self.refused(409, "POST", f"{self.url}/deposits", {"member_id": self.cy, "held_by": self.ann, "amount": "5"})
        entry = self.last_refused(before)
        self.assertEqual((entry["action"], entry["member"]), ("recorded a deposit", "cy@example.org"))

    def test_register_too_early(self):
        before = len(self.log())
        self.refused(409, "PUT", f"{self.url}/register", {"present": [self.ann]})
        entry = self.last_refused(before)
        self.assertEqual(entry["action"], "marked the register")

    def test_group_refusal_is_one_entry_without_member(self):
        self.join(self.walk, self.bob)
        before = len(self.log())
        self.refused(409, "POST", f"{self.url}/signups", {"people": [{"member_id": self.cy}], "all_or_none": True})
        entry = self.last_refused(before)
        self.assertIsNone(entry["member"])
        self.assertEqual(entry["action"], "signed up a member")

    def test_take_refused(self):
        before = len(self.log())
        self.refused(409, "POST", f"{self.url}/take", {}, who=self.cy)
        entry = self.last_refused(before)
        self.assertEqual((entry["action"], entry["own"]), ("took a place that was given", True))

    def test_move_refused_and_waiting_changed(self):
        other = self.trip(places=2, starts_at="2027-05-12T08:00:00Z", title="Later")
        before = len(self.log())
        self.refused(409, "POST", f"{self.url}/transfer", {"to": other}, who=self.cy)
        self.last_refused(before)
        before = len(self.log())
        self.refused(409, "PUT", f"{self.url}/waiting", {"member_ids": [self.cy]})
        self.assertEqual(self.last_refused(before)["action"], "put the waiting list in a new order")

    def test_filter(self):
        self.refused(409, "PUT", f"{self.url}/leader", {"member_id": self.bob})
        self.ok("PUT", f"{self.url}/leader", {"member_id": self.ann})
        everything = self.log()
        refused = self.log("?refused=1")
        done = self.log("?refused=0")
        self.assertEqual([e for e in everything if e["refused"] is not None], refused)
        self.assertEqual([e for e in everything if e["refused"] is None], done)
        self.assertEqual(len(refused), 1)
        self.assertEqual(self.log(f"?refused=1&trip_id={self.walk}"), refused)
        self.assertEqual(self.log("?refused=1&trip_id=999"), [])

    def test_bad_filter(self):
        for bad in ("", "2", "yes", "true", "-1"):
            status, reply = self.call("GET", f"/log?refused={bad}")
            self.assertEqual(status, 400)
            self.assertTrue(reply["message"])

    def test_export_and_old_export(self):
        self.refused(409, "PUT", f"{self.url}/leader", {"member_id": self.bob})
        export = self.ok("GET", "/export")
        self.assertEqual(len([e for e in export["log"] if e["refused"]]), 1)
        for entry in export["log"]:
            entry.pop("refused", None)
        source = self.data / "old.json"
        source.write_text(json.dumps(export))
        fresh = self.data / "fresh"
        fresh.mkdir()
        self.data = fresh
        self.set_time("2027-04-01T12:00:00Z")
        self.open(IMPORT_FILE=str(source))
        self.assertTrue(all(e["refused"] is None for e in self.log()))
