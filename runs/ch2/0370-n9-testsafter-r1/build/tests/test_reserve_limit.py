import os
import sqlite3
import tempfile
import unittest

from support import LATE, ServerTest

from club.db import SCHEMA, Database

FULL = "waiting list"


class ReserveLimit(ServerTest):
    def setUp(self):
        super().setUp()
        self.ann = self.member("Ann Ash")
        self.bob = self.member("Bob Birch")
        self.cat = self.member("Cat Cole")

    def limited(self, limit, places=1):
        return self.ok("POST", "/trips", self.chief, {
            "title": "Ridge walk", "starts_at": "2027-05-10T08:00:00Z",
            "places": places, "reserve_limit": limit})["id"]

    def set_limit(self, trip, limit):
        self.ok("PATCH", f"/trips/{trip}", self.chief, {"reserve_limit": limit})

    def limit_of(self, trip):
        listed = self.ok("GET", "/trips", self.chief)["trips"]
        one = self.ok("GET", f"/trips/{trip}", self.chief)["reserve_limit"]
        self.assertEqual([t["reserve_limit"] for t in listed if t["id"] == trip], [one])
        return one

    def refused(self, trip, who, body=None):
        before = (self.ok("GET", f"/trips/{trip}", self.chief),
                  self.ok("GET", "/log", self.chief), len(self.mail()))
        status, reply = self.call("POST", f"/trips/{trip}/signup", who[1], body or {})
        self.assertEqual(status, 409, reply)
        self.assertIn(FULL, reply["message"])
        self.assertEqual((self.ok("GET", f"/trips/{trip}", self.chief),
                          self.ok("GET", "/log", self.chief), len(self.mail())), before)

    def test_no_limit_by_default_and_it_can_be_set_and_cleared(self):
        trip = self.trip()
        self.assertIsNone(self.limit_of(trip))
        for value in (0, 3, None):
            self.set_limit(trip, value)
            self.assertEqual(self.limit_of(trip), value)
        self.set_limit(trip, 2)
        self.ok("PATCH", f"/trips/{trip}", self.chief, {"title": "Another"})
        self.assertEqual(self.limit_of(trip), 2)

    def test_anything_else_is_refused(self):
        trip = self.limited(2)
        for value in (-1, 1.5, 2.0, "2", "", True, [], {}, 10**30):
            for method, path, body in (
                    ("PATCH", f"/trips/{trip}", {"reserve_limit": value}),
                    ("POST", "/trips", {"title": "x", "places": 1, "reserve_limit": value,
                                        "starts_at": "2027-05-10T08:00:00Z"})):
                status, reply = self.call(method, path, self.chief, body)
                self.assertEqual(status, 400, repr(value))
                self.assertIn(FULL, reply["message"])
        self.assertEqual(self.limit_of(trip), 2)
        self.assertEqual(len(self.ok("GET", "/trips", self.chief)["trips"]), 1)

    def test_a_full_list_refuses_and_changes_nothing(self):
        trip = self.limited(1)
        self.signup(trip, self.ann)
        self.assertEqual(self.signup(trip, self.bob), {"status": "waiting", "position": 1})
        self.refused(trip, self.cat)
        self.refused(trip, ("", self.chief), {"member_id": self.cat[0]})
        self.assertEqual(self.signup(trip, self.bob), {"status": "waiting", "position": 1})
        self.drop(trip, self.ann)  # Bob moves up, so there is room to wait again
        self.assertEqual(self.signup(trip, self.cat), {"status": "waiting", "position": 1})

    def test_zero_means_no_waiting_list(self):
        trip = self.limited(0, places=2)
        self.assertEqual(self.signup(trip, self.ann), {"status": "going"})
        self.refused(trip, self.bob, {"guest_name": "Gus"})  # one place, two people
        self.assertEqual(self.signup(trip, self.bob), {"status": "going"})
        self.refused(trip, self.cat)

    def test_a_member_and_guest_count_as_one_booking(self):
        trip = self.limited(2)
        self.signup(trip, self.ann)
        self.signup(trip, self.bob, guest="Gus")
        self.assertEqual(self.signup(trip, self.cat), {"status": "waiting", "position": 2})

    def test_lowering_the_limit_keeps_those_waiting(self):
        trip = self.limited(None)
        for who in (self.ann, self.bob, self.cat):
            self.signup(trip, who)
        self.set_limit(trip, 0)
        self.assertEqual(len(self.ok("GET", f"/trips/{trip}", self.chief)["waiting"]), 2)
        self.drop(trip, self.ann)
        self.assertEqual(self.status(trip, self.bob), "going")
        self.assertEqual(self.status(trip, self.cat), "waiting")

    def test_late_window(self):
        trip = self.limited(0)
        self.clock(LATE)
        self.assertEqual(self.signup(trip, self.ann), {"status": "going"})
        self.refused(trip, self.bob)

        other = self.limited(None)
        self.signup(other, self.ann)
        self.signup(other, self.bob)
        self.set_limit(other, 1)
        self.drop(other, self.ann)  # free, but only for those already waiting
        self.refused(other, self.cat)

    def test_copy_has_the_same_limit(self):
        for limit in (None, 0, 4):
            new = self.ok("POST", f"/trips/{self.limited(limit)}/copy", self.chief,
                          {"starts_at": "2027-06-14T08:00:00Z"})["id"]
            self.assertEqual(self.limit_of(new), limit)


class OlderDatabase(unittest.TestCase):
    def test_trips_saved_before_the_limit_have_none(self):
        old_schema = SCHEMA.replace(
            ",\n    reserve_limit INTEGER             -- most bookings waiting; NULL: no limit", "")
        self.assertNotIn("reserve_limit", old_schema)
        with tempfile.TemporaryDirectory() as folder:
            connection = sqlite3.connect(os.path.join(folder, "club.db"))
            connection.executescript(old_schema)
            connection.execute("""INSERT INTO trips (title, description, starts_at, places)
                                  VALUES ('Old walk', '', '2027-05-10T08:00:00Z', 4)""")
            connection.commit()
            connection.close()
            Database(folder)
            with Database(folder).transaction() as db:
                row = db.execute("SELECT title, reserve_limit FROM trips").fetchone()
            self.assertEqual(tuple(row), ("Old walk", None))


if __name__ == "__main__":
    unittest.main()
