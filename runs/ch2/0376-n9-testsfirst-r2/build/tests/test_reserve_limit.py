import sqlite3
import unittest

from support import LATE, ServerCase

NEXT = "2027-06-12T09:00:00Z"


class ReserveLimit(ServerCase):
    def limited(self, limit, places=1):
        return self.ok("POST", "/trips", {"title": "Ridge walk", "starts_at": "2027-05-15T09:00:00Z",
                       "places": places, "reserve_limit": limit}, self.boss)["id"]

    def patch(self, t, **body):
        return self.ok("PATCH", f"/trips/{t}", body, self.boss)

    def full(self, t, person, **body):
        status, reply = self.call("POST", f"/trips/{t}/signup", body, person.session)
        self.assertEqual((status, reply.get("error")), (409, "waiting_list_full"), reply)
        self.assertTrue(reply["message"])

    def waiting(self, t):
        return [w["member_id"] for w in self.view(t, self.boss)["waiting"]]

    def test_default_is_no_limit_and_every_trip_shows_it(self):
        a, b = self.trip(), self.limited(3)
        self.assertIsNone(self.view(a, self.boss)["reserve_limit"])
        self.assertEqual(self.view(b, self.boss)["reserve_limit"], 3)
        listed = self.ok("GET", "/trips", session=self.boss)["trips"]
        self.assertEqual({t["id"]: t["reserve_limit"] for t in listed}, {a: None, b: 3})

    def test_patch_sets_and_clears(self):
        t = self.trip()
        self.assertEqual(self.patch(t, reserve_limit=0)["reserve_limit"], 0)
        self.assertEqual(self.patch(t, title="Moor walk")["reserve_limit"], 0)
        self.assertIsNone(self.patch(t, reserve_limit=None)["reserve_limit"])

    def test_bad_values_are_refused(self):
        t = self.limited(2)
        for bad in (-1, 1.5, 2.0, "2", "", True, False, [], {}, 10 ** 30):
            self.refused("bad_request", "PATCH", f"/trips/{t}", {"reserve_limit": bad}, self.boss)
            self.refused("bad_request", "POST", "/trips", {"title": "x", "starts_at": NEXT,
                         "places": 1, "reserve_limit": bad}, self.boss)
        self.assertEqual(self.view(t, self.boss)["reserve_limit"], 2)
        self.assertEqual(len(self.ok("GET", "/trips", session=self.boss)["trips"]), 1)

    def test_full_waiting_list_refuses(self):
        ann, bob, cat = self.member("Ann"), self.member("Bob"), self.member("Cat")
        t = self.limited(1)
        self.signup(t, ann)
        self.assertEqual(self.signup(t, bob), {"status": "waiting", "position": 1})
        self.full(t, cat)
        self.assertEqual(self.view(t, cat.session)["me"], {"status": "none"})
        self.assertEqual(self.signup(t, bob), {"status": "waiting", "position": 1})   # second click
        self.refused("waiting_list_full", "POST", f"/trips/{t}/signup",
                     {"member_id": cat.id}, self.boss)
        self.dropout(t, bob)
        self.assertEqual(self.signup(t, cat), {"status": "waiting", "position": 1})

    def test_zero_means_no_waiting_list(self):
        ann, bob = self.member("Ann"), self.member("Bob")
        t = self.limited(0)
        self.assertEqual(self.signup(t, ann), {"status": "going"})
        self.full(t, bob)
        self.assertEqual(self.waiting(t), [])

    def test_counts_bookings_not_people(self):
        ann, bob, cat = self.member("Ann"), self.member("Bob"), self.member("Cat")
        t = self.limited(2)
        self.signup(t, ann)
        self.signup(t, bob, guest_name="Gil")
        self.assertEqual(self.signup(t, cat), {"status": "waiting", "position": 2})

    def test_pair_that_would_wait_is_refused_but_one_fits(self):
        ann = self.member("Ann")
        t = self.limited(0)
        self.full(t, ann, guest_name="Gil")
        self.assertEqual(self.signup(t, ann), {"status": "going"})

    def test_waiting_member_can_still_add_a_guest(self):
        ann, bob = self.member("Ann"), self.member("Bob")
        t = self.limited(1)
        self.signup(t, ann)
        self.signup(t, bob)
        self.assertEqual(self.signup(t, bob, guest_name="Gil"),
                         {"status": "waiting", "position": 1})

    def test_lowering_keeps_those_waiting(self):
        ann, bob, cat, dee = [self.member(n) for n in ("Ann", "Bob", "Cat", "Dee")]
        t = self.trip()
        for p in (ann, bob, cat):
            self.signup(t, p)
        self.patch(t, reserve_limit=0)
        self.assertEqual(self.waiting(t), [bob.id, cat.id])
        self.full(t, dee)
        self.dropout(t, ann)        # they still move up
        self.assertEqual(self.waiting(t), [cat.id])

    def test_late_free_place_is_still_held_for_the_list(self):
        ann, bob, cat = self.member("Ann"), self.member("Bob"), self.member("Cat")
        t = self.limited(1)
        self.signup(t, ann)
        self.signup(t, bob)
        self.clock(LATE)
        self.dropout(t, ann)
        self.full(t, cat)
        self.assertEqual(self.ok("POST", f"/trips/{t}/accept", session=bob.session),
                         {"status": "going"})

    def test_copy_has_the_same_limit(self):
        for limit in (None, 0, 4):
            t = self.limited(limit)
            new = self.ok("POST", f"/trips/{t}/copy", {"starts_at": NEXT}, self.boss)["id"]
            self.assertEqual(self.view(new, self.boss)["reserve_limit"], limit)

    def test_database_from_before_still_loads(self):
        t = self.trip()
        self.stop()
        conn = sqlite3.connect(self.data / "club.db")
        conn.execute("ALTER TABLE trips DROP COLUMN reserve_limit")
        conn.commit()
        conn.close()
        self.start()
        self.assertIsNone(self.view(t, self.boss)["reserve_limit"])
        self.assertEqual(self.patch(t, reserve_limit=2)["reserve_limit"], 2)


if __name__ == "__main__":
    unittest.main()
