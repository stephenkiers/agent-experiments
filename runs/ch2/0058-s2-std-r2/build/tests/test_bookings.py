import threading

from tests.support import ServerTest

GOING = {"status": "going"}


def waiting(position: int) -> dict[str, object]:
    return {"status": "waiting", "position": position}


class BookingTest(ServerTest):
    def test_full_trip_queues_and_moves_the_first_up_automatically(self) -> None:
        ann, bob, cat = self.member("Ann A"), self.member("Bob B"), self.member("Cat C")
        trip = self.trip()
        self.assertEqual(self.sign_up(trip, ann).body, GOING)
        self.assertEqual(self.sign_up(trip, bob).body, waiting(1))
        self.assertEqual(self.sign_up(trip, cat).body, waiting(2))
        self.drop_out(trip, ann)
        self.assertEqual(self.sign_up(trip, bob).body, GOING)
        self.assertEqual(self.sign_up(trip, cat).body, waiting(1))
        self.assertIn("You have a place", self.mail(to=bob.email)[-1]["subject"])

    def test_repeating_a_request_sends_no_second_email(self) -> None:
        ann = self.member("Ann A")
        trip = self.trip()
        self.sign_up(trip, ann)
        self.sign_up(trip, ann)
        self.assertEqual(len(self.mail("booking", ann.email)), 1)
        self.drop_out(trip, ann)
        self.assertEqual(self.drop_out(trip, ann).status, 200)
        self.assertEqual(len(self.mail("booking", ann.email)), 2)

    def test_last_day_offers_the_place_and_first_to_accept_gets_it(self) -> None:
        ann, bob, cat = self.member("Ann A"), self.member("Bob B"), self.member("Cat C")
        trip = self.trip()
        for person in (ann, bob, cat):
            self.sign_up(trip, person)
        self.set_time("2027-05-09T09:00:00Z")
        self.drop_out(trip, ann)
        self.assertEqual(self.show(trip, bob)["places_taken"], 0)
        self.assertEqual(len(self.mail("offer")), 2)
        accept = f"/trips/{trip}/accept"
        self.assertEqual(self.call("POST", accept, {}, cat).body, GOING)
        self.assertEqual(self.call("POST", accept, {}, bob).status, 409)
        self.assertEqual(self.call("POST", accept, {}, cat).status, 200)

    def test_newcomer_cannot_jump_people_waiting_for_an_offer(self) -> None:
        ann, bob, cat = self.member("Ann A"), self.member("Bob B"), self.member("Cat C")
        trip = self.trip()
        self.sign_up(trip, ann)
        self.sign_up(trip, bob)
        self.set_time("2027-05-09T09:00:00Z")
        self.drop_out(trip, ann)
        self.assertEqual(self.sign_up(trip, cat).body, waiting(2))
        self.assertEqual(len(self.mail("offer", cat.email)), 1)

    def test_pair_keeps_its_turn_while_a_single_takes_one_place(self) -> None:
        ann, bob, cat = self.member("Ann A"), self.member("Bob B"), self.member("Cat C")
        dan = self.member("Dan D")
        trip = self.trip(places=2)
        self.sign_up(trip, ann)
        self.sign_up(trip, dan)
        self.assertEqual(self.sign_up(trip, bob, guest_name="Gil Guest").body, waiting(1))
        self.sign_up(trip, cat)
        self.drop_out(trip, ann)
        self.assertEqual(self.sign_up(trip, cat).body, GOING)
        self.assertEqual(self.sign_up(trip, bob).body, waiting(1))

    def test_guest_refused_on_a_full_trip_leaves_the_booking(self) -> None:
        ann = self.member("Ann A")
        trip = self.trip()
        self.sign_up(trip, ann)
        self.assertEqual(self.sign_up(trip, ann, guest_name="Gil Guest").status, 409)
        self.assertEqual(
            self.show(trip, ann)["your_booking"], {"status": "going", "guest_name": None}
        )

    def test_fewer_places_leaves_trip_over_full_and_more_moves_people_up(self) -> None:
        ann, bob, cat = self.member("Ann A"), self.member("Bob B"), self.member("Cat C")
        trip = self.trip(places=2)
        for person in (ann, bob, cat):
            self.sign_up(trip, person)
        self.call("PATCH", f"/trips/{trip}", {"places": 1}, self.organiser)
        self.assertEqual(self.show(trip, ann)["places_taken"], 2)
        self.call("PATCH", f"/trips/{trip}", {"places": 3}, self.organiser)
        self.assertEqual(self.show(trip, ann)["places_taken"], 3)

    def test_nobody_signs_up_or_drops_out_after_the_start(self) -> None:
        ann = self.member("Ann A")
        trip = self.trip()
        self.set_time("2027-05-10T08:00:00Z")
        self.assertEqual(self.sign_up(trip, ann).status, 409)
        self.assertEqual(self.drop_out(trip, ann).status, 409)

    def test_phone_numbers_and_full_names_are_for_organisers(self) -> None:
        ann, bob, cat = self.member("Ann Archer"), self.member("Mary Olsen"), self.member("Cat C")
        trip = self.trip(places=2)
        self.sign_up(trip, ann)
        self.sign_up(trip, bob, guest_name=None)
        self.sign_up(trip, cat)
        seen = self.show(trip, ann)
        self.assertNotIn("07700", str(seen))
        self.assertNotIn("Olsen", str(seen))
        self.assertIn("Mary O.", str(seen["going"]))
        self.assertNotIn("going", self.show(trip, cat))
        self.assertIn("07700", str(self.show(trip, self.organiser)["waiting"]))

    def test_only_an_organiser_can_book_for_someone_else(self) -> None:
        ann, bob = self.member("Ann A"), self.member("Bob B")
        trip = self.trip()
        self.assertEqual(self.sign_up(trip, ann, member_id=bob.id).status, 403)
        self.assertEqual(self.sign_up(trip, self.organiser, member_id=bob.id).body, GOING)
        self.assertEqual(len(self.mail("booking", bob.email)), 1)

    def test_simultaneous_sign_ups_never_overfill(self) -> None:
        people = [self.member(f"P{n} X") for n in range(6)]
        trip = self.trip(places=2)
        threads = [threading.Thread(target=self.sign_up, args=(trip, p)) for p in people]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        self.assertEqual(self.show(trip, self.organiser)["places_taken"], 2)
