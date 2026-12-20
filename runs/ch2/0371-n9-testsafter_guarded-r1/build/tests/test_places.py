import unittest

from helpers import ClubTest


class WaitingList(ClubTest):
    def test_first_waiting_is_promoted_and_told(self):
        a, b, c = self.member("Ann A"), self.member("Bob B"), self.member("Cat C")
        trip = self.trip()
        self.assertEqual(self.signup(trip, a), {"status": "going"})
        self.assertEqual(self.signup(trip, b), {"status": "waiting", "position": 1})
        self.assertEqual(self.signup(trip, c), {"status": "waiting", "position": 2})
        self.drop(trip, a)
        self.assertEqual(self.me(trip, b)["status"], "going")
        self.assertEqual(self.me(trip, c)["position"], 1)
        self.assertEqual(len(self.outbox("promoted", b[1])), 1)

    def test_pair_is_passed_over_but_stays_first(self):
        a, b, pair, single = (self.member(n) for n in ("Ann A", "Bob B", "Cat C", "Dan D"))
        trip = self.trip(places=2)
        self.signup(trip, a)
        self.signup(trip, b)
        self.signup(trip, pair, guest_name="Gus")
        self.signup(trip, single)
        self.drop(trip, a)
        self.assertEqual(self.me(trip, single)["status"], "going")
        self.assertEqual(self.me(trip, pair)["position"], 1)
        self.drop(trip, b)
        self.drop(trip, single)
        self.assertEqual(self.me(trip, pair)["status"], "going")
        self.assertEqual(self.me(trip, pair)["guest_name"], "Gus")

    def test_lone_place_is_offered_to_pairs_in_turn_and_held(self):
        a, first, second, late = (self.member(n) for n in ("Ann A", "Bob B", "Cat C", "Dan D"))
        trip = self.trip()
        self.signup(trip, a)
        self.signup(trip, first, guest_name="Gus")
        self.signup(trip, second, guest_name="Hal")
        self.drop(trip, a)
        self.assertEqual(self.me(trip, first)["status"], "offered")
        self.assertEqual(self.me(trip, second)["status"], "waiting")
        self.assertEqual(self.signup(trip, late)["status"], "waiting")  # held: can't jump in
        self.drop(trip, late)
        self.forward(hours=25)
        self.assertEqual(self.me(trip, first)["status"], "waiting")
        self.assertEqual(self.me(trip, second)["status"], "offered")
        self.assertEqual(self.call("POST", f"/trips/{trip}/accept", second[2]),
                         {"status": "going"})
        self.assertIsNone(self.me(trip, second)["guest_name"])

    def test_once_every_pair_has_passed_a_single_gets_the_place(self):
        a, pair, late = (self.member(n) for n in ("Ann A", "Bob B", "Cat C"))
        trip = self.trip()
        self.signup(trip, a)
        self.signup(trip, pair, guest_name="Gus")
        self.drop(trip, a)
        self.forward(hours=25)
        self.assertEqual(self.signup(trip, late), {"status": "going"})

    def test_last_day_is_first_to_accept(self):
        a, b, c, d = (self.member(n) for n in ("Ann A", "Bob B", "Cat C", "Dan D"))
        trip = self.trip()
        for who in (a, b, c):
            self.signup(trip, who)
        self.clock("2027-04-30T12:00:00Z")
        self.drop(trip, a)
        for who in (b, c):
            self.assertEqual(self.me(trip, who)["status"], "offered")
            self.assertEqual(len(self.outbox("place_free", who[1])), 1)
        self.assertEqual(len(self.outbox("late_dropout")), 1)
        self.assertEqual(self.signup(trip, d), {"status": "waiting", "position": 3})
        self.assertEqual(self.me(trip, d)["status"], "offered")
        self.call("POST", f"/trips/{trip}/accept", c[2])
        self.call("POST", f"/trips/{trip}/accept", b[2], expect=409)

    def test_offer_held_into_the_last_day_becomes_first_to_accept(self):
        a, pair = self.member("Ann A"), self.member("Bob B")
        trip = self.trip()
        self.signup(trip, a)
        self.signup(trip, pair, guest_name="Gus")
        self.clock("2027-04-29T20:00:00Z")
        self.drop(trip, a)
        self.assertEqual(self.me(trip, pair)["offer_expires_at"], "2027-04-30T08:00:00Z")
        self.forward(hours=13)
        self.assertEqual(self.me(trip, pair)["offer_expires_at"], "2027-05-01T08:00:00Z")
        self.assertEqual(len(self.outbox("place_free", pair[1])), 1)

    def test_guest_never_waits_alone_and_cannot_be_added_when_full(self):
        a, b = self.member("Ann A"), self.member("Bob B")
        trip = self.trip(places=2)
        self.signup(trip, a)
        self.signup(trip, b)
        self.call("POST", f"/trips/{trip}/signup", a[2], {"guest_name": "Gus"}, expect=409)
        self.assertEqual(self.me(trip, a)["status"], "going")
        self.drop(trip, b)
        self.signup(trip, a, guest_name="Gus")
        self.call("DELETE", f"/trips/{trip}/guest", a[2])
        self.assertIsNone(self.me(trip, a)["guest_name"])

    def test_fewer_places_keeps_everyone(self):
        a, b = self.member("Ann A"), self.member("Bob B")
        trip = self.trip(places=2)
        self.signup(trip, a)
        self.signup(trip, b)
        shown = self.call("PATCH", f"/trips/{trip}", self.boss, {"places": 1})
        self.assertEqual((shown["places"], shown["places_taken"]), (1, 2))

    def test_nothing_changes_after_the_start(self):
        a = self.member("Ann A")
        trip = self.trip()
        self.signup(trip, a)
        self.clock("2027-05-01T08:00:00Z")
        reply = self.call("POST", f"/trips/{trip}/dropout", a[2], expect=409)
        self.assertIn("started", reply["message"])
        self.assertEqual(self.me(trip, a)["status"], "going")


class Reminders(ClubTest):
    def test_sent_once_at_nine_club_time(self):
        a = self.member("Ann A")
        self.signup(self.trip(), a)
        self.forward(days=27, hours=19, minutes=59)     # 29 April 07:59 UTC = 08:59 BST
        self.assertEqual(self.outbox("reminder"), [])
        self.forward(minutes=1)
        self.forward(hours=1)
        self.assertEqual(len(self.outbox("reminder", a[1])), 1)
        self.assertIn("09:00", self.outbox("reminder")[0]["body"])

    def test_late_signup_reminded_at_once_but_not_again_on_rejoining(self):
        a = self.member("Ann A")
        trip = self.trip()
        self.clock("2027-04-30T12:00:00Z")
        self.signup(trip, a)
        self.drop(trip, a)
        self.signup(trip, a)
        self.assertEqual(len(self.outbox("reminder")), 1)
        self.call("PATCH", f"/trips/{trip}", self.boss, {"starts_at": "2027-05-02T08:00:00Z"})
        self.assertEqual(len(self.outbox("reminder")), 2)

    def test_none_after_the_start(self):
        a = self.member("Ann A")
        self.signup(self.trip(), a)
        self.clock("2027-05-01T09:00:00Z")      # as if the server had been down
        self.app.tick()
        self.assertEqual(self.outbox("reminder"), [])


if __name__ == "__main__":
    unittest.main()
