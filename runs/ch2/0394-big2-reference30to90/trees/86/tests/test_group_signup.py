"""Change 66: an organiser signs up a whole group in one call."""

import unittest

from support import AFTER, START, ClubTest


class GroupSignupTest(ClubTest):
    def group(self, trip, people, who=1, **extra):
        return self.ok("POST", f"/trips/{trip}/signups",
                       {"people": [p if isinstance(p, dict) else {"member_id": p} for p in people], **extra}, who=who)

    def signed_up_log(self, trip):
        return [e for e in self.ok("GET", f"/log?trip={trip}")["log"] if e["action"] == "signed up a member"]

    def test_places_then_waiting_then_refused_in_order(self):
        a, b, c, d = self.members("Ann Lee", "Bob Ray", "Cat Dee", "Dan Fox")
        trip = self.trip(places=2)
        self.ok("PATCH", f"/trips/{trip}", {"reserve_limit": 1})
        got = self.group(trip, [a, b, c, d])["results"]
        self.assertEqual(got, [
            {"member_id": a, "status": "going"}, {"member_id": b, "status": "going"},
            {"member_id": c, "status": "waiting", "position": 1},
            {"member_id": d, "status": "refused", "message": "The waiting list for this trip is full."}])
        self.assertEqual(self.standing(trip, d)["status"], "none")

    def test_members_get_403_and_caller_may_be_in_list(self):
        a = self.member("Ann Lee")
        trip = self.trip()
        self.refused(403, "POST", f"/trips/{trip}/signups", {"people": [{"member_id": a}]}, who=a)
        got = self.group(trip, [1, a])["results"]
        self.assertEqual([r["status"] for r in got], ["going", "going"])
        self.assertEqual(self.mailed("booked"), ["ann"])

    def test_existing_booking_is_kept_as_it_is(self):
        a, b = self.members("Ann Lee", "Bob Ray")
        trip = self.trip(places=2)
        self.join(trip, a, guest="Gus")
        self.join(trip, b)
        got = self.group(trip, [{"member_id": a, "guest_name": "Zed", "bed": False}, b])["results"]
        self.assertEqual(got, [{"member_id": a, "status": "going"},
                               {"member_id": b, "status": "waiting", "position": 1}])
        export = self.ok("GET", "/export")
        booking = [t for t in export["trips"] if t["id"] == trip][0]["going"][0]
        self.assertEqual(booking["guest_name"], "Gus")
        self.assertTrue(booking["bed"])
        self.assertEqual(self.signed_up_log(trip), [])

    def test_log_and_mail_only_for_new(self):
        a, b, c = self.members("Ann Lee", "Bob Ray", "Cat Dee")
        trip = self.trip(places=2)
        self.join(trip, a)
        before = len(self.signed_up_log(trip))
        self.group(trip, [a, b, 1, c])
        log = self.signed_up_log(trip)[before:]
        self.assertEqual([e["member"] for e in log], ["bob@example.org", "boss@example.org", "cat@example.org"])
        self.assertEqual(self.mailed("booked"), ["bob"])
        self.assertEqual(self.mailed("waiting"), ["cat"] if self.mails("waiting") else [])

    def test_all_or_none(self):
        a, b, c = self.members("Ann Lee", "Bob Ray", "Cat Dee")
        trip = self.trip(places=2)
        msg = self.refused(409, "POST", f"/trips/{trip}/signups",
                           {"people": [{"member_id": a}, {"member_id": b}, {"member_id": c}], "all_or_none": True})
        self.assertIn("Cat Dee", msg)
        self.assertEqual(self.standing(trip, a)["status"], "none")
        self.assertEqual(self.mails(), [])
        refused = self.signed_up_log(trip)             # Change 79: one entry for the whole call, `member` null
        self.assertEqual([(e["member"], e["refused"]) for e in refused], [(None, msg)])
        self.join(trip, a)
        got = self.group(trip, [a, b], all_or_none=True)["results"]
        self.assertEqual([r["status"] for r in got], ["going", "going"])

    def test_together_puts_them_in_a_group(self):
        a, b, c = self.members("Ann Lee", "Bob Ray", "Cat Dee")
        trip = self.trip(places=2)
        self.ok("PUT", f"/trips/{trip}/rooms", {"rooms": [{"name": "A", "beds": 2}, {"name": "B", "beds": 2}]})
        self.group(trip, [a, b, c], together=True)
        export = self.ok("GET", "/export")
        groups = [t for t in export["trips"] if t["id"] == trip][0]["hut"]["groups"]
        self.assertEqual(len(groups), 1)
        self.assertEqual(sorted(groups[0]), sorted([a, b, c]))

    def test_together_needs_two(self):
        a, b = self.members("Ann Lee", "Bob Ray")
        trip = self.trip(places=1)
        self.ok("PATCH", f"/trips/{trip}", {"reserve_limit": 0})
        self.group(trip, [a, b], together=True)
        export = self.ok("GET", "/export")
        hut = [t for t in export["trips"] if t["id"] == trip][0].get("hut")
        self.assertFalse(hut and hut.get("groups"))

    def test_bad_requests_do_nothing(self):
        a, b = self.members("Ann Lee", "Bob Ray")
        trip = self.trip()
        bad = [None, [], "x", {}, [{"member_id": a}] * 2, [{"member_id": 99}], [{"member_id": True}], [5],
               [{"member_id": a}, {"member_id": b, "bed": "yes"}], [{"member_id": a, "guest_diet": 4}],
               [{"member_id": i} for i in range(1, 32)], [{"member_id": a, "guest_name": 3}]]
        for people in bad:
            with self.subTest(people=people):
                self.refused(400, "POST", f"/trips/{trip}/signups", {"people": people})
        self.refused(400, "POST", f"/trips/{trip}/signups", {"people": [{"member_id": a}], "together": "yes"})
        self.assertEqual(self.standing(trip, a)["status"], "none")
        self.assertEqual(self.signed_up_log(trip), [])

    def test_thirty_is_allowed(self):
        ids = [self.member(f"M{i} Person") for i in range(30)]
        trip = self.trip(places=40)
        self.assertEqual(len(self.group(trip, ids)["results"]), 30)

    def test_cancelled_started_missing(self):
        a = self.member("Ann Lee")
        trip = self.trip()
        self.refused(404, "POST", "/trips/99/signups", {"people": [{"member_id": a}]})
        self.ok("POST", f"/trips/{trip}/cancel")
        self.refused(409, "POST", f"/trips/{trip}/signups", {"people": [{"member_id": a}]})
        late = self.trip(title="Late")
        self.at(AFTER)
        self.refused(409, "POST", f"/trips/{late}/signups", {"people": [{"member_id": a}]})


if __name__ == "__main__":
    unittest.main()
