import json

from support import ClubTest, START


class LeaderExtra(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bo, self.cy, self.di = self.members("Ann Lee", "Bo Ray", "Cy Fox", "Di Poe")
        self.walk = self.trip(places=2)
        self.url = f"/trips/{self.walk}"
        for member in (self.ann, self.bo, self.cy):
            self.join(self.walk, member)
        self.ok("PUT", f"{self.url}/leader", {"member_id": self.ann})

    def view(self):
        return self.ok("GET", self.url)

    def going(self):
        return [b.member_id for b in self.office.record.trips[self.walk].going]

    def test_default_is_off(self):
        view = self.view()
        self.assertIs(view["leader_extra"], False)
        self.assertEqual((view["places_taken"], view["people_going"]), (2, 2))

    def test_setting_it_moves_the_waiting_up(self):
        self.ok("PATCH", self.url, {"leader_extra": True})
        view = self.view()
        self.assertEqual(self.going(), [self.ann, self.bo, self.cy])
        self.assertEqual((view["places_taken"], view["people_going"], view["places_free"]), (2, 3, 0))
        self.assertEqual(self.mailed("moved"), ["cy"])

    def test_leader_stops_leading_takes_a_place_again(self):
        self.ok("PATCH", self.url, {"leader_extra": True})
        self.ok("PUT", f"{self.url}/leader", {"member_id": None})
        view = self.view()
        self.assertEqual(self.going(), [self.ann, self.bo, self.cy])
        self.assertEqual((view["places_taken"], view["places_free"]), (3, 0))

    def test_flag_off_again_never_removes_anyone(self):
        self.ok("PATCH", self.url, {"leader_extra": True})
        self.ok("PATCH", self.url, {"leader_extra": False})
        view = self.view()
        self.assertEqual(len(self.going()), 3)
        self.assertEqual(view["places_taken"], 3)

    def test_swap_leader_keeps_everyone(self):
        self.ok("PATCH", self.url, {"leader_extra": True})
        self.ok("PUT", f"{self.url}/leader", {"member_id": self.bo})
        self.assertEqual(self.going(), [self.ann, self.bo, self.cy])
        self.assertEqual(self.view()["places_taken"], 2)

    def test_no_leader_no_effect(self):
        self.ok("PUT", f"{self.url}/leader", {"member_id": None})
        self.ok("PATCH", self.url, {"leader_extra": True})
        self.assertEqual(self.going(), [self.ann, self.bo])
        self.assertEqual(self.view()["places_taken"], 2)

    def test_bad_values_refused(self):
        for bad in (None, "yes", 1, 0):
            self.refused(400, "PATCH", self.url, {"leader_extra": bad})
            self.refused(400, "POST", "/trips", {"title": "X", "starts_at": START, "places": 3, "leader_extra": bad})

    def test_create_and_copy_and_export(self):
        made = self.ok("POST", "/trips", {"title": "X", "starts_at": START, "places": 3, "leader_extra": True})
        self.assertIs(self.ok("GET", f"/trips/{made['id']}")["leader_extra"], True)
        self.ok("PATCH", self.url, {"leader_extra": True})
        copy = self.ok("POST", f"{self.url}/copy", {"starts_at": "2027-06-01T08:00:00Z", "with": ["arrangements"]})
        self.assertIs(self.ok("GET", f"/trips/{copy['id']}")["leader_extra"], True)
        export = self.ok("GET", "/export")
        self.assertTrue(any(t.get("leader_extra") for t in export["trips"]))

    def test_old_export_loads(self):
        export = self.ok("GET", "/export")
        for trip in export["trips"]:
            trip.pop("leader_extra", None)
        source = self.data / "old.json"
        source.write_text(json.dumps(export))
        fresh = self.data / "fresh"
        fresh.mkdir()
        self.data = fresh
        self.set_time("2027-04-01T12:00:00Z")
        self.open(IMPORT_FILE=str(source))
        self.assertIs(self.ok("GET", self.url)["leader_extra"], False)

    def test_too_few_counts_people(self):
        self.ok("PATCH", self.url, {"leader_extra": True, "needs_at_least": 3})
        self.assertEqual(self.view()["people_going"], 3)
