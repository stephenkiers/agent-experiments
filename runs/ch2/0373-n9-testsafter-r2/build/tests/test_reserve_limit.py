import os
import sqlite3
import unittest

from support import ServerTest


class ReserveLimit(ServerTest):
    def limited(self, limit, places=1):
        trip = self.trip(places=places)
        self.ok("PATCH", f"/trips/{trip}", {"reserve_limit": limit}, self.boss)
        return trip

    def full(self, trip, session, **body):
        status, reply = self.call("POST", f"/trips/{trip}/signup", body, session)
        self.assertEqual((status, reply.get("error")), (409, "waiting_list_full"), reply)
        self.assertTrue(reply["message"])

    def test_set_on_create_and_edit_and_shown_everywhere(self):
        plain = self.trip()
        self.assertIsNone(self.show(plain, self.boss)["reserve_limit"])
        body = {"title": "Ridge", "starts_at": "2027-05-11T08:00:00Z", "places": 2, "reserve_limit": 3}
        trip = self.ok("POST", "/trips", body, self.boss)["id"]
        listed = self.ok("GET", "/trips", session=self.boss)["trips"]
        self.assertEqual([t["reserve_limit"] for t in listed], [None, 3])
        for value in (0, 5, None):
            self.ok("PATCH", f"/trips/{trip}", {"reserve_limit": value}, self.boss)
            self.assertEqual(self.show(trip, self.boss)["reserve_limit"], value)

    def test_bad_values_are_refused_and_change_nothing(self):
        trip = self.limited(2)
        for value in (-1, 1.5, 2.0, "2", True, [], {}, 10 ** 30):
            with self.subTest(value=value):
                self.refused("bad_request", "PATCH", f"/trips/{trip}", {"reserve_limit": value}, self.boss)
                self.refused("bad_request", "POST", "/trips",
                             {"title": "X", "starts_at": "2027-05-11T08:00:00Z", "places": 1,
                              "reserve_limit": value}, self.boss)
        self.assertEqual(self.show(trip, self.boss)["reserve_limit"], 2)
        self.assertEqual(len(self.ok("GET", "/trips", session=self.boss)["trips"]), 1)

    def test_full_list_refuses_and_leaves_no_trace(self):
        trip = self.limited(1)
        _, mary = self.member("Mary Obi")
        _, sam = self.member("Sam Lee")
        ann_id, ann = self.member("Ann Roe")
        self.signup(trip, mary)
        self.assertEqual(self.signup(trip, sam), {"status": "waiting", "position": 1})
        sent = len(self.mail())
        logged = len(self.ok("GET", "/log", session=self.boss)["log"])
        self.full(trip, ann)
        self.full(trip, self.boss, member_id=ann_id)
        self.assertEqual(self.show(trip, ann)["me"], {"status": "none"})
        self.assertEqual(len(self.mail()), sent)
        self.assertEqual(len(self.ok("GET", "/log", session=self.boss)["log"]), logged)
        # Those already booked can still repeat their sign-up.
        self.assertEqual(self.signup(trip, sam), {"status": "waiting", "position": 1})
        self.dropout(trip, sam)
        self.assertEqual(self.signup(trip, ann), {"status": "waiting", "position": 1})

    def test_zero_means_no_waiting_list_but_free_places_are_taken(self):
        trip = self.limited(0, places=2)
        _, mary = self.member("Mary Obi")
        _, sam = self.member("Sam Lee")
        self.assertEqual(self.signup(trip, mary), {"status": "going"})
        self.full(trip, sam, guest_name="Jo")
        self.assertEqual(self.signup(trip, sam), {"status": "going"})

    def test_lowering_keeps_those_waiting_and_they_still_move_up(self):
        trip = self.trip()
        sessions = [self.member(n)[1] for n in ("Mary Obi", "Sam Lee", "Ann Roe", "Bo Fox")]
        mary, sam, ann, bo = sessions
        for session in (mary, sam, ann):
            self.signup(trip, session)
        self.ok("PATCH", f"/trips/{trip}", {"reserve_limit": 0}, self.boss)
        self.assertEqual(len(self.show(trip, self.boss)["waiting"]), 2)
        self.full(trip, bo)
        self.dropout(trip, mary)
        self.assertEqual(self.show(trip, sam)["me"], {"status": "going"})
        self.assertEqual(self.show(trip, ann)["me"], {"status": "waiting", "position": 1})

    def test_late_window_free_place_kept_for_waiting_counts_against_limit(self):
        trip = self.trip()
        _, mary = self.member("Mary Obi")
        _, sam = self.member("Sam Lee")
        _, ann = self.member("Ann Roe")
        self.signup(trip, mary)
        self.signup(trip, sam)
        self.ok("PATCH", f"/trips/{trip}", {"reserve_limit": 1}, self.boss)
        self.clock("2027-05-09T12:00:00Z")
        self.dropout(trip, mary)
        sent = len(self.mail())
        self.full(trip, ann)
        self.assertEqual(len(self.mail()), sent)
        self.assertEqual(self.ok("POST", f"/trips/{trip}/accept", {}, sam), {"status": "going"})

    def test_copy_keeps_the_limit(self):
        for limit in (None, 0, 4):
            status, reply = self.call("POST", f"/trips/{self.limited(limit)}/copy",
                                      {"starts_at": "2027-06-10T08:00:00Z"}, self.boss)
            self.assertEqual(status, 201, reply)
            self.assertEqual(self.show(reply["id"], self.boss)["reserve_limit"], limit)

    @unittest.skipIf(sqlite3.sqlite_version_info < (3, 35), "SQLite cannot drop columns")
    def test_database_from_before_the_change(self):
        trip = self.trip()
        self.stop()
        db = sqlite3.connect(os.path.join(self.data, "club.db"))
        db.execute("ALTER TABLE trips DROP COLUMN reserve_limit")
        db.commit()
        db.close()
        self.start()
        self.assertIsNone(self.show(trip, self.boss)["reserve_limit"])
        self.ok("PATCH", f"/trips/{trip}", {"reserve_limit": 2}, self.boss)
        self.assertEqual(self.show(trip, self.boss)["reserve_limit"], 2)


if __name__ == "__main__":
    unittest.main()
