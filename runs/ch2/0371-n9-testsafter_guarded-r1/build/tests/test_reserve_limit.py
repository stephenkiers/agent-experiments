import json
import sqlite3
import unittest

from helpers import ClubTest

from club import transfer
from club.app import App
from club.db import SCHEMA, Database

NO_LIST = "There isn't room on this trip, and it has no waiting list."
LIST_FULL = "There isn't room on this trip, and its waiting list is full."


class ReserveLimit(ClubTest):
    def limit(self, trip, value, expect=None):
        return self.call("PATCH", f"/trips/{trip}", self.boss, {"reserve_limit": value},
                         expect=expect)

    def shown(self, trip):
        return self.call("GET", f"/trips/{trip}", self.boss)

    def refused(self, trip, who, message, **body):
        reply = self.call("POST", f"/trips/{trip}/signup", who[2], body, expect=409)
        self.assertEqual(reply, {"message": message})

    def people(self, *names):
        return [self.member(name) for name in names]

    def test_default_set_clear_and_shown_in_list_and_trip(self):
        a = self.member("Ann A")
        trip = self.trip()
        for value in (None, 0, 3, None):
            self.limit(trip, value)
            self.assertEqual(self.call("GET", f"/trips/{trip}", a[2])["reserve_limit"], value)
            self.assertEqual(self.call("GET", "/trips", a[2])["trips"][0]["reserve_limit"], value)

    def test_bad_values_are_refused_and_change_nothing(self):
        trip = self.trip()
        self.limit(trip, 2)
        body = {"title": "Ridge", "starts_at": "2027-05-01T08:00:00Z", "places": 1}
        for bad in (-1, 1.5, 2.0, "2", True, [], {}, 100001, 2**70):
            with self.subTest(bad=bad):
                self.assertTrue(self.limit(trip, bad, expect=400)["message"])
                reply = self.call("POST", "/trips", self.boss, dict(body, reserve_limit=bad),
                                  expect=400)
                self.assertTrue(reply["message"])
        self.assertEqual(self.shown(trip)["reserve_limit"], 2)
        self.assertEqual(len(self.call("GET", "/trips", self.boss)["trips"]), 1)

    def test_full_list_refuses_and_counts_bookings_not_places(self):
        a, b, c, d = self.people("Ann A", "Bob B", "Cat C", "Dan D")
        trip = self.trip()
        self.limit(trip, 2)
        self.signup(trip, a)
        self.signup(trip, b, guest_name="Gus")
        self.assertEqual(self.signup(trip, c), {"status": "waiting", "position": 2})
        mails = len(self.outbox())
        self.refused(trip, d, LIST_FULL)
        self.assertEqual(len(self.outbox()), mails)
        self.assertEqual(len(self.shown(trip)["waiting"]), 2)
        # Those already on the list can still ask where they stand.
        self.assertEqual(self.signup(trip, c), {"status": "waiting", "position": 2})

    def test_zero_means_no_waiting_list(self):
        a, b = self.people("Ann A", "Bob B")
        trip = self.trip(places=2)
        self.limit(trip, 0)
        self.assertEqual(self.signup(trip, a, guest_name="Gus"), {"status": "going"})
        self.refused(trip, b, NO_LIST)

    def test_lowering_the_limit_keeps_those_waiting(self):
        a, b, c, d = self.people("Ann A", "Bob B", "Cat C", "Dan D")
        trip = self.trip()
        for who in (a, b, c):
            self.signup(trip, who)
        self.limit(trip, 0)
        self.assertEqual(len(self.shown(trip)["waiting"]), 2)
        self.refused(trip, d, NO_LIST)
        self.drop(trip, a)
        self.assertEqual(self.me(trip, b)["status"], "going")

    def test_lone_place_can_be_taken_past_a_waiting_pair(self):
        a, b, c, d = self.people("Ann A", "Bob B", "Cat C", "Dan D")
        trip = self.trip(places=2)
        self.signup(trip, a)
        self.signup(trip, b)
        self.signup(trip, c, guest_name="Gus")
        self.limit(trip, 1)
        self.drop(trip, a)
        self.refused(trip, d, LIST_FULL)        # held for the pair while offered
        self.forward(hours=25)                  # offer lapses
        self.assertEqual(self.signup(trip, d), {"status": "going"})

    def test_late_window(self):
        a, b, c, d = self.people("Ann A", "Bob B", "Cat C", "Dan D")
        trip = self.trip()
        self.signup(trip, a)
        self.signup(trip, b)
        self.limit(trip, 1)
        self.clock("2027-04-30T12:00:00Z")
        self.drop(trip, a)
        self.refused(trip, c, LIST_FULL)        # would only join the queue for it
        self.drop(trip, b)
        self.limit(trip, 0)
        self.assertEqual(self.signup(trip, d), {"status": "going"})

    def test_copy_has_the_same_limit(self):
        trip = self.trip()
        for value in (0, None):
            self.limit(trip, value)
            new = self.call("POST", f"/trips/{trip}/copy", self.boss,
                            {"starts_at": "2027-06-01T08:00:00Z"})["id"]
            self.assertEqual(self.shown(new)["reserve_limit"], value)

    def test_export_carries_it_and_older_exports_load(self):
        self.limit(self.trip(), 4)
        data = self.call("GET", "/export", self.boss)
        self.assertEqual(data["trips"][0]["reserve_limit"], 4)
        old = json.loads(json.dumps(data))
        del old["trips"][0]["reserve_limit"]
        for name, sent, expected in (("new", data, 4), ("old", old, None)):
            path = self.data / f"{name}.json"
            path.write_text(json.dumps(sent))
            app = App(self.data / name)
            self.addCleanup(app.db.close)
            with app.work() as work:
                transfer.load(work, path)
                self.assertEqual(transfer.export(work)["trips"][0]["reserve_limit"], expected)

    def test_database_from_before_is_upgraded(self):
        line = ",\n    reserve_limit INTEGER                   -- NULL for no limit"
        self.assertIn(line, SCHEMA)
        folder = self.data / "old"
        folder.mkdir()
        old = sqlite3.connect(folder / "club.db")
        old.executescript(SCHEMA.replace(line, ""))
        old.execute("INSERT INTO trips (title, starts_at, places) VALUES ('Old', 'x', 1)")
        old.commit()
        old.close()
        for _ in range(2):      # the second start must not try to add it again
            db = Database(folder)
            self.assertIsNone(db.conn.execute("SELECT reserve_limit FROM trips").fetchone()[0])
            db.close()

    def test_cannot_be_changed_once_started(self):
        trip = self.trip()
        self.clock("2027-05-01T08:00:00Z")
        self.limit(trip, 1, expect=409)


if __name__ == "__main__":
    unittest.main()
