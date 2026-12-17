import concurrent.futures
import unittest

from support import ServerCase

LATE = "2027-04-30T09:00:00Z"       # inside the last 24 hours before 1 May 08:00


class WaitingList(ServerCase):
    def setUp(self):
        super().setUp()
        self.ann = self.member("Ann Ames")
        self.bob = self.member("Bob Birch")
        self.cat = self.member("Cat Cole")

    def test_first_waiting_is_promoted_and_told(self):
        trip = self.trip()
        self.assertEqual(self.signup(trip, self.ann), {"status": "going"})
        self.assertEqual(self.signup(trip, self.bob), {"status": "waiting", "position": 1})
        for _ in range(2):      # a double click is not an error
            self.assertEqual(self.ok("POST", f"/trips/{trip}/dropout", {}, self.ann[2]),
                             {"status": "none"})
        self.assertEqual(self.show(trip, self.bob)["me"], {"status": "going"})
        self.assertEqual(len(self.mail("promoted", self.bob[1])), 1)
        self.assertEqual(len(self.mail("dropout", self.ann[1])), 1)

    def test_pair_is_passed_over_but_stays_first(self):
        trip = self.trip(places=2)
        self.signup(trip, self.ann, guest_name="Gil")
        self.signup(trip, self.bob, guest_name="Hal")
        self.signup(trip, self.cat)
        self.ok("DELETE", f"/trips/{trip}/guest", {}, self.ann[2])
        self.assertEqual(self.show(trip, self.cat)["me"], {"status": "going"})
        self.assertEqual(self.show(trip, self.bob)["me"], {"status": "waiting", "position": 1})

    def test_late_places_are_offered_and_first_to_accept_wins(self):
        trip = self.trip()
        for person in (self.ann, self.bob, self.cat):
            self.signup(trip, person)
        self.clock(LATE)
        self.ok("POST", f"/trips/{trip}/dropout", {}, self.ann[2])
        self.assertEqual(self.show(trip, self.cat)["me"], {"status": "offered"})
        self.assertEqual(len(self.mail("offer")), 2)
        self.assertEqual(len(self.mail("contact_notice")), 1)
        self.assertEqual(self.ok("POST", f"/trips/{trip}/accept", {}, self.cat[2]),
                         {"status": "going"})
        status, reply = self.call("POST", f"/trips/{trip}/accept", {}, self.bob[2])
        self.assertEqual((status, reply["error"]), (409, "place_gone"))
        self.assertEqual(self.show(trip, self.bob)["me"], {"status": "waiting", "position": 1})

    def test_newcomer_cannot_jump_an_open_offer(self):
        trip = self.trip()
        self.signup(trip, self.ann)
        self.signup(trip, self.bob)
        self.clock(LATE)
        self.ok("POST", f"/trips/{trip}/dropout", {}, self.ann[2])
        self.assertEqual(self.signup(trip, self.cat), {"status": "waiting", "position": 2})

    def test_only_one_gets_the_last_place(self):
        trip = self.trip()
        with concurrent.futures.ThreadPoolExecutor(3) as pool:
            results = list(pool.map(lambda p: self.signup(trip, p),
                                    (self.ann, self.bob, self.cat)))
        self.assertEqual(sorted(r.get("position", 0) for r in results), [0, 1, 2])

    def test_over_full_keeps_everyone(self):
        trip = self.trip(places=2)
        self.signup(trip, self.ann)
        self.signup(trip, self.bob)
        self.ok("PATCH", f"/trips/{trip}", {"places": 1})
        self.assertEqual(self.show(trip)["places_taken"], 2)

    def test_what_members_may_see(self):
        trip = self.trip(places=3)
        self.signup(trip, self.ann)
        self.signup(trip, self.bob, guest_name="Gil")
        seen = self.show(trip, self.ann)
        self.assertEqual(seen["going"], [{"name": "Bob B. + guest"}])
        self.assertNotIn("waiting", seen)
        self.assertNotIn("waiting_count", seen)
        self.assertNotIn("going", self.show(trip, self.cat))
        self.assertEqual(self.show(trip)["going"][1]["guest_name"], "Gil")


class Reminders(ServerCase):
    def test_sent_once_at_club_time_and_again_after_a_move(self):
        ann = self.member("Ann Ames")
        trip = self.trip()
        self.signup(trip, ann)
        self.clock("2027-04-29T07:59:00Z")          # 08:59 in London
        self.assertEqual(self.mail("reminder"), [])
        self.clock("2027-04-29T08:00:00Z")
        self.eventually(lambda: len(self.mail("reminder")) == 1)
        self.assertIn("09:00", self.mail("reminder")[0]["body"])
        self.stop()
        self.start()
        self.ok("POST", f"/trips/{trip}/dropout", {}, ann[2])
        self.signup(trip, ann)
        self.assertEqual(len(self.mail("reminder")), 1)
        self.ok("PATCH", f"/trips/{trip}", {"starts_at": "2027-04-30T08:00:00Z"})
        self.assertEqual(len(self.mail("reminder")), 2)


if __name__ == "__main__":
    unittest.main()
