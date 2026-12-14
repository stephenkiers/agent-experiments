"""The waiting-list rules, following the examples the client confirmed (CASES.md)."""
from .support import LATE, ServerTest


class PairsTest(ServerTest):
    def full_walk_with_pair_waiting(self):
        self.raj, self.mary, self.sue = (self.member(n) for n in ("Raj P", "Mary Olsen", "Sue Q"))
        walk = self.trip(places=1)
        self.signup(walk, self.raj)
        self.assertEqual(self.signup(walk, self.mary, guest_name="Tom"),
                         {"status": "waiting", "position": 1})
        return walk

    def test_single_seat_is_held_for_a_pair_then_passes_on(self):
        walk = self.full_walk_with_pair_waiting()
        self.dropout(walk, self.raj)
        self.assertIn("offer_held", self.kinds(self.mary[1]))
        self.assertEqual(self.signup(walk, self.sue)["status"], "waiting")
        self.clock("2027-05-02T08:00:01Z")
        self.assertEqual(self.going(walk), [self.sue[0]])
        self.assertEqual(self.see(walk, self.mary)["you"]["position"], 1)

    def test_accepting_a_held_seat_takes_it_without_the_guest(self):
        walk = self.full_walk_with_pair_waiting()
        self.dropout(walk, self.raj)
        self.assertEqual(self.accept(walk, self.mary), (200, {"status": "going"}))
        self.assertEqual(self.see(walk)["places_taken"], 1)

    def test_removing_the_guest_takes_the_held_seat(self):
        walk = self.full_walk_with_pair_waiting()
        self.dropout(walk, self.raj)
        self.assertEqual(self.signup(walk, self.mary, guest_name=None), {"status": "going"})

    def test_guest_cannot_take_a_held_seat(self):
        self.raj, self.mary = self.member("Raj P"), self.member("Mary Olsen")
        walk = self.trip(places=2)
        self.signup(walk, self.raj)
        self.signup(walk, self.mary, guest_name="Tom")
        status, _ = self.call("POST", f"/trips/{walk}/signup", {"guest_name": "Jo"}, self.raj[2])
        self.assertEqual(status, 409)
        self.assertEqual(self.see(walk)["places_taken"], 1)

    def test_late_seat_goes_to_the_first_to_accept(self):
        walk = self.full_walk_with_pair_waiting()
        self.clock(LATE)
        self.dropout(walk, self.raj)
        self.assertEqual(self.signup(walk, self.sue)["status"], "waiting")
        self.assertIn("offer_late", self.kinds(self.sue[1]))
        self.assertIn("remove your guest", self.mails(self.mary[1], "offer_late")[0]["body"])
        self.assertEqual(self.accept(walk, self.mary)[0], 409)
        self.assertEqual(self.accept(walk, self.sue)[0], 200)
        self.assertEqual(self.going(walk), [self.sue[0]])
        self.assertIn("contacts_place_taken", self.kinds("chair@example.org"))

    def test_moving_the_trip_later_hands_out_a_seat_on_offer(self):
        walk = self.full_walk_with_pair_waiting()
        self.signup(walk, self.sue)
        self.clock(LATE)
        self.dropout(walk, self.raj)
        self.clear_mail()
        self.ok("PATCH", f"/trips/{walk}", {"starts_at": "2027-05-22T09:00:00Z"}, self.chair)
        self.assertEqual(self.kinds(self.sue[1]), ["promoted"])
        self.assertEqual(self.kinds(self.mary[1]), ["trip_changed"])


class OverFullTest(ServerTest):
    def test_cutting_places_removes_nobody(self):
        a, b, c = (self.member(n) for n in ("Ann A", "Ben B", "Cat C"))
        walk = self.trip(places=2)
        self.signup(walk, a)
        self.signup(walk, b)
        self.signup(walk, c)
        self.ok("PATCH", f"/trips/{walk}", {"places": 1}, self.chair)
        self.assertEqual(self.see(walk)["places_taken"], 2)
        self.dropout(walk, a)
        self.assertEqual(self.going(walk), [b[0]])
        self.dropout(walk, b)
        self.assertEqual(self.going(walk), [c[0]])
