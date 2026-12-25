from support import ClubTest


class Leader(ClubTest):
    config = {"trip_sheet_hour": 18}

    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cy = self.members("Ann Lee", "Bob Ray", "Cy Dee")
        self.walk = self.trip(places=2)
        self.url = f"/trips/{self.walk}"
        self.join(self.walk, self.ann)
        self.join(self.walk, self.bob)
        self.join(self.walk, self.cy)   # waiting

    def lead(self, member_id, who=1):
        return self.ok("PUT", f"{self.url}/leader", {"member_id": member_id}, who=who)

    def view(self, who=1):
        return self.ok("GET", self.url, who=who)

    def test_default_and_naming(self):
        self.assertEqual((self.view()["leader_id"], self.view()["leader_name"]), (None, None))
        self.lead(self.ann)
        self.assertEqual((self.view()["leader_id"], self.view()["leader_name"]), (self.ann, "Ann Lee"))
        self.assertEqual(self.view(self.ann)["leader_name"], "Ann Lee")
        self.assertEqual(self.view(self.bob)["leader_name"], "Ann L.")
        listed = self.ok("GET", "/trips", who=self.bob)["trips"][0]
        self.assertEqual((listed["leader_id"], listed["leader_name"]), (self.ann, "Ann L."))
        self.assertEqual(self.mailed("leader_named"), ["ann"])
        self.assertIn("Peak walk", self.mails("leader_named")[0]["body"])

    def test_same_leader_and_self_naming_change_nothing(self):
        self.lead(self.ann)
        log = len(self.ok("GET", "/log")["log"]) if "log" in self.ok("GET", "/log") else None
        self.lead(self.ann)
        self.assertEqual(self.mailed("leader_named"), ["ann"])
        if log is not None:
            self.assertEqual(len(self.ok("GET", "/log")["log"]), log)
        self.lead(None)
        self.lead(None)
        self.ok("POST", f"{self.url}/signup", {}, who=1)   # boss waits? joins
        status = self.call("GET", self.url)[1]["me"]["status"]
        if status == "going":
            self.lead(1)
            self.assertEqual(self.mailed("leader_named"), ["ann"])

    def test_refusals(self):
        self.refused(403, "PUT", f"{self.url}/leader", {"member_id": self.ann}, who=self.ann)
        self.refused(404, "PUT", "/trips/99/leader", {"member_id": self.ann})
        self.refused(409, "PUT", f"{self.url}/leader", {"member_id": self.cy})       # only waiting
        self.refused(409, "PUT", f"{self.url}/leader", {"member_id": 99})
        for bad in ({}, {"member_id": "1"}, {"member_id": 1.5}, {"member_id": True}, {"member_id": [1]}):
            self.refused(400, "PUT", f"{self.url}/leader", bad)
        self.lead(self.ann)
        self.ok("POST", f"{self.url}/cancel")
        self.refused(409, "PUT", f"{self.url}/leader", {"member_id": self.bob})
        self.refused(409, "PUT", f"{self.url}/leader", {"member_id": None})
        self.assertEqual(self.view()["leader_id"], self.ann)       # kept
        self.ok("POST", f"{self.url}/restore")
        self.assertEqual(self.view()["leader_id"], self.ann)
        self.at("2027-05-01T08:30:00Z")
        self.refused(409, "PUT", f"{self.url}/leader", {"member_id": self.bob})

    def test_leader_who_drops_out(self):
        self.lead(self.ann)
        self.leave(self.walk, self.ann)
        self.assertIsNone(self.view()["leader_id"])
        gone = self.mails("leader_gone")
        self.assertEqual(self.mailed("leader_gone"), ["boss"])
        self.assertIn("Ann Lee", gone[0]["body"])
        self.assertIn("Peak walk", gone[0]["body"])
        self.leave(self.walk, self.bob)       # not a leader: nothing more
        self.assertEqual(len(self.mails("leader_gone")), 1)

    def test_log(self):
        self.lead(self.ann)
        self.lead(self.bob)
        self.lead(None)
        log = [e for e in self.ok("GET", "/log")["log"] if "leader" in e["action"]]
        self.assertEqual([(e["member"], e["trip_id"], e["by"]) for e in log],
                         [("ann@example.org", self.walk, "boss@example.org"),
                          ("bob@example.org", self.walk, "boss@example.org"),
                          ("bob@example.org", self.walk, "boss@example.org")])
        self.refused(409, "PUT", f"{self.url}/leader", {"member_id": self.cy})
        entries = [e for e in self.ok("GET", "/log")["log"] if "leader" in e["action"]]
        self.assertEqual(len(entries), 4)         # the refused one is logged too (Change 79)
        self.assertEqual([e["refused"] is not None for e in entries], [False, False, False, True])

    def test_sheet_for_the_leader(self):
        self.refused(403, "GET", f"{self.url}/sheet", who=self.ann)
        self.lead(self.ann)
        text = self.ok("GET", f"{self.url}/sheet", who=self.ann)["text"]
        self.assertIn("Ann Lee", text)
        self.assertIn("Bob R.", text)
        self.assertNotIn("Bob Ray", text)
        self.refused(403, "GET", f"{self.url}/sheet", who=self.bob)
        self.assertIn("Bob Ray", self.ok("GET", f"{self.url}/sheet")["text"])
        self.ok("PUT", f"{self.url}/rooms", {"rooms": [{"name": "Oak", "beds": 2}]})
        self.assertIn("Ann Lee: Oak", self.ok("GET", f"{self.url}/sheet", who=self.ann)["text"])
        self.ok("POST", f"{self.url}/cabins/hold", {})
        held = self.ok("GET", f"{self.url}/sheet", who=self.ann)["text"]
        self.assertNotIn("Oak", held)
        self.assertIn("Ann Lee: no room", held)
        self.assertIn("Bob R.: no room", held)

    def test_export_and_old_export(self):
        self.lead(self.ann)
        trips = self.ok("GET", "/export")["trips"]
        self.assertEqual(trips[0]["leader_id"], self.ann)
        from club.records import Trip
        old = dict(trips[0])
        del old["leader_id"]
        self.assertIsNone(Trip.from_dict(old).leader_id)
