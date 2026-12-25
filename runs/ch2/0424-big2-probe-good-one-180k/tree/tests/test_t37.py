from support import ClubTest


class NoBed(ClubTest):
    config = {"trip_sheet_hour": 18, "no_bed_alert": True}

    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cat = self.members("Ann Lee", "Bob Ray", "Cat Fox")
        self.walk = self.trip(places=5)
        self.url = f"/trips/{self.walk}"
        self.ok("PUT", f"{self.url}/rooms", {"rooms": [{"name": "Oak", "beds": 1}, {"name": "Elm", "beds": 2}]})

    def signup(self, member, **body):
        return self.ok("POST", f"{self.url}/signup", body, who=member)

    def plan(self):
        view = self.ok("GET", f"{self.url}/cabins")
        return {r["name"]: [o["member_id"] for o in r["occupants"]] for r in view["rooms"]}

    def lines(self):
        return {e["member_id"]: e for e in self.ok("GET", self.url)["going"]}

    def test_bad_values_refused(self):
        for bad in ("yes", 1, None, 0, [], "false"):
            status, reply = self.call("POST", f"{self.url}/signup", {"bed": bad}, who=self.ann)
            self.assertEqual(status, 400)
            self.assertTrue(reply["message"])
        self.assertEqual(self.standing(self.walk, self.ann), {"status": "none"})

    def test_default_is_a_bed(self):
        self.signup(self.ann)
        self.assertTrue(self.lines()[self.ann]["bed"])
        self.assertEqual(self.plan(), {"Oak": [self.ann], "Elm": []})

    def test_bedless_booking_is_ignored_by_rooms(self):
        self.signup(self.ann, bed=False, guest_name="Gus")
        self.signup(self.bob)
        self.assertEqual(self.plan(), {"Oak": [self.bob], "Elm": []})
        self.assertEqual(self.mailed("room"), ["bob"])
        self.assertEqual(self.ok("GET", f"{self.url}/cabins")["unplaced"], [])
        self.assertFalse(self.lines()[self.ann]["bed"])
        self.assertEqual(self.ok("GET", f"{self.url}/cabins", who=self.ann)["room"], None)
        self.assertEqual(self.mailed("no_bed"), [])
        self.assertEqual(self.standing(self.walk, self.ann), {"status": "going"})

    def test_places_and_costs_still_count(self):
        self.signup(self.ann, bed=False, guest_name="Gus")
        self.assertEqual(self.ok("GET", self.url)["places_taken"], 2)

    def test_giving_up_and_getting_a_bed(self):
        self.signup(self.ann)
        self.signup(self.bob)
        self.signup(self.cat)
        self.assertEqual(self.plan(), {"Oak": [self.ann], "Elm": [self.bob, self.cat]})
        self.signup(self.ann, bed=False)
        self.assertEqual(self.plan(), {"Oak": [], "Elm": [self.bob, self.cat]})
        self.assertEqual(self.ok("GET", "/me/trips", who=self.ann)["trips"][0]["bed"], False)
        self.assertIsNone(self.ok("GET", "/me/trips", who=self.ann)["trips"][0]["room"])
        self.signup(self.ann, bed=True)
        self.assertEqual(self.plan(), {"Oak": [self.ann], "Elm": [self.bob, self.cat]})
        self.assertEqual(self.mailed("room"), ["ann", "bob", "cat", "ann"])   # told afresh, not "moved"
        self.assertEqual(self.mailed("room_moved"), [])

    def test_signing_up_again_without_bed_leaves_it(self):
        self.signup(self.ann, bed=False)
        self.signup(self.ann)
        self.assertFalse(self.lines()[self.ann]["bed"])
        self.signup(self.ann, guest_name="Gus")
        self.assertFalse(self.lines()[self.ann]["bed"])

    def test_waiting_booking_keeps_choice_when_moving_up(self):
        small = self.trip(places=1)
        self.join(small, self.ann)
        self.ok("POST", f"/trips/{small}/signup", {"bed": False}, who=self.bob)
        self.ok("POST", f"/trips/{small}/signup", {"bed": False}, who=self.bob)   # waiting: still allowed
        self.leave(small, self.ann)
        line = self.ok("GET", f"/trips/{small}")["going"][0]
        self.assertEqual((line["member_id"], line["bed"]), (self.bob, False))

    def test_change_after_signups_closed_but_not_after_start(self):
        self.signup(self.ann)
        self.at("2027-04-30T20:00:00Z")
        self.signup(self.ann, bed=False)
        self.assertFalse(self.lines()[self.ann]["bed"])
        self.at("2027-05-01T08:30:00Z")
        status, reply = self.call("POST", f"{self.url}/signup", {"bed": True}, who=self.ann)
        self.assertEqual(status, 409)
        self.assertTrue(reply["message"])
        self.assertFalse(self.lines()[self.ann]["bed"])

    def test_group_does_not_wait_for_someone_without_a_bed(self):
        self.signup(self.ann)
        self.signup(self.bob, bed=False)
        self.signup(self.cat)
        self.ok("POST", f"{self.url}/cabins/together", {"member_ids": [self.bob, self.cat]})
        self.assertEqual(self.plan(), {"Oak": [self.ann], "Elm": [self.cat]})

    def test_cannot_place_someone_who_needs_no_bed(self):
        self.signup(self.ann, bed=False)
        status, _ = self.call("POST", f"{self.url}/cabins/place", {"member_id": self.ann, "room": "Oak"})
        self.assertEqual(status, 409)

    def test_sheet_line(self):
        self.signup(self.ann, bed=False)
        self.signup(self.bob)
        text = self.ok("GET", f"{self.url}/sheet")["text"]
        self.assertIn("Ann Lee: no bed needed", text)
        self.assertIn("Bob Ray: Oak", text)

    def test_cancel_restore_and_export(self):
        self.signup(self.ann, bed=False)
        self.ok("POST", f"{self.url}/cancel")
        self.ok("POST", f"{self.url}/restore")
        self.assertFalse(self.lines()[self.ann]["bed"])
        exported = [t for t in self.ok("GET", "/export")["trips"] if t["id"] == self.walk][0]
        self.assertFalse(exported["going"][0]["bed"])
        from club.records import Booking
        old = {k: v for k, v in exported["going"][0].items() if k != "bed"}
        self.assertTrue(Booking.from_dict(old).bed)
