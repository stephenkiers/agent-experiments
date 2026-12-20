import unittest

from support import ClubTest

LATE = "2027-04-30T12:00:00Z"


class WaitingListTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cat, self.dan = map(self.member, ("Ann", "Bob", "Cat", "Dan"))

    def status(self, trip, member):
        return self.show(trip, member[1])["me"]["status"]

    def test_first_waiting_is_moved_up_and_told(self):
        trip = self.trip()
        self.assertEqual(self.signup(trip, self.ann), {"status": "going"})
        self.assertEqual(self.signup(trip, self.bob), {"status": "waiting", "position": 1})
        self.assertEqual(self.signup(trip, self.cat), {"status": "waiting", "position": 2})
        self.dropout(trip, self.ann)
        self.assertEqual(self.status(trip, self.bob), "going")
        self.assertEqual(self.show(trip, self.cat[1])["me"], {"status": "waiting", "position": 1})
        self.assertEqual(len(self.mail("promoted", "bob@example.org")), 1)

    def test_pair_is_passed_over_but_keeps_its_place_in_line(self):
        trip = self.trip(places=2)
        self.signup(trip, self.ann)
        self.signup(trip, self.bob)
        self.signup(trip, self.cat, guest="Gil")
        self.signup(trip, self.dan)
        self.dropout(trip, self.ann)
        self.assertEqual(self.status(trip, self.dan), "going")
        self.assertEqual(self.show(trip, self.cat[1])["me"], {"status": "waiting", "position": 1})
        self.dropout(trip, self.bob)
        self.assertEqual(self.status(trip, self.cat), "waiting")
        self.dropout(trip, self.dan)
        self.assertEqual(self.status(trip, self.cat), "going")

    def test_late_place_is_offered_to_everyone_and_first_to_accept_wins(self):
        trip = self.trip()
        for who in (self.ann, self.bob, self.cat):
            self.signup(trip, who)
        self.tick(LATE)
        self.dropout(trip, self.ann)
        self.assertEqual({m["to"] for m in self.mail("offer")},
                         {"bob@example.org", "cat@example.org"})
        self.assertEqual(self.status(trip, self.bob), "offered")
        self.assertIn("Cat Smith", self.mail("late_dropout")[0]["body"])
        # A newcomer cannot jump the queue, but is offered the place too.
        self.assertEqual(self.signup(trip, self.dan)["status"], "waiting")
        self.assertEqual(self.status(trip, self.dan), "offered")
        self.assertEqual(self.ok("POST", f"/trips/{trip}/accept", self.cat[1]),
                         {"status": "going"})
        self.assertEqual(self.call("POST", f"/trips/{trip}/accept", self.bob[1]),
                         (409, {"error": "no_place_free"}))
        self.assertEqual(self.status(trip, self.bob), "waiting")

    def test_accepting_one_place_with_a_guest_leaves_the_guest_behind(self):
        trip = self.trip()
        self.signup(trip, self.ann)
        self.signup(trip, self.bob, guest="Gil")
        self.tick(LATE)
        self.dropout(trip, self.ann)
        self.ok("POST", f"/trips/{trip}/accept", self.bob[1])
        view = self.show(trip, self.bob[1])
        self.assertEqual((view["places_taken"], view["my_guest_name"]), (1, None))

    def test_pair_already_waiting_is_offered_a_spare_place_when_the_window_opens(self):
        trip = self.trip(places=2)
        self.signup(trip, self.ann)
        self.signup(trip, self.bob, guest="Gil")
        self.assertEqual(self.mail("offer"), [])
        self.tick(LATE)
        self.tick(LATE)
        self.assertEqual(len(self.mail("offer", "bob@example.org")), 1)

    def test_guest_cannot_be_added_to_a_full_trip(self):
        trip = self.trip()
        self.signup(trip, self.ann)
        status, _ = self.call("POST", f"/trips/{trip}/signup", self.ann[1], {"guest_name": "Gil"})
        self.assertEqual(status, 409)
        self.assertEqual(self.show(trip, self.ann[1])["places_taken"], 1)

    def test_removing_a_guest_frees_the_place(self):
        trip = self.trip(places=2)
        self.signup(trip, self.ann, guest="Gil")
        self.signup(trip, self.bob)
        self.ok("DELETE", f"/trips/{trip}/guest", self.ann[1])
        self.assertEqual(self.status(trip, self.bob), "going")

    def test_reducing_places_removes_nobody(self):
        trip = self.trip(places=2)
        self.signup(trip, self.ann)
        self.signup(trip, self.bob)
        self.ok("PATCH", f"/trips/{trip}", self.boss, {"places": 1})
        self.assertEqual(self.show(trip, self.boss)["places_taken"], 2)

    def test_dropping_out_twice_succeeds(self):
        trip = self.trip()
        self.signup(trip, self.ann)
        self.dropout(trip, self.ann)
        self.assertEqual(self.dropout(trip, self.ann), {"status": "none"})

    def test_nothing_changes_once_started(self):
        trip = self.trip()
        self.signup(trip, self.ann)
        self.tick("2027-05-01T08:00:00Z")
        self.assertEqual(self.call("POST", f"/trips/{trip}/dropout", self.ann[1]),
                         (409, {"error": "trip_started"}))
        self.assertEqual(self.status(trip, self.ann), "going")

    def test_who_sees_what(self):
        trip = self.trip(places=3)
        self.signup(trip, self.ann, guest="Gil")
        self.signup(trip, self.bob)
        self.assertEqual(self.show(trip, self.bob[1])["going"],
                         [{"name": "Ann S."}, {"name": "Ann S. + guest"}, {"name": "Bob S."}])
        self.assertNotIn("going", self.show(trip, self.cat[1]))
        self.assertEqual(self.show(trip, self.boss)["going"][0]["guest_name"], "Gil")

    def test_only_organisers_act_for_others_and_it_is_logged(self):
        trip = self.trip()
        path = f"/trips/{trip}/signup"
        self.assertEqual(self.call("POST", path, self.ann[1], {"member_id": self.bob[0]})[0], 403)
        self.ok("POST", path, self.boss, {"member_id": self.bob[0]})
        self.assertEqual(len(self.mail("signed_up", "bob@example.org")), 1)
        entry = self.ok("GET", "/log", self.boss)["log"][-1]
        self.assertEqual((entry["by"], entry["action"], entry["member"]),
                         ("boss@example.org", "signed_up", "bob@example.org"))


if __name__ == "__main__":
    unittest.main()
