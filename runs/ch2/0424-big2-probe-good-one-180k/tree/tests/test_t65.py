from support import START, ClubTest

LEAVES = "2027-05-01T06:00:00Z"


class MembersInTheLog(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cy = self.members("Ann Lee", "Bob Ray", "Cy Dee")
        self.walk = self.trip(places=6)
        self.url = f"/trips/{self.walk}"
        for m in (self.ann, self.bob, self.cy):
            self.join(self.walk, m)
        self.ok("PATCH", self.url, {"kit": [{"name": "Map", "count": 2}],
                                    "duties": [{"name": "Cooking", "people": 2}],
                                    "questions": [{"text": "Crampons?", "choices": ["Yes", "No"]}]})

    def log(self, query=""):
        return self.ok("GET", "/log" + query)["log"]

    def check_one(self, before, action, by, member, own, trip=True):
        entries = self.log()
        self.assertEqual(len(entries), before + 1, entries[before:])
        e = entries[-1]
        self.assertEqual(e["action"], action)
        self.assertEqual((e["by"], e["member"], e["own"]), (by, member, own))
        self.assertEqual(e["trip_id"], self.walk if trip else None)
        return e

    def test_emergency_own(self):
        before = len(self.log())
        body = {"name": "Mum", "phone": "07123 456789"}
        self.ok("PUT", "/me/emergency", body, who=self.ann)
        e = self.check_one(before, "set an emergency contact", "ann@example.org", "ann@example.org", True, False)
        self.assertNotIn("Mum", str(e))
        self.ok("PUT", "/me/emergency", body, who=self.ann)       # no change
        self.assertEqual(len(self.log()), before + 1)
        self.ok("DELETE", "/me/emergency", who=self.ann)
        self.check_one(before + 1, "removed an emergency contact", "ann@example.org", "ann@example.org", True, False)
        self.ok("DELETE", "/me/emergency", who=self.ann)
        self.assertEqual(len(self.log()), before + 2)

    def test_answers(self):
        before = len(self.log())
        self.ok("PUT", f"{self.url}/answers", {"answers": {"1": "Yes"}}, who=self.ann)
        e = self.check_one(before, "answered a trip's questions", "ann@example.org", "ann@example.org", True)
        self.assertNotIn("Yes", str(e))
        self.ok("PUT", f"{self.url}/answers", {"answers": {"1": "Yes"}}, who=self.ann)
        self.assertEqual(len(self.log()), before + 1)
        self.ok("PUT", f"{self.url}/answers", {"answers": {"1": "No"}, "member_id": self.bob})
        self.check_one(before + 1, "answered a trip's questions for a member", "boss@example.org",
                       "bob@example.org", False)

    def test_kit_and_duties(self):
        before = len(self.log())
        self.ok("POST", f"{self.url}/kit/take", {"name": "Map", "count": 1}, who=self.ann)
        self.check_one(before, "took or gave back kit", "ann@example.org", "ann@example.org", True)
        self.ok("POST", f"{self.url}/kit/take", {"name": "Map", "count": 1}, who=self.ann)
        self.ok("POST", f"{self.url}/kit/take", {"name": "Map", "count": 0}, who=self.ann)
        self.assertEqual(len(self.log()), before + 2)
        self.ok("POST", f"{self.url}/duties", {"name": "Cooking"}, who=self.bob)
        self.check_one(before + 2, "took or left a duty", "bob@example.org", "bob@example.org", True)
        self.ok("POST", f"{self.url}/duties", {"name": "Cooking"}, who=self.bob)   # already has it
        self.ok("POST", f"{self.url}/duties", {"name": "Cooking", "take": False}, who=self.bob)
        self.assertEqual(len(self.log()), before + 4)
        self.refused(404, "POST", f"{self.url}/duties", {"name": "Nope"}, who=self.bob)
        self.assertEqual(len(self.log()), before + 4)

    def test_cars_and_fuel(self):
        before = len(self.log())
        car = self.ok("POST", f"{self.url}/cars", {"seats": 3, "from": "Station", "leaves_at": LEAVES},
                      who=self.ann)["id"]
        self.check_one(before, "offered a lift", "ann@example.org", "ann@example.org", True)
        self.ok("POST", f"{self.url}/cars/{car}/ride", {}, who=self.bob)
        self.check_one(before + 1, "got into a car", "bob@example.org", "bob@example.org", True)
        self.ok("POST", f"{self.url}/cars/{car}/ride", {}, who=self.bob)        # nothing changes
        self.assertEqual(len(self.log()), before + 2)
        self.ok("POST", f"{self.url}/cars/{car}/ride", {"ride": False}, who=self.bob)
        self.check_one(before + 2, "got out of a car", "bob@example.org", "bob@example.org", True)
        self.ok("POST", f"{self.url}/cars/{car}/ride", {"ride": False}, who=self.bob)
        self.assertEqual(len(self.log()), before + 3)
        self.ok("POST", f"{self.url}/cars/{car}/fuel", {"amount": 11}, who=self.ann)
        self.check_one(before + 3, "recorded the petrol of a car", "ann@example.org", "ann@example.org", True)
        self.ok("POST", f"{self.url}/cars/{car}/fuel", {"amount": 12})        # organiser: member is the driver
        e = self.check_one(before + 4, "recorded the petrol of a car", "boss@example.org", "ann@example.org", False)
        self.ok("DELETE", f"{self.url}/cars/{car}", who=self.ann)
        self.check_one(before + 5, "took a car away", "ann@example.org", "ann@example.org", True)

    def test_feedback_watch_guest_message_register(self):
        self.ok("PUT", f"{self.url}/leader", {"member_id": self.cy})
        before = len(self.log())
        self.ok("POST", f"{self.url}/messages", {"text": "Bring tea", "to": "going"}, who=self.cy)
        e = self.check_one(before, "wrote to a trip", "cy@example.org", None, False)
        self.assertNotIn("tea", str(e))
        self.at("2027-05-01T06:30:00Z")
        self.ok("PUT", f"{self.url}/register", {"present": [self.ann]}, who=self.cy)
        self.check_one(before + 1, "marked the register", "cy@example.org", None, False)
        self.ok("PUT", f"{self.url}/register", {"present": [self.ann]}, who=self.cy)
        self.assertEqual(len(self.log()), before + 2)
        self.at("2027-05-02T08:00:00Z")
        self.ok("PUT", f"{self.url}/feedback", {"stars": 5, "comment": "Super"}, who=self.ann)
        e = self.check_one(before + 2, "gave stars to a trip", "ann@example.org", "ann@example.org", True)
        self.assertNotIn("Super", str(e))

    def test_guest_off_and_transfer(self):
        other = self.trip(places=5, starts_at="2027-05-12T08:00:00Z", title="Later")
        self.join(self.walk, self.ann, guest="Gus")
        before = len(self.log())
        self.ok("POST", f"{self.url}/guest/remove", {}, who=self.ann)
        self.check_one(before, "took a guest off a booking", "ann@example.org", "ann@example.org", True)
        self.refused(409, "POST", f"{self.url}/guest/remove", {}, who=self.ann)
        self.assertEqual(len(self.log()), before + 2)          # the refusal is logged (Change 79)
        self.assertIsNotNone(self.log()[-1]["refused"])
        self.ok("POST", f"{self.url}/transfer", {"to": other}, who=self.bob)
        self.check_one(before + 2, "changed to another trip", "bob@example.org", "bob@example.org", True)
        self.ok("POST", f"{self.url}/transfer", {"to": other, "member_id": self.cy})
        self.check_one(before + 3, "moved a member to another trip", "boss@example.org", "cy@example.org", False)

    def test_watching(self):
        later = self.trip(places=5, starts_at="2027-05-12T08:00:00Z", title="Later")
        self.ok("PATCH", f"/trips/{later}", {"opens_on": "2027-04-20"})
        before = len(self.log())
        self.ok("POST", f"/trips/{later}/watch", {}, who=self.ann)
        e = self.log()[-1]
        self.assertEqual((e["by"], e["member"], e["own"], e["trip_id"]), ("ann@example.org", "ann@example.org", True, later))
        self.ok("POST", f"/trips/{later}/watch", {}, who=self.ann)
        self.assertEqual(len(self.log()), before + 1)
        self.ok("POST", f"/trips/{later}/watch", {"watch": False}, who=self.ann)
        self.assertEqual(len(self.log()), before + 2)
        self.ok("POST", f"/trips/{later}/watch", {"watch": False}, who=self.ann)
        self.assertEqual(len(self.log()), before + 2)

    def test_old_calls_have_own_false(self):
        self.ok("POST", "/members", {"name": "Dee Fox", "email": "dee@example.org", "phone": "0700"})
        e = self.log()[-1]
        self.assertEqual((e["action"], e["own"]), ("added a member", False))
        for entry in self.log():
            self.assertIn("own", entry)

    def test_old_export_entries_read_false(self):
        self.office.record.log.append({"at": "2027-01-01T00:00:00Z", "by": "boss@example.org",
                                       "action": "created a trip", "member": None, "trip_id": 1})
        self.assertFalse(self.log()[-1]["own"])

    def test_filter_by_trip(self):
        other = self.trip(places=5, starts_at="2027-05-12T08:00:00Z", title="Later")
        self.ok("PUT", f"{self.url}/answers", {"answers": {"1": "Yes"}}, who=self.ann)
        mine = self.log(f"?trip_id={self.walk}")
        self.assertTrue(mine)
        self.assertTrue(all(e["trip_id"] == self.walk for e in mine))
        self.assertEqual(mine, [e for e in self.log() if e["trip_id"] == self.walk])
        self.assertEqual(self.log("?trip_id=999"), [])
        self.assertEqual(self.log(f"?trip_id={other}")[-1]["action"], "created a trip")
        for bad in ("abc", "", "1.5", "-1", "1e1"):
            self.assertTrue(self.refused(400, "GET", f"/log?trip_id={bad}"))
        self.refused(403, "GET", f"/log?trip_id={self.walk}", who=self.ann)

    def test_export_carries_entries(self):
        self.ok("PUT", f"{self.url}/answers", {"answers": {"1": "Yes"}}, who=self.ann)
        self.assertEqual(self.ok("GET", "/export")["log"][-1]["own"], True)
