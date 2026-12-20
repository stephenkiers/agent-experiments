import unittest

from support import LATE, ServerTest


class WaitingList(ServerTest):
    def setUp(self):
        super().setUp()
        self.ann = self.member("Ann Ash")
        self.bob = self.member("Bob Birch")
        self.cat = self.member("Cat Cole")
        self.dan = self.member("Dan Dale")

    def test_first_waiting_gets_a_freed_place_and_an_email(self):
        trip = self.trip(places=1)
        self.assertEqual(self.signup(trip, self.ann), {"status": "going"})
        self.assertEqual(self.signup(trip, self.bob), {"status": "waiting", "position": 1})
        self.assertEqual(self.signup(trip, self.cat), {"status": "waiting", "position": 2})
        self.assertEqual(self.drop(trip, self.ann), {"status": "none"})
        self.assertEqual(self.status(trip, self.bob), "going")
        self.assertEqual(self.view(trip, self.cat)["me"]["position"], 1)
        self.wait_for_mail("promoted", self.bob[2])

    def test_a_pair_is_passed_over_but_keeps_first_place(self):
        trip = self.trip(places=2)
        self.signup(trip, self.ann)
        self.signup(trip, self.bob)
        self.signup(trip, self.cat, guest="Gus")
        self.signup(trip, self.dan)
        self.drop(trip, self.ann)
        self.assertEqual(self.status(trip, self.dan), "going")
        self.assertEqual(self.view(trip, self.cat)["me"]["position"], 1)
        self.drop(trip, self.bob)
        self.drop(trip, self.dan)
        self.assertEqual(self.status(trip, self.cat), "going")
        self.assertEqual(self.view(trip, self.cat)["places_taken"], 2)

    def test_single_place_is_offered_to_pairs_one_at_a_time(self):
        trip = self.trip(places=1)
        self.signup(trip, self.ann)
        self.signup(trip, self.bob, guest="Gus")
        self.signup(trip, self.cat, guest="Hal")
        self.drop(trip, self.ann)
        self.assertEqual(self.status(trip, self.bob), "offered")
        self.assertEqual(self.status(trip, self.cat), "waiting")
        self.wait_for_mail("offer", self.bob[2])
        # Nobody else can take the place while the offer is held.
        self.assertEqual(self.signup(trip, self.dan)["status"], "waiting")

        self.clock("2027-05-02T12:00:01Z")  # Bob's claim_hours run out
        self.assertEqual(self.status(trip, self.dan), "going")
        self.assertEqual(self.status(trip, self.bob), "waiting")

    def test_unclaimed_offer_passes_on_and_accepting_drops_the_guest(self):
        trip = self.trip(places=1)
        self.signup(trip, self.ann)
        self.signup(trip, self.bob, guest="Gus")
        self.signup(trip, self.cat, guest="Hal")
        self.drop(trip, self.ann)
        self.clock("2027-05-02T12:00:01Z")
        self.wait_for_mail("offer", self.cat[2])
        self.assertEqual(self.call("POST", f"/trips/{trip}/accept", self.bob[1], {})[0], 409)
        self.ok("POST", f"/trips/{trip}/accept", self.cat[1], {})
        view = self.view(trip, self.cat)
        self.assertEqual((view["me"]["status"], view["me"]["guest_name"], view["places_taken"]),
                         ("going", None, 1))

    def test_late_free_place_goes_to_the_first_to_accept(self):
        trip = self.trip(places=1)
        self.signup(trip, self.ann)
        self.signup(trip, self.bob)
        self.signup(trip, self.cat)
        self.clock(LATE)
        self.drop(trip, self.ann)
        self.assertEqual(self.status(trip, self.bob), "offered")
        self.wait_for_mail("place_free", self.bob[2])
        self.wait_for_mail("place_free", self.cat[2])
        self.wait_for_mail("late_dropout", "chief@example.org")
        # A newcomer joins the end of the list rather than jumping in.
        self.assertEqual(self.signup(trip, self.dan), {"status": "waiting", "position": 3})
        self.ok("POST", f"/trips/{trip}/accept", self.cat[1], {})
        self.assertEqual(self.status(trip, self.cat), "going")
        self.assertEqual(self.status(trip, self.bob), "waiting")

    def test_guest_on_a_full_trip_is_refused_and_booking_kept(self):
        trip = self.trip(places=1)
        self.signup(trip, self.ann)
        status, reply = self.call("POST", f"/trips/{trip}/signup", self.ann[1],
                                  {"guest_name": "Gus"})
        self.assertEqual(status, 409)
        self.assertIn("message", reply)
        self.assertEqual(self.status(trip, self.ann), "going")

    def test_cutting_places_throws_nobody_off(self):
        trip = self.trip(places=2)
        self.signup(trip, self.ann)
        self.signup(trip, self.bob)
        self.ok("PATCH", f"/trips/{trip}", self.chief, {"places": 1})
        self.assertEqual(self.view(trip, self.ann)["places_taken"], 2)
        self.signup(trip, self.cat)
        self.drop(trip, self.ann)
        self.assertEqual(self.status(trip, self.cat), "waiting")

    def test_removing_a_member_frees_their_place_without_emailing_them(self):
        trip = self.trip(places=1)
        self.signup(trip, self.ann)
        self.signup(trip, self.bob)
        before = len(self.mail(to=self.ann[2]))
        self.ok("DELETE", f"/members/{self.ann[0]}", self.chief)
        self.assertEqual(self.status(trip, self.bob), "going")
        self.assertEqual(len(self.mail(to=self.ann[2])), before)
        self.assertEqual(self.call("GET", "/trips", self.ann[1])[0], 401)

    def test_nothing_changes_once_started(self):
        trip = self.trip()
        self.signup(trip, self.ann)
        self.clock("2027-05-10T08:00:00Z")
        for action, who in (("dropout", self.ann), ("signup", self.bob)):
            status, reply = self.call("POST", f"/trips/{trip}/{action}", who[1], {})
            self.assertEqual(status, 409)
            self.assertIn("started", reply["message"])


if __name__ == "__main__":
    unittest.main()
