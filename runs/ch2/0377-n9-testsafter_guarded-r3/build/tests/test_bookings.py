import unittest

from helpers import LATE, START, ClubTest


class WaitingList(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cat = (self.member(n) for n in ("Ann Ash", "Bob Bell", "Cat Cole"))

    def test_first_waiting_gets_a_freed_place(self):
        trip = self.trip()
        self.assertEqual(self.signup(self.ann, trip), {"status": "going"})
        self.assertEqual(self.signup(self.bob, trip), {"status": "waiting", "position": 1})
        self.assertEqual(self.signup(self.cat, trip), {"status": "waiting", "position": 2})
        self.assertEqual(self.dropout(self.ann, trip), {"status": "none"})
        self.assertEqual(self.me(self.bob, trip), {"status": "going"})
        self.assertEqual(self.me(self.cat, trip), {"status": "waiting", "position": 1})
        self.assertEqual(len(self.mail("promoted", self.bob["email"])), 1)

    def test_dropping_out_twice_succeeds(self):
        trip = self.trip()
        self.signup(self.ann, trip)
        self.dropout(self.ann, trip)
        self.assertEqual(self.dropout(self.ann, trip), {"status": "none"})
        self.assertEqual(len(self.mail("dropped_out")), 1)

    def test_pair_is_passed_over_but_stays_first(self):
        trip = self.trip(places=2)
        self.signup(self.ann, trip)
        dee = self.member("Dee Dunn")
        self.signup(dee, trip)
        self.signup(self.bob, trip, guest_name="Gil")
        self.signup(self.cat, trip)
        self.dropout(self.ann, trip)
        self.assertEqual(self.me(self.cat, trip), {"status": "going"})
        self.assertEqual(self.me(self.bob, trip), {"status": "waiting", "position": 1})

    def test_late_place_is_offered_to_all_and_first_to_accept_gets_it(self):
        trip = self.trip()
        self.signup(self.ann, trip)
        self.signup(self.bob, trip, guest_name="Gil")
        self.signup(self.cat, trip)
        self.at(LATE)
        self.dropout(self.ann, trip)
        self.assertEqual(self.me(self.cat, trip), {"status": "offered"})
        self.assertEqual(len(self.mail("offer")), 2)
        self.assertEqual(len(self.mail("late_dropout")), 1)
        self.tick()
        self.assertEqual(len(self.mail("offer")), 2)
        # A pair accepting the single place goes without the guest.
        self.call("POST", f"/trips/{trip}/accept", self.bob["session"])
        view = self.call("GET", f"/trips/{trip}", self.bob["session"])
        self.assertEqual((view["places_taken"], view["my_guest_name"]), (1, None))
        self.refused("no_place_free", "POST", f"/trips/{trip}/accept", self.cat["session"])
        self.assertEqual(self.me(self.cat, trip), {"status": "waiting", "position": 1})

    def test_newcomer_cannot_jump_a_late_offer(self):
        trip = self.trip()
        self.signup(self.ann, trip)
        self.signup(self.bob, trip)
        self.at(LATE)
        self.dropout(self.ann, trip)
        self.assertEqual(self.signup(self.cat, trip), {"status": "waiting", "position": 2})
        self.assertEqual(len(self.mail("offer", self.cat["email"])), 1)

    def test_skipped_pair_is_offered_the_spare_place_when_the_window_opens(self):
        trip = self.trip()
        self.signup(self.ann, trip, guest_name=None)
        self.signup(self.bob, trip, guest_name="Gil")
        self.dropout(self.ann, trip)
        self.assertEqual(self.mail("offer"), [])
        self.at(LATE)
        self.tick()
        self.assertEqual(len(self.mail("offer", self.bob["email"])), 1)

    def test_guest_cannot_wait_alone(self):
        trip = self.trip()
        self.signup(self.ann, trip)
        self.refused("no_place_free", "POST", f"/trips/{trip}/signup", self.ann["session"],
                     {"guest_name": "Gil"})
        self.assertEqual(self.me(self.ann, trip), {"status": "going"})

    def test_reducing_places_removes_nobody(self):
        trip = self.trip(places=2)
        self.signup(self.ann, trip)
        self.signup(self.bob, trip)
        self.call("PATCH", f"/trips/{trip}", self.boss, {"places": 1})
        self.assertEqual(self.me(self.bob, trip), {"status": "going"})

    def test_nothing_changes_once_started(self):
        trip = self.trip()
        self.signup(self.ann, trip)
        self.at(START)
        self.refused("trip_started", "POST", f"/trips/{trip}/dropout", self.ann["session"])
        self.refused("trip_started", "POST", f"/trips/{trip}/signup", self.bob["session"])

    def test_removing_a_member_frees_their_place_and_ends_their_session(self):
        trip = self.trip()
        self.signup(self.ann, trip)
        self.signup(self.bob, trip)
        before = len(self.mail(to=self.ann["email"]))
        self.call("DELETE", f"/members/{self.ann['id']}", self.boss)
        self.assertEqual(self.me(self.bob, trip), {"status": "going"})
        self.assertEqual(len(self.mail(to=self.ann["email"])), before)
        self.refused("not_logged_in", "GET", "/trips", self.ann["session"])

    def test_who_sees_what(self):
        trip = self.trip(places=3)
        self.signup(self.ann, trip, guest_name="Gil")
        self.assertNotIn("going", self.call("GET", f"/trips/{trip}", self.bob["session"]))
        self.signup(self.bob, trip)
        view = self.call("GET", f"/trips/{trip}", self.bob["session"])
        self.assertEqual(view["going"], [{"name": "Ann A."}, {"name": "Ann A. + guest"},
                                         {"name": "Bob B."}])
        self.assertNotIn("0123", str(view))
        full = self.call("GET", f"/trips/{trip}", self.boss)
        self.assertEqual(full["going"][0]["guest_name"], "Gil")

    def test_organiser_acts_for_a_member_and_it_is_logged(self):
        trip = self.trip()
        body = {"member_id": self.ann["id"]}
        self.call("POST", f"/trips/{trip}/signup", self.boss, body)
        self.refused("not_allowed", "POST", f"/trips/{trip}/dropout", self.bob["session"], body)
        self.call("POST", f"/trips/{trip}/dropout", self.boss, body)
        last = self.call("GET", "/log", self.boss)["log"][-1]
        self.assertEqual((last["by"], last["action"], last["member"]),
                         ("boss@example.org", "dropped_out", self.ann["email"]))


if __name__ == "__main__":
    unittest.main()
