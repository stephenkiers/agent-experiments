import sqlite3
import unittest

from helpers import LATE, START, ClubTest


class ReserveLimit(ClubTest):
    def show(self, trip):
        """The limit as the single trip and the list give it."""
        one = self.call("GET", f"/trips/{trip}", self.boss)["reserve_limit"]
        listed = self.call("GET", "/trips", self.boss)["trips"]
        self.assertEqual([t["reserve_limit"] for t in listed if t["id"] == trip], [one])
        return one

    def limited(self, limit, places=1):
        trip = self.trip(places=places)
        self.patch(trip, reserve_limit=limit)
        return trip

    def patch(self, trip, **body):
        self.call("PATCH", f"/trips/{trip}", self.boss, body)

    def full(self, who, trip, **body):
        self.refused("waiting_list_full", "POST", f"/trips/{trip}/signup", who["session"], body)

    def people(self, *names):
        return [self.member(name) for name in names]

    def test_default_set_keep_and_clear(self):
        trip = self.trip()
        self.assertIsNone(self.show(trip))
        self.patch(trip, reserve_limit=0)
        self.patch(trip, title="Valley walk")
        self.assertEqual(self.show(trip), 0)
        self.patch(trip, reserve_limit=None)
        self.assertIsNone(self.show(trip))
        made = self.call("POST", "/trips", self.boss,
                         {"title": "Other", "starts_at": START, "places": 1, "reserve_limit": 3})
        self.assertEqual(self.show(made["id"]), 3)

    def test_bad_values_are_refused_and_nothing_changes(self):
        trip = self.limited(2)
        for bad in (-1, 1.5, 2.0, "2", "", True, False, [2], 10**30):
            with self.subTest(bad=bad):
                self.refused("invalid_request", "PATCH", f"/trips/{trip}", self.boss,
                             {"title": "Changed", "reserve_limit": bad})
                self.refused("invalid_request", "POST", "/trips", self.boss,
                             {"title": "Other", "starts_at": START, "places": 1,
                              "reserve_limit": bad})
        self.assertEqual(self.show(trip), 2)
        listed = self.call("GET", "/trips", self.boss)["trips"]
        self.assertEqual([t["title"] for t in listed], ["Ridge walk"])

    def test_full_waiting_list_refuses_and_leaves_no_trace(self):
        ann, bob, cat = self.people("Ann Ash", "Bob Birch", "Cat Cole")
        trip = self.limited(1)
        self.signup(ann, trip)
        self.signup(bob, trip)
        sent = len(self.mail())
        self.full(cat, trip)
        self.assertEqual(self.me(cat, trip), {"status": "none"})
        self.assertEqual(len(self.mail()), sent)
        # Signing up again when already waiting is not a new place in the queue.
        self.assertEqual(self.signup(bob, trip), {"status": "waiting", "position": 1})
        self.dropout(bob, trip)
        self.assertEqual(self.signup(cat, trip), {"status": "waiting", "position": 1})

    def test_zero_means_no_waiting_list_and_pairs_count_once(self):
        ann, bob, cat = self.people("Ann Ash", "Bob Birch", "Cat Cole")
        trip = self.limited(0, places=2)
        self.signup(ann, trip)
        self.full(bob, trip, guest_name="Gil")  # one place free, two needed
        self.assertEqual(self.signup(cat, trip), {"status": "going"})
        self.full(bob, trip)
        self.patch(trip, reserve_limit=1)
        self.assertEqual(self.signup(bob, trip, guest_name="Gil"),
                         {"status": "waiting", "position": 1})

    def test_lowering_keeps_those_waiting_and_they_still_move_up(self):
        ann, bob, cat, dan = self.people("Ann Ash", "Bob Birch", "Cat Cole", "Dan Dale")
        trip = self.trip()
        for who in (ann, bob, cat):
            self.signup(who, trip)
        self.patch(trip, reserve_limit=0)
        self.assertEqual(self.me(cat, trip), {"status": "waiting", "position": 2})
        self.full(dan, trip)
        self.dropout(ann, trip)
        self.assertEqual(self.me(bob, trip), {"status": "going"})

    def test_late_window_free_place_with_a_full_list(self):
        ann, bob, cat = self.people("Ann Ash", "Bob Birch", "Cat Cole")
        trip = self.limited(1)
        self.signup(ann, trip)
        self.signup(bob, trip)
        self.at(LATE)
        self.dropout(ann, trip)  # the place is now offered to Bob, so Cat would have to wait
        cat["session"] = self.login(cat["email"])
        self.full(cat, trip)

    def test_copy_has_the_same_limit(self):
        for limit in (None, 0, 4):
            with self.subTest(limit=limit):
                new = self.call("POST", f"/trips/{self.limited(limit)}/copy", self.boss,
                                {"starts_at": START})["id"]
                self.assertEqual(self.show(new), limit)

    def test_database_from_before_the_change_is_upgraded(self):
        trip = self.trip()
        self.app.close()
        db = sqlite3.connect(self.data / "club.db")
        db.execute("ALTER TABLE trips DROP COLUMN reserve_limit")
        db.commit()
        db.close()
        self.open_app()
        self.assertIsNone(self.show(trip))
        self.patch(trip, reserve_limit=2)
        self.assertEqual(self.show(trip), 2)


if __name__ == "__main__":
    unittest.main()
