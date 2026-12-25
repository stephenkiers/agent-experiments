import json

from support import ClubTest


class Register(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cy, self.dan = self.members("Ann Lee", "Bob Ray", "Cy Dee", "Dan Fox")
        self.walk = self.trip(places=4)
        self.url = f"/trips/{self.walk}"
        self.join(self.walk, self.ann)
        self.join(self.walk, self.bob, guest="Zed")
        self.join(self.walk, self.cy)
        self.join(self.walk, self.dan)     # waiting: the trip has 4 places, 4 are taken
        self.ok("PUT", f"{self.url}/leader", {"member_id": self.cy})
        self.at("2027-05-01T06:30:00Z")    # 1.5 hours before the start

    def mark(self, who=1, **body):
        return self.ok("PUT", f"{self.url}/register", body, who=who)

    def register(self, who=1):
        return self.ok("GET", f"{self.url}/register", who=who)

    def test_listing_before_any_marks(self):
        self.at("2027-04-02T12:00:00Z")
        shown = self.register()
        self.assertEqual(shown["people"], [
            {"member_id": self.ann, "name": "Ann Lee", "guest_name": None, "guests": [], "present": None, "guest_present": None, "guests_present": []},
            {"member_id": self.bob, "name": "Bob Ray", "guest_name": "Zed", "guests": ["Zed"], "present": None, "guest_present": None, "guests_present": [{"name": "Zed", "present": None}]},
            {"member_id": self.cy, "name": "Cy Dee", "guest_name": None, "guests": [], "present": None, "guest_present": None, "guests_present": []}])
        self.assertEqual((shown["present"], shown["absent"], shown["unmarked"]), (0, 0, 4))

    def test_marking_and_guests(self):
        self.mark(present=[self.ann, self.bob], absent=[self.cy])
        shown = self.register()
        self.assertEqual([(p["present"], p["guest_present"]) for p in shown["people"]],
                         [(True, None), (True, True), (False, None)])
        self.assertEqual((shown["present"], shown["absent"], shown["unmarked"]), (3, 1, 0))
        self.mark(present=[self.bob], guests_absent=[self.bob])
        shown = self.register()
        self.assertEqual(shown["people"][1]["guest_present"], False)
        self.assertEqual((shown["present"], shown["absent"]), (2, 2))
        self.mark(present=[self.bob])                 # settled afresh: the guest is there again
        self.assertTrue(self.register()["people"][1]["guest_present"])
        self.mark(absent=[self.bob])
        shown = self.register()
        self.assertEqual((shown["people"][1]["present"], shown["people"][1]["guest_present"]), (False, False))
        self.assertEqual((shown["present"], shown["absent"], shown["unmarked"]), (1, 3, 0))
        self.mark()                                   # nothing changes
        self.assertEqual(self.register(), shown)

    def test_unlisted_keep_their_mark(self):
        self.mark(present=[self.ann])
        self.mark(absent=[self.cy])
        self.assertEqual([p["present"] for p in self.register()["people"]], [True, None, False])
        self.mark(absent=[self.ann])                  # put right later
        self.assertEqual([p["present"] for p in self.register()["people"]], [False, None, False])

    def test_who_may(self):
        self.mark(who=self.cy, present=[self.ann])    # the leader
        self.assertEqual(self.register(self.cy)["people"][0]["name"], "Ann L.")
        self.refused(403, "PUT", f"{self.url}/register", {"present": [self.ann]}, who=self.ann)
        self.refused(403, "GET", f"{self.url}/register", who=self.bob)
        self.refused(403, "GET", f"{self.url}/register", who=self.dan)
        self.refused(404, "PUT", "/trips/99/register", {})
        self.refused(404, "GET", "/trips/99/register")

    def test_bad_requests_mark_nothing(self):
        for body in ({"present": [self.dan]}, {"absent": [self.dan]}, {"present": [99]},
                     {"present": [self.ann], "absent": [self.ann]},
                     {"present": [self.ann], "guests_absent": [self.ann]},
                     {"guests_absent": [self.bob]},
                     {"present": [self.ann, self.bob], "guests_absent": [self.ann, self.bob]},
                     {"present": self.ann}, {"present": "all"}, {"absent": [True]}, {"present": ["2"]},
                     {"present": None}, {"guests_absent": {"a": 1}}, {"present": [self.cy], "absent": [1.5]}):
            status, reply = self.call("PUT", f"{self.url}/register", body)
            self.assertEqual(status, 400, body)
            self.assertTrue(reply["message"])
        self.assertEqual(self.register()["unmarked"], 4)

    def test_time_and_cancelled(self):
        self.at("2027-05-01T05:59:00Z")               # just over 2 hours before
        status, reply = self.call("PUT", f"{self.url}/register", {"present": [self.ann]})
        self.assertEqual(status, 409)
        self.assertTrue(reply["message"])
        self.assertEqual(self.register()["unmarked"], 4)
        self.at("2027-05-01T06:00:00Z")               # exactly 2 hours
        self.mark(present=[self.ann])
        self.ok("POST", f"{self.url}/cancel")
        self.refused(409, "PUT", f"{self.url}/register", {"present": [self.cy]})
        self.assertEqual(self.register()["people"][0]["present"], True)   # readable at any time
        self.assertEqual(self.register()["people"][2]["present"], None)

    def test_after_the_start_and_much_later(self):
        self.at("2027-05-01T08:30:00Z")
        self.mark(present=[self.ann])
        self.at("2027-06-30T08:30:00Z")
        self.mark(absent=[self.ann])

    def test_drop_out_loses_the_mark(self):
        self.mark(absent=[self.cy, self.bob])
        self.at("2027-05-01T07:00:00Z")
        self.leave(self.walk, self.cy)
        people = self.register()["people"]
        self.assertEqual([(p["member_id"], p["present"]) for p in people],
                         [(self.ann, None), (self.bob, False)])
        self.assertEqual(self.ok("GET", "/export")["trips"][0]["going"][1]["present"], False)
        self.assertNotIn(self.cy, [b["member_id"] for b in self.ok("GET", "/export")["trips"][0]["going"]])

    def test_a_guest_who_leaves_clears_the_guest_mark(self):
        self.mark(present=[self.bob], guests_absent=[self.bob])
        self.assertEqual(self.register()["people"][1]["guest_present"], False)

    def test_costs_unchanged(self):
        self.ok("POST", f"{self.url}/costs", {"description": "Hut", "amount": 40}, who=self.ann)
        before = self.ok("GET", f"{self.url}/settlement")
        self.mark(absent=[self.bob])
        self.assertEqual(self.ok("GET", f"{self.url}/settlement"), before)

    def test_stats_no_shows(self):
        self.assertEqual(self.ok("GET", "/stats")["no_shows"], 0)
        self.mark(absent=[self.bob, self.cy])          # 3 people
        self.assertEqual(self.ok("GET", "/stats")["no_shows"], 0)      # not started
        self.at("2027-05-01T08:00:00Z")
        self.assertEqual(self.ok("GET", "/stats")["no_shows"], 3)
        other = self.trip(places=3, starts_at="2027-05-05T08:00:00Z")
        self.join(other, self.ann)
        self.at("2027-05-05T07:00:00Z")
        self.mark_other(other, [self.ann])
        self.at("2027-05-05T08:00:00Z")
        self.assertEqual(self.ok("GET", "/stats")["no_shows"], 4)
        self.ok("POST", f"/trips/{other}/cancel")
        self.assertEqual(self.ok("GET", "/stats")["no_shows"], 3)

    def mark_other(self, trip, absent):
        self.ok("PUT", f"/trips/{trip}/register", {"absent": absent})

    def test_export_old_export_and_copy(self):
        self.mark(present=[self.bob], guests_absent=[self.bob], absent=[self.ann])
        export = self.ok("GET", "/export")
        going = export["trips"][0]["going"]
        self.assertEqual([(b["present"], b["guest_absent"]) for b in going],
                         [(False, False), (True, True), (None, False)])
        for booking in going:
            del booking["present"]
            del booking["guest_absent"]
        (self.data / "old.json").write_text(json.dumps(export))
        (self.data / "state.json").unlink()
        self.open(IMPORT_FILE=str(self.data / "old.json"))
        self.assertEqual(self.register()["unmarked"], 4)
        self.mark(absent=[self.ann])
        self.open()
        self.assertEqual(self.register()["people"][0]["present"], False)
        self.at("2027-04-02T12:00:00Z")
        copy = self.ok("POST", f"{self.url}/copy", {"starts_at": "2027-09-01T08:00:00Z", "with": ["arrangements"]})["id"]
        self.assertEqual(self.ok("GET", f"/trips/{copy}/register")["people"], [])
