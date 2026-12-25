"""Members, trips, sign-up, the waiting list and offers of free places."""

import unittest

from support import AFTER, ALERT, LATE, START, ClubTest


class MembersAndTripsTest(ClubTest):
    def test_only_organisers_manage_members_and_trips(self):
        ann = self.member("Ann Lee")
        trip = self.trip()
        for method, path, body in [
            ("POST", "/members", {"email": "x@example.org", "name": "X"}),
            ("DELETE", "/members/1", None),
            ("POST", "/trips", {"title": "T", "starts_at": START, "places": 1}),
            ("PATCH", f"/trips/{trip}", {"places": 1}),
            ("POST", f"/trips/{trip}/cancel", None),
        ]:
            with self.subTest(path=path, method=method):
                self.refused(403, method, path, body, who=ann)

    def test_member_details_are_checked(self):
        self.member("Ann Lee")
        for body, status in [({"name": "X"}, 400), ({"email": "nope", "name": "X"}, 400),
                             ({"email": "x@example.org", "name": " "}, 400),
                             ({"email": " ANN@example.org ", "name": "Other"}, 409),
                             ({"email": "x@example.org", "name": "X", "organiser": "yes"}, 400),
                             ({"email": 5, "name": "X"}, 400)]:
            with self.subTest(body=body):
                self.refused(status, "POST", "/members", body)

    def test_trip_details_are_checked(self):
        good = {"title": "T", "starts_at": START, "places": 3}
        for change in [{"title": ""}, {"starts_at": "soon"}, {"places": -1}, {"places": True},
                       {"places": "3"}, {"title": None}]:
            with self.subTest(change=change):
                self.refused(400, "POST", "/trips", {**good, **change})
        ann = self.member("Ann Lee")
        trip = self.trip()
        self.refused(400, "PATCH", f"/trips/{trip}", {"contacts": [ann]})
        self.refused(400, "PATCH", f"/trips/{trip}", {"contacts": "1"})
        self.refused(404, "GET", "/trips/99")

    def test_list_hides_past_trips_unless_asked_and_sorts_by_start(self):
        later = self.trip(starts_at="2027-06-01T08:00:00Z")
        sooner = self.trip()
        past = self.trip(starts_at="2027-03-01T08:00:00Z")
        self.assertEqual([t["id"] for t in self.ok("GET", "/trips")["trips"]], [sooner, later])
        self.assertEqual([t["id"] for t in self.ok("GET", "/trips?past=yes")["trips"]], [past, sooner, later])

    def test_cancelling_tells_everyone_once_and_closes_the_trip(self):
        ann, bob, cat = self.members("Ann Lee", "Bob Ray", "Cat Fox")
        trip = self.trip(places=1)
        self.join(trip, ann)
        self.join(trip, bob)
        self.ok("POST", f"/trips/{trip}/cancel")
        self.ok("POST", f"/trips/{trip}/cancel")
        self.assertEqual(self.mailed("cancelled"), ["ann", "bob"])


class SignUpTest(ClubTest):
    def test_waiting_list_is_first_come_first_served(self):
        ann, bob, cat = self.members("Ann Lee", "Bob Ray", "Cat Fox")
        trip = self.trip(places=1)
        self.assertEqual(self.join(trip, ann), {"status": "going"})
        self.assertEqual(self.join(trip, bob), {"status": "waiting", "position": 1})
        self.leave(trip, ann)
        self.assertEqual(self.standing(trip, bob), {"status": "going"})

    def test_dropping_out_when_not_booked_does_nothing(self):
        ann = self.member("Ann Lee")
        self.assertEqual(self.leave(self.trip(), ann), {"status": "none"})

    def test_guest_takes_a_second_place(self):
        ann, bob = self.members("Ann Lee", "Bob Ray")
        trip = self.trip(places=3)
        self.join(trip, ann)
        self.join(trip, ann, guest="Gus")  # adds the guest to the booking
        self.join(trip, bob)
        self.assertEqual(self.ok("GET", f"/trips/{trip}")["places_taken"], 3)

    def test_organiser_acts_for_a_member(self):
        ann, bob = self.members("Ann Lee", "Bob Ray")
        trip = self.trip(places=1)
        self.ok("POST", f"/trips/{trip}/signup", {"member_id": ann})
        self.ok("POST", f"/trips/{trip}/signup", {"member_id": bob})
        self.assertEqual(self.mailed("booked"), ["ann"])
        self.ok("POST", f"/trips/{trip}/dropout", {"member_id": ann})
        self.refused(403, "POST", f"/trips/{trip}/signup", {"member_id": ann}, who=bob)

    def test_nothing_changes_once_the_trip_has_started(self):
        ann, bob = self.members("Ann Lee", "Bob Ray")
        trip = self.trip()
        self.join(trip, ann)
        self.set_time(AFTER)
        self.refused(409, "POST", f"/trips/{trip}/signup", {}, who=bob)


class NoGuestsTest(ClubTest):
    config = {"guest_limit": 0}

    def test_guests_are_refused(self):
        self.refused(400, "POST", f"/trips/{self.trip()}/signup", {"guest_name": "Gus"})


class HeldPlaceTest(ClubTest):
    """One free place and only pairs waiting."""

    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cat = self.members("Ann Lee", "Bob Ray", "Cat Fox")
        self.walk = self.trip(places=1)
        self.join(self.walk, self.ann)
        self.join(self.walk, self.bob, guest="Gus")
        self.join(self.walk, self.cat, guest="Cy")
        self.leave(self.walk, self.ann)

    def accept(self, who, status=200):
        got, reply = self.call("POST", f"/trips/{self.walk}/accept", who=who)
        self.assertEqual(got, status, reply)
        return reply

    def test_first_pair_may_claim_without_the_guest(self):
        self.assertEqual(self.standing(self.walk, self.bob), {"status": "offered"})
        self.accept(self.cat, 409)
        self.assertEqual(self.accept(self.bob), {"status": "going"})

    def test_newcomers_cannot_take_the_held_place(self):
        dan = self.member("Dan Poe")
        self.assertEqual(self.join(self.walk, dan)["status"], "waiting")

    def test_holder_dropping_out_passes_the_place_on(self):
        self.leave(self.walk, self.bob)
        self.assertEqual(self.mailed("claim"), ["bob", "cat"])

    def test_accept_needs_a_place_on_offer(self):
        self.accept(1, 409)
        self.set_time(AFTER)
        self.accept(self.bob, 409)


class LateWindowTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cat = self.members("Ann Lee", "Bob Ray", "Cat Fox")
        self.walk = self.trip(places=1)
        for who in (self.ann, self.bob, self.cat):
            self.join(self.walk, who)
        self.at(LATE)
        self.leave(self.walk, self.ann)

    def test_everyone_waiting_is_asked_and_the_first_wins(self):
        self.assertEqual(self.mailed("offer"), ["bob", "cat"])
        self.ok("POST", f"/trips/{self.walk}/accept", who=self.cat)
        self.office.tick()

    def test_contacts_are_alerted_once_if_nobody_takes_the_place(self):
        self.at(ALERT)
        self.office.tick()
        self.assertEqual(self.mailed("alert"), ["boss"])


if __name__ == "__main__":
    unittest.main()
