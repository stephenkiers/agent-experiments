"""Places, the waiting list, guests and the late window."""

from __future__ import annotations

from support import ServiceCase


class WaitingListTest(ServiceCase):
    def test_full_trip_puts_the_next_person_waiting(self) -> None:
        ann, bob = self.member("ann"), self.member("bob")
        trip = self.trip()
        self.assertEqual(self.signup(trip, ann.session)[1], {"status": "going"})
        self.assertEqual(self.signup(trip, bob.session)[1], {"status": "waiting", "position": 1})

    def test_first_waiting_is_promoted_and_told(self) -> None:
        ann, bob = self.member("ann"), self.member("bob")
        trip = self.trip()
        self.signup(trip, ann.session)
        self.signup(trip, bob.session)
        self.assertEqual(self.drop(trip, ann.session)[0], 200)
        self.assertEqual(self.view(trip, bob.session)["your_status"], "going")
        self.assertEqual(len(self.mail("promoted", bob.email)), 1)

    def test_pair_is_passed_over_but_stays_first(self) -> None:
        ann, bob, cat, dan = map(self.member, ["ann", "bob", "cat", "dan"])
        trip = self.trip(places=2)
        self.signup(trip, ann.session)
        self.signup(trip, bob.session)
        self.assertEqual(self.signup(trip, cat.session, guest_name="Kit")[1]["position"], 1)
        self.signup(trip, dan.session)
        self.drop(trip, ann.session)
        self.assertEqual(self.view(trip, dan.session)["your_status"], "going")
        self.assertEqual(self.view(trip, cat.session)["your_position"], 1)
        self.drop(trip, bob.session)
        self.drop(trip, dan.session)
        self.assertEqual(self.view(trip, cat.session)["your_status"], "going")
        self.assertEqual(self.view(trip, cat.session)["places_taken"], 2)


class GuestAndCapacityTest(ServiceCase):
    def test_guest_is_refused_on_a_full_trip_and_booking_unchanged(self) -> None:
        ann = self.member("ann")
        trip = self.trip()
        self.signup(trip, ann.session)
        self.assertEqual(self.signup(trip, ann.session, guest_name="Kit")[0], 409)
        self.assertEqual(self.view(trip, ann.session)["places_taken"], 1)

    def test_organiser_can_go_over_the_limit(self) -> None:
        ann, bob = self.member("ann"), self.member("bob")
        trip = self.trip()
        self.signup(trip, ann.session)
        reply = self.signup(trip, self.boss, member_id=bob.id, over_limit=True)[1]
        self.assertEqual(reply, {"status": "going"})
        self.assertEqual(self.view(trip, self.boss)["places_taken"], 2)

    def test_reducing_places_keeps_everyone_and_takes_no_more(self) -> None:
        ann, bob, cat = map(self.member, ["ann", "bob", "cat"])
        trip = self.trip(places=2)
        self.signup(trip, ann.session)
        self.signup(trip, bob.session)
        self.assertEqual(self.change(trip, places=1)[0], 200)
        seen = self.view(trip, self.boss)
        self.assertEqual((seen["places"], seen["places_taken"]), (1, 2))
        self.assertEqual([p["member_id"] for p in seen["going"]], [ann.id, bob.id])
        self.assertEqual(self.signup(trip, cat.session)[1]["status"], "waiting")


class LateWindowTest(ServiceCase):
    def test_waiting_are_told_and_the_first_to_accept_gets_it(self) -> None:
        ann, bob, cat = map(self.member, ["ann", "bob", "cat"])
        trip = self.trip()
        for person in (ann, bob, cat):
            self.signup(trip, person.session)
        self.clock("2027-05-09T12:00:00Z")
        self.drop(trip, ann.session)
        self.assertEqual(self.view(trip, self.boss)["places_taken"], 0)
        self.assertEqual([len(self.mail("place_free", p.email)) for p in (bob, cat)], [1, 1])
        accept = f"/trips/{trip}/accept"
        self.assertEqual(self.call("POST", accept, {}, cat.session)[1], {"status": "going"})
        self.assertEqual(self.call("POST", accept, {}, bob.session)[0], 409)


class EmptyPlaceAlertTest(ServiceCase):
    def test_contacts_are_told_once_six_hours_before(self) -> None:
        self.trip()
        self.clock("2027-05-10T01:59:59Z")
        self.settle()
        self.assertEqual(self.mail("empty_place"), [])
        self.clock("2027-05-10T02:00:00Z")
        self.settle()
        self.settle()
        self.assertEqual(len(self.mail("empty_place", "boss@example.org")), 1)

    def test_late_drop_out_with_no_waiting_list_is_reported(self) -> None:
        ann = self.member("ann")
        trip = self.trip()
        self.signup(trip, ann.session)
        self.clock("2027-05-10T05:00:00Z")
        self.settle()
        self.assertEqual(self.mail("empty_place"), [])
        self.drop(trip, ann.session)
        self.assertEqual(len(self.mail("empty_place")), 1)

    def test_number_of_hours_comes_from_the_config(self) -> None:
        self.write("config.json", '{"empty_place_alert_hours": 30}')
        self.trip()
        self.clock("2027-05-09T02:00:00Z")
        self.settle()
        self.assertEqual(len(self.mail("empty_place")), 1)
