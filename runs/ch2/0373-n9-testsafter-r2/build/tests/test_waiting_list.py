import unittest

from support import ServerTest


class WaitingList(ServerTest):
    def test_first_waiting_moves_up_automatically(self):
        trip = self.trip(places=1)
        (_, ann), (_, bob), (_, cat) = (self.member(n) for n in ("Ann A", "Bob B", "Cat C"))
        self.assertEqual(self.signup(trip, ann), {"status": "going"})
        self.assertEqual(self.signup(trip, bob), {"status": "waiting", "position": 1})
        self.assertEqual(self.signup(trip, cat), {"status": "waiting", "position": 2})
        self.assertEqual(self.dropout(trip, ann), {"status": "not_going"})
        self.assertEqual(self.dropout(trip, ann), {"status": "not_going"})  # double click
        self.assertEqual(self.show(trip, bob)["me"], {"status": "going"})
        self.assertEqual(len(self.mail("promoted", "bob@example.org")), 1)
        self.assertEqual(self.show(trip, cat)["me"], {"status": "waiting", "position": 1})

    def test_pair_is_passed_over_for_one_place_but_stays_first(self):
        trip = self.trip(places=2)
        (_, ann), (_, bob), (_, cat), (_, dan) = (self.member(n) for n in ("Ann A", "Bob B", "Cat C", "Dan D"))
        self.signup(trip, ann)
        self.signup(trip, bob)
        self.signup(trip, cat, guest_name="Gus")
        self.signup(trip, dan)
        self.dropout(trip, ann)
        self.assertEqual(self.show(trip, dan)["me"], {"status": "going"})
        self.assertEqual(self.show(trip, cat)["me"], {"status": "waiting", "position": 1})
        self.dropout(trip, bob)
        self.dropout(trip, dan)
        self.assertEqual(self.show(trip, cat)["me"], {"status": "going"})
        self.assertEqual(self.show(trip, cat)["places_taken"], 2)

    def test_guest_rules(self):
        trip = self.trip(places=2)
        (_, ann), (_, bob) = self.member("Ann A"), self.member("Bob B")
        self.signup(trip, ann)
        self.signup(trip, bob)
        self.refused("no_room_for_guest", "POST", f"/trips/{trip}/signup", {"guest_name": "Gus"}, ann)
        self.dropout(trip, bob)
        self.signup(trip, ann, guest_name="Gus")
        self.refused("guest_limit", "POST", f"/trips/{trip}/signup", {"guest_name": "Hal"}, ann)
        self.assertEqual(self.dropout(trip, ann, guest_only=True), {"status": "going"})
        self.assertEqual(self.show(trip, ann)["places_taken"], 1)

    def test_late_place_is_offered_and_first_to_accept_wins(self):
        trip = self.trip(places=1)
        (_, ann), (_, bob), (_, cat), (_, dan) = (self.member(n) for n in ("Ann A", "Bob B", "Cat C", "Dan D"))
        self.signup(trip, ann)
        self.signup(trip, bob)
        self.signup(trip, cat)
        self.clock("2027-05-09T12:00:00Z")
        self.dropout(trip, ann)
        self.assertEqual(self.show(trip, bob)["me"], {"status": "offered"})
        self.assertEqual(len(self.mail("place_offered")), 2)
        # A newcomer does not jump in: they join the list and are told a place is free.
        self.assertEqual(self.signup(trip, dan), {"status": "waiting", "position": 3, "place_free": True})
        self.assertEqual(self.ok("POST", f"/trips/{trip}/accept", {}, cat), {"status": "going"})
        self.assertEqual({m["to"] for m in self.mail("place_taken")}, {"bob@example.org", "dan@example.org"})
        self.refused("place_gone", "POST", f"/trips/{trip}/accept", {}, bob)
        self.assertTrue(any("Cat C" in m["body"] for m in self.mail("contact_news")))

    def test_empty_place_alert_near_the_start(self):
        trip = self.trip(places=1)
        (_, ann), (_, bob) = self.member("Ann A"), self.member("Bob B")
        self.signup(trip, ann)
        self.signup(trip, bob)
        self.clock("2027-05-09T12:00:00Z")
        self.dropout(trip, ann)
        self.assertEqual(self.mail("empty_place"), [])
        self.clock("2027-05-10T02:00:00Z")  # six hours before
        self.assertEqual(len(self.mail("empty_place", "boss@example.org")), 1)

    def test_adding_places_promotes_and_removing_places_throws_nobody_off(self):
        trip = self.trip(places=1)
        (_, ann), (_, bob) = self.member("Ann A"), self.member("Bob B")
        self.signup(trip, ann)
        self.signup(trip, bob)
        self.ok("PATCH", f"/trips/{trip}", {"places": 2}, self.boss)
        self.ok("PATCH", f"/trips/{trip}", {"places": 1}, self.boss)
        self.assertEqual(self.show(trip, ann)["places_taken"], 2)

    def test_nothing_changes_once_started(self):
        trip = self.trip()
        _, ann = self.member("Ann A")
        self.signup(trip, ann)
        self.clock("2027-05-10T08:00:00Z")
        self.refused("trip_started", "POST", f"/trips/{trip}/dropout", {}, ann)
        self.refused("trip_started", "PATCH", f"/trips/{trip}", {"places": 5}, self.boss)
        self.assertEqual(self.show(trip, ann)["me"], {"status": "going"})


if __name__ == "__main__":
    unittest.main()
