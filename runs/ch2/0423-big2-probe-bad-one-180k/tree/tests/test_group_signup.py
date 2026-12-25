"""Signing up a whole group in one call."""

import unittest

from support import AFTER, START, ClubTest


class GroupTest(ClubTest):
    config = {"one_trip_at_a_time": True}

    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cat, self.dan, self.eve = self.members(
            "Ann Lee", "Bob Ray", "Cat Fox", "Dan Poe", "Eve Moss")
        self.walk = self.trip(places=3)
        self.url = f"/trips/{self.walk}/signups"

    def group(self, people, who=None, **more):
        return self.call("POST", self.url, {"people": people, **more}, **({"who": who} if who else {}))

    def ok_group(self, people, **more):
        status, reply = self.group(people, **more)
        self.assertEqual(status, 200, reply)
        return reply["results"]

    def people(self, *ids):
        return [{"member_id": i} for i in ids]

    def test_places_then_waiting_in_order(self):
        results = self.ok_group(self.people(self.ann, self.bob, self.cat, self.dan, self.eve))
        self.assertEqual(results, [
            {"member_id": self.ann, "status": "going"}, {"member_id": self.bob, "status": "going"},
            {"member_id": self.cat, "status": "going"},
            {"member_id": self.dan, "status": "waiting", "position": 1},
            {"member_id": self.eve, "status": "waiting", "position": 2}])
        self.assertEqual(self.mailed("booked"), ["ann", "bob", "cat"])
        self.assertEqual(self.mailed("waiting"), ["dan", "eve"])

    def test_guest_and_bed(self):
        results = self.ok_group([{"member_id": self.ann, "guest_name": "Gus", "guest_diet": "none",
                                  "guest_allergies": ["nuts"], "bed": False}])
        self.assertEqual(results, [{"member_id": self.ann, "status": "going"}])
        view = self.ok("GET", f"/trips/{self.walk}")
        self.assertEqual(view["places_taken"], 2)

    def test_a_guest_who_does_not_fit_waits_and_so_do_those_behind(self):
        results = self.ok_group([{"member_id": self.ann, "guest_name": "Gus"},
                                 {"member_id": self.bob, "guest_name": "Bea"},
                                 {"member_id": self.cat}])
        self.assertEqual([r["status"] for r in results], ["going", "waiting", "waiting"])

    def test_existing_bookings_stay_as_they_are(self):
        self.join(self.walk, self.ann)
        self.join(self.walk, self.bob)
        self.start = len(self.mails())
        results = self.ok_group([{"member_id": self.ann, "guest_name": "Gus", "bed": False},
                                 {"member_id": self.bob}, {"member_id": self.cat}])
        self.assertEqual([r["status"] for r in results], ["going"] * 3)
        self.assertEqual(self.ok("GET", f"/trips/{self.walk}")["places_taken"], 3)
        self.assertEqual(self.mailed("booked"), ["cat"])

    def test_a_refusal_does_not_stop_the_others(self):
        other = self.trip(places=5)
        self.join(other, self.bob)                       # the same day: Bob cannot be in two places
        results = self.ok_group(self.people(self.ann, self.bob, self.cat))
        self.assertEqual([r["status"] for r in results], ["going", "refused", "going"])
        self.assertTrue(results[1]["message"])
        self.assertEqual(self.mailed("booked"), ["ann", "cat"])

    def test_refused_one_has_a_message(self):
        small = self.ok("POST", "/trips", {"title": "Tiny", "starts_at": START, "places": 1, "reserve_limit": 0})["id"]
        status, reply = self.call("POST", f"/trips/{small}/signups", {"people": self.people(self.ann, self.bob, self.cat)})
        self.assertEqual(status, 200)
        got = reply["results"]
        self.assertEqual([r["status"] for r in got], ["going", "refused", "refused"])
        self.assertTrue(all(r["message"] for r in got[1:]))
        self.assertNotIn("message", got[0])
        self.assertEqual(self.mailed("booked"), ["ann"])
        self.assertEqual(self.mailed("waiting"), [])

    def test_all_or_none(self):
        status, reply = self.group(self.people(self.ann, self.bob, self.cat, self.dan), all_or_none=True)
        self.assertEqual(status, 409)
        self.assertIn("Dan Poe", reply["message"])
        self.assertEqual(self.ok("GET", f"/trips/{self.walk}")["places_taken"], 0)
        self.assertEqual(self.mails(), [])
        log = [e for e in self.ok("GET", "/log")["log"] if e["trip_id"] == self.walk]
        self.assertEqual([e["action"] for e in log if e["refused"] is None], ["created a trip"])
        results = self.ok_group(self.people(self.ann, self.bob, self.cat), all_or_none=True)
        self.assertEqual([r["status"] for r in results], ["going"] * 3)

    def test_all_or_none_ignores_those_already_booked(self):
        self.join(self.walk, self.ann)
        self.join(self.walk, self.bob)
        results = self.ok_group(self.people(self.ann, self.bob, self.cat), all_or_none=True)
        self.assertEqual(len(results), 3)
        status, reply = self.group(self.people(self.ann, self.dan), all_or_none=True)
        self.assertEqual(status, 409)
        self.assertIn("Dan Poe", reply["message"])

    def test_together(self):
        self.ok_group(self.people(self.ann, self.bob, self.dan), together=True)
        self.assertEqual(self.groups(), [sorted([self.ann, self.bob, self.dan])])
        self.ok_group(self.people(self.cat), together=True)
        self.assertEqual(self.groups(), [sorted([self.ann, self.bob, self.dan])])

    def groups(self):
        trip = next(t for t in self.ok("GET", "/export")["trips"] if t["id"] == self.walk)
        return (trip.get("hut") or {}).get("groups", [])

    def test_together_needs_two_and_is_off_by_default(self):
        self.ok_group(self.people(self.ann), together=True)
        self.ok_group(self.people(self.bob, self.cat))
        self.assertEqual(self.groups(), [])
        self.ok_group(self.people(self.dan, self.eve, self.ann), together=True)
        self.assertEqual(self.groups(), [sorted([self.ann, self.dan, self.eve])])

    def test_bad_requests_do_nothing(self):
        good = {"member_id": self.ann}
        bad = [[], [good] * 2, [{"member_id": 999}], [{"member_id": True}], [{"member_id": "2"}], ["x"], [{}],
               [good, {"member_id": self.bob, "guest_name": 5}], [good, {"member_id": self.bob, "bed": "yes"}],
               [good, {"member_id": self.bob, "guest_diet": "carnivore-only"}],
               [good, {"member_id": self.bob, "guest_diet": 5}],
               [good, {"member_id": self.bob, "guest_allergies": 5}],
               self.people(*([self.ann] * 31)), "ann", None, {"member_id": self.ann}]
        for people in bad:
            with self.subTest(people=people):
                status, reply = self.call("POST", self.url, {"people": people})
                self.assertEqual(status, 400)
                self.assertIn("message", reply)
        for flag in ("all_or_none", "together"):
            status, _ = self.group([good], **{flag: "yes"})
            self.assertEqual(status, 400)
        self.assertEqual(self.ok("GET", f"/trips/{self.walk}")["places_taken"], 0)
        self.assertEqual(self.mails(), [])

    def test_a_removed_member_is_not_a_member(self):
        self.ok("DELETE", f"/members/{self.eve}")
        self.assertEqual(self.group(self.people(self.ann, self.eve))[0], 400)

    def test_thirty_is_allowed(self):
        many = [self.member(f"P{chr(97 + n)} Extra") for n in range(25)] + [self.ann, self.bob, self.cat, self.dan, self.eve]
        big = self.trip(places=40)
        status, reply = self.call("POST", f"/trips/{big}/signups", {"people": self.people(*many)})
        self.assertEqual(status, 200)
        self.assertEqual(len(reply["results"]), 30)

    def test_who_may_and_which_trips(self):
        self.refused(403, "POST", self.url, {"people": self.people(self.ann)}, who=self.ann)
        self.refused(404, "POST", "/trips/999/signups", {"people": self.people(self.ann)})
        self.ok("POST", f"/trips/{self.walk}/cancel")
        self.refused(409, "POST", self.url, {"people": self.people(self.ann)})
        other = self.trip()
        self.set_time(AFTER)
        self.refused(409, "POST", f"/trips/{other}/signups", {"people": self.people(self.ann)})

    def test_the_caller_may_be_in_the_list_and_is_not_mailed(self):
        results = self.ok_group(self.people(1, self.ann))
        self.assertEqual([r["status"] for r in results], ["going", "going"])
        self.assertEqual(self.mailed("booked"), ["ann"])

    def test_log_has_one_entry_for_each_newly_signed_up(self):
        self.join(self.walk, self.bob)
        before = len(self.ok("GET", "/log")["log"])
        self.ok_group(self.people(self.ann, self.bob, self.cat, self.dan), together=True)
        new = self.ok("GET", "/log")["log"][before:]
        self.assertEqual([(e["member"], e["trip_id"], e["own"], e["by"]) for e in new],
                         [("ann@example.org", self.walk, False, "boss@example.org"),
                          ("cat@example.org", self.walk, False, "boss@example.org"),
                          ("dan@example.org", self.walk, False, "boss@example.org")])
        self.ok_group(self.people(self.ann))
        self.assertEqual(len(self.ok("GET", "/log")["log"]), before + 3)
        self.group([{"member_id": 1}])
        self.assertEqual(self.ok("GET", "/log")["log"][-1]["own"], True)

    def test_position_is_after_everyone_is_dealt_with(self):
        self.join(self.walk, self.ann)
        self.join(self.walk, self.bob)
        self.join(self.walk, self.cat)
        self.join(self.walk, self.dan)       # waiting 1
        results = self.ok_group(self.people(self.eve, self.dan))
        self.assertEqual(results, [{"member_id": self.eve, "status": "waiting", "position": 2},
                                   {"member_id": self.dan, "status": "waiting", "position": 1}])


if __name__ == "__main__":
    unittest.main()
