import os
import sqlite3
import unittest

from tests.support import ClubTest, TRIP, LATE

NEXT = "2027-06-05T08:00:00Z"


class ReserveLimit(ClubTest):
    def setUp(self):
        super().setUp()
        self.a, self.b, self.c, self.d = [self.member(n) for n in ("Ann", "Bob", "Cat", "Dan")]

    def make(self, places=1, **extra):
        body = {"title": "Peak walk", "starts_at": TRIP, "places": places, **extra}
        return self.ok("POST", "/trips", body, self.org, status=201)["id"]

    def limit(self, trip, value):
        return self.ok("PATCH", f"/trips/{trip}", {"reserve_limit": value}, self.org)

    def full(self, trip, person, body=None):
        self.clear_mail()
        self.refused(409, "POST", f"/trips/{trip}/signup", body or {}, person.session)
        self.assertEqual(self.me(trip, person)["status"], "none")
        self.assertEqual(self.mail(), [])

    def test_no_limit_by_default_and_everyone_sees_it(self):
        trip = self.make()
        self.assertIsNone(self.view(trip)["reserve_limit"])
        self.assertIsNone(self.view(trip, self.a)["reserve_limit"])
        for p in (self.a, self.b, self.c, self.d):
            self.signup(trip, p)
        self.limit(trip, 3)
        listed = self.ok("GET", "/trips", session=self.a.session)["trips"]
        self.assertEqual(listed[0]["reserve_limit"], 3)

    def test_a_full_waiting_list_refuses_until_someone_leaves(self):
        trip = self.make(reserve_limit=1)
        self.signup(trip, self.a)
        self.assertEqual(self.signup(trip, self.b), {"status": "waiting", "position": 1})
        self.full(trip, self.c)
        self.assertEqual(self.signup(trip, self.b), {"status": "waiting", "position": 1})
        self.dropout(trip, self.b)
        self.assertEqual(self.signup(trip, self.c), {"status": "waiting", "position": 1})

    def test_zero_means_no_waiting_list_even_for_organisers(self):
        trip = self.make(reserve_limit=0)
        self.assertEqual(self.signup(trip, self.a), {"status": "going"})
        self.full(trip, self.b)
        self.refused(409, "POST", f"/trips/{trip}/signup", {"member_id": self.b.id}, self.org)

    def test_limit_counts_bookings_not_people(self):
        trip = self.make(reserve_limit=2)
        self.signup(trip, self.a)
        self.signup(trip, self.b, guest="Gil")
        self.assertEqual(self.signup(trip, self.c)["position"], 2)
        self.full(trip, self.d)

    def test_a_guest_who_does_not_fit_is_refused_but_a_solo_place_is_open(self):
        trip = self.make(reserve_limit=0)
        self.full(trip, self.a, {"guest_name": "Gil"})
        self.assertEqual(self.signup(trip, self.a), {"status": "going"})

    def test_lowering_keeps_those_waiting_and_null_lifts_the_limit(self):
        trip = self.make()
        for p in (self.a, self.b, self.c):
            self.signup(trip, p)
        self.assertEqual(self.limit(trip, 0)["waiting_count"], 2)
        self.full(trip, self.d)
        self.dropout(trip, self.a)
        self.assertEqual(self.me(trip, self.b)["status"], "going")
        self.assertEqual(self.me(trip, self.c)["position"], 1)
        self.assertIsNone(self.limit(trip, None)["reserve_limit"])
        self.assertEqual(self.signup(trip, self.d)["position"], 2)

    def test_late_window_free_place_with_a_full_list(self):
        trip = self.make(reserve_limit=1)
        self.signup(trip, self.a)
        self.signup(trip, self.b)
        self.at(LATE)
        self.dropout(trip, self.a)
        self.full(trip, self.c)
        self.assertEqual(self.accept(trip, self.b), {"status": "going"})

    def test_anything_else_is_refused(self):
        trip = self.make(reserve_limit=2)
        for bad in (-1, 1.5, 2.0, "3", "", True, False, [], {}):
            self.refused(400, "PATCH", f"/trips/{trip}", {"reserve_limit": bad}, self.org)
            self.refused(400, "POST", "/trips", {"title": "X", "starts_at": TRIP, "places": 1,
                                                 "reserve_limit": bad}, self.org)
        self.assertEqual(self.view(trip)["reserve_limit"], 2)
        self.assertEqual(len(self.ok("GET", "/trips", session=self.org)["trips"]), 1)
        self.limit(trip, 10**30)   # a whole number, however large

    def test_a_copy_has_the_same_limit(self):
        for value in (None, 0, 4):
            new = self.ok("POST", f"/trips/{self.make(reserve_limit=value)}/copy",
                          {"starts_at": NEXT}, self.org, status=201)["id"]
            self.assertEqual(self.view(new)["reserve_limit"], value)

    def test_export_carries_it_for_organisers(self):
        self.make(reserve_limit=4)
        self.make()
        trips = self.ok("GET", "/export", session=self.org)["trips"]
        self.assertEqual([t["reserve_limit"] for t in trips], [4, None])
        self.refused(403, "GET", "/export", session=self.a.session)

    def test_a_database_from_before_this_change_still_opens(self):
        trip = self.make()
        self.app.stop()
        conn = sqlite3.connect(os.path.join(self.data, "club.db"))
        conn.execute("ALTER TABLE trips DROP COLUMN reserve_limit")
        conn.close()
        self.boot()
        self.assertIsNone(self.view(trip)["reserve_limit"])


if __name__ == "__main__":
    unittest.main()
