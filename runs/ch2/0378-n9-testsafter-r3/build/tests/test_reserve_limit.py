import os
import sqlite3
import unittest

from club import api
from club.errors import Refused
from support import ClubTest

START = "2027-05-01T08:00:00Z"
LATE = "2027-04-30T12:00:00Z"


class ReserveLimitTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cat = map(self.member, ("Ann", "Bob", "Cat"))

    def create(self, **extra):
        return self.call("POST", "/trips", self.boss,
                         {"title": "Walk", "starts_at": START, "places": 1, **extra})

    def limited(self, limit):
        return self.create(reserve_limit=limit)[1]["id"]

    def patch(self, trip, **data):
        return self.call("PATCH", f"/trips/{trip}", self.boss, data)

    def limit(self, trip):
        return self.show(trip, self.boss)["reserve_limit"]

    def full(self, trip, member, data=None, session=None):
        self.assertEqual(
            self.call("POST", f"/trips/{trip}/signup", session or member[1], data),
            (409, {"error": "waiting_list_full"}))

    def test_default_is_no_limit_and_every_view_has_it(self):
        trip = self.trip()
        for who in (self.ann, self.bob, self.cat):
            self.signup(trip, who)
        self.assertIsNone(self.show(trip, self.cat[1])["reserve_limit"])
        self.patch(trip, reserve_limit=4)
        self.assertEqual(self.ok("GET", "/trips", self.ann[1])["trips"][0]["reserve_limit"], 4)
        self.patch(trip, title="Longer walk")
        self.assertEqual(self.limit(trip), 4)
        self.patch(trip, reserve_limit=None)
        self.assertIsNone(self.limit(trip))

    def test_bad_values_are_refused_and_change_nothing(self):
        trip = self.limited(2)
        for value in (-1, 1.5, 2.0, "3", True, [], {}, 10**30):
            with self.subTest(value=value):
                self.assertEqual(self.create(reserve_limit=value)[0], 400)
                self.assertEqual(self.patch(trip, title="New", reserve_limit=value)[0], 400)
        self.assertEqual(self.limit(trip), 2)
        self.assertEqual(len(self.ok("GET", "/trips", self.boss)["trips"]), 1)

    def test_full_list_refuses_members_and_organisers_without_side_effects(self):
        trip = self.limited(1)
        self.signup(trip, self.ann)
        self.signup(trip, self.bob)
        sent, log = len(self.mail()), self.ok("GET", "/log", self.boss)["log"]
        self.full(trip, self.cat)
        self.full(trip, self.cat, {"member_id": self.cat[0]}, self.boss)
        with self.assertRaises(Refused) as refused:
            api.handle(self.club, "POST", f"/trips/{trip}/signup",
                       api.Request({}, {}, self.cat[1]))
        self.assertIn("waiting list", refused.exception.message)
        self.assertEqual(len(self.mail()), sent)
        self.assertEqual(self.ok("GET", "/log", self.boss)["log"], log)
        # Signing up again is not a new booking.
        self.assertEqual(self.signup(trip, self.bob), {"status": "waiting", "position": 1})
        # A drop-out moves Bob up, which makes room on the list.
        self.dropout(trip, self.ann)
        self.assertEqual(self.signup(trip, self.cat), {"status": "waiting", "position": 1})

    def test_zero_means_no_waiting_list_but_places_can_be_taken(self):
        trip = self.limited(0)
        self.assertEqual(self.signup(trip, self.ann), {"status": "going"})
        self.full(trip, self.bob)

    def test_a_pair_counts_as_one_booking(self):
        trip = self.limited(2)
        self.signup(trip, self.ann)
        self.signup(trip, self.bob, guest="Gil")
        self.assertEqual(self.signup(trip, self.cat), {"status": "waiting", "position": 2})

    def test_lowering_keeps_those_waiting(self):
        trip = self.limited(2)
        for who in (self.ann, self.bob, self.cat):
            self.signup(trip, who)
        self.assertEqual(self.patch(trip, reserve_limit=0)[0], 200)
        self.assertEqual(len(self.show(trip, self.boss)["waiting"]), 2)
        self.dropout(trip, self.ann)
        self.assertEqual(self.show(trip, self.bob[1])["me"], {"status": "going"})

    def test_late_window_newcomer_cannot_join_a_full_list(self):
        trip = self.limited(1)
        self.signup(trip, self.ann)
        self.signup(trip, self.bob)
        self.clock(LATE)
        self.dropout(trip, self.ann)  # offered to Bob, so a newcomer would have to wait
        self.full(trip, self.cat)
        self.assertEqual(self.ok("POST", f"/trips/{trip}/accept", self.bob[1]),
                         {"status": "going"})

    def test_copy_and_export_carry_it(self):
        trip = self.limited(0)
        copy = self.ok("POST", f"/trips/{trip}/copy", self.boss,
                       {"starts_at": "2027-06-01T08:00:00Z"})["id"]
        self.assertEqual(self.limit(copy), 0)
        unlimited = self.trip()
        exported = self.ok("GET", "/export", self.boss)["trips"]
        self.assertEqual({t["id"]: t["reserve_limit"] for t in exported},
                         {trip: 0, copy: 0, unlimited: None})
        self.assertEqual(self.call("GET", "/export", self.ann[1])[0], 403)

    def test_database_from_before_the_change_is_upgraded(self):
        trip = self.trip()
        self.club.db.close()
        old = sqlite3.connect(os.path.join(self.dir, "club.db"))
        old.execute("ALTER TABLE trips DROP COLUMN reserve_limit")
        old.commit()
        old.close()
        self.start()
        self.assertIsNone(self.limit(trip))
        self.assertEqual(self.patch(trip, reserve_limit=3)[0], 200)
        self.club.db.close()
        self.start()
        self.assertEqual(self.limit(trip), 3)


if __name__ == "__main__":
    unittest.main()
