import unittest

from support import START, ServerTest


class PlacesTest(ServerTest):
    def setUp(self):
        super().setUp()
        self.ann = self.member("Ann Archer")
        self.bob = self.member("Bob Brown")
        self.cat = self.member("Cat Cole")
        self.dee = self.member("Dee Dunn")

    def test_first_waiting_gets_a_freed_place(self):
        trip = self.trip(1)
        self.assertEqual(self.sign_up(trip, self.ann), {"status": "going"})
        self.assertEqual(self.sign_up(trip, self.bob), {"status": "waiting", "position": 1})
        self.assertEqual(self.sign_up(trip, self.cat), {"status": "waiting", "position": 2})
        self.drop_out(trip, self.ann)
        self.assertEqual(self.recipients("promoted"), [self.bob[2]])
        self.assertEqual(self.me(trip, self.cat)["position"], 1)

    def test_pair_is_passed_over_but_stays_first(self):
        trip = self.trip(2)
        self.sign_up(trip, self.ann)
        self.sign_up(trip, self.bob)
        self.sign_up(trip, self.cat, guest_name="Gus")
        self.sign_up(trip, self.dee)
        self.drop_out(trip, self.ann)
        self.assertEqual(self.recipients("promoted"), [self.dee[2]])
        self.assertEqual(self.me(trip, self.cat)["position"], 1)

    def test_single_place_is_offered_to_pairs_in_turn(self):
        trip = self.trip(1)
        self.sign_up(trip, self.ann)
        self.sign_up(trip, self.bob, guest_name="Gus")
        self.sign_up(trip, self.cat, guest_name="Gil")
        self.drop_out(trip, self.ann)
        self.assertEqual(self.recipients("offer"), [self.bob[2]])
        self.assertEqual(self.me(trip, self.bob)["status"], "offered")
        # Nobody else can take it while the offer is held.
        self.assertEqual(self.sign_up(trip, self.dee)["status"], "waiting")
        self.drop_out(trip, self.dee)

        self.clock("2027-04-02T12:00:00Z")
        self.assertEqual([m["to"] for m in self.wait_for_mail("offer")], [self.cat[2]])
        self.assertEqual(self.call("POST", f"/trips/{trip}/accept", {}, self.bob[1])[0], 409)
        self.assertEqual(self.ok("POST", f"/trips/{trip}/accept", {}, self.cat[1]), {"status": "going"})
        self.assertIsNone(self.me(trip, self.cat)["guest_name"])

    def test_once_every_pair_has_let_it_pass_a_single_member_can_have_it(self):
        trip = self.trip(1)
        self.sign_up(trip, self.bob, guest_name="Gus")
        self.clock("2027-04-02T12:00:00Z")
        self.assertEqual(self.sign_up(trip, self.dee), {"status": "going"})

    def test_late_window_goes_to_first_to_accept(self):
        trip = self.trip(1)
        self.sign_up(trip, self.ann)
        self.sign_up(trip, self.bob)
        self.sign_up(trip, self.cat)
        self.clock("2027-04-30T09:00:00Z")
        self.drop_out(trip, self.ann)
        self.assertEqual(sorted(self.recipients("place_free")), [self.bob[2], self.cat[2]])
        self.assertEqual(self.recipients("late_dropout"), ["olive@example.org"])
        self.assertEqual(self.recipients("promoted"), [])
        self.assertEqual(self.sign_up(trip, self.dee), {"status": "waiting", "position": 3})
        self.ok("POST", f"/trips/{trip}/accept", {}, self.cat[1])
        self.assertEqual(self.call("POST", f"/trips/{trip}/accept", {}, self.bob[1])[0], 409)

    def test_guests(self):
        trip = self.trip(2)
        self.sign_up(trip, self.ann)
        self.sign_up(trip, self.bob)
        status, reply = self.call("POST", f"/trips/{trip}/signup", {"guest_name": "Gus"}, self.ann[1])
        self.assertEqual(status, 409)
        self.assertIn("unchanged", reply["message"])
        self.drop_out(trip, self.bob)
        self.sign_up(trip, self.ann, guest_name="Gus")
        self.sign_up(trip, self.cat)
        self.assertEqual(self.ok("DELETE", f"/trips/{trip}/guest", session=self.ann[1]), {"status": "going"})
        self.assertEqual(self.me(trip, self.cat)["status"], "going")

    def test_fewer_places_removes_nobody(self):
        trip = self.trip(2)
        self.sign_up(trip, self.ann)
        self.sign_up(trip, self.bob)
        changed = self.ok("PATCH", f"/trips/{trip}", {"places": 1})
        self.assertEqual((changed["places"], changed["places_taken"]), (1, 2))

    def test_what_members_and_organisers_see(self):
        trip = self.trip(3)
        self.sign_up(trip, self.ann)
        self.sign_up(trip, self.bob, guest_name="Gus")
        seen = self.ok("GET", f"/trips/{trip}", session=self.ann[1])
        self.assertEqual(seen["going"], [{"name": "Bob B. + guest"}])
        self.assertNotIn("waiting_count", seen)
        self.assertNotIn("going", self.ok("GET", f"/trips/{trip}", session=self.cat[1]))
        full = self.ok("GET", f"/trips/{trip}")
        self.assertEqual(full["going"][1]["guest_name"], "Gus")
        self.assertEqual(full["waiting_count"], 0)

    def test_nothing_changes_after_the_start(self):
        trip = self.trip(1)
        self.sign_up(trip, self.ann)
        self.clock(START)
        status, reply = self.call("POST", f"/trips/{trip}/dropout", {}, self.ann[1])
        self.assertEqual(status, 409)
        self.assertIn("started", reply["message"])
        self.assertEqual(self.call("PATCH", f"/trips/{trip}", {"places": 2}, self.organiser)[0], 409)


class RemindersTest(ServerTest):
    def reminders(self):
        return [m["to"] for m in self.wait_for_mail("reminder")]

    def test_once_at_nine_club_time_and_again_after_a_new_date(self):
        ann = self.member("Ann Archer")
        trip = self.trip(5)
        self.sign_up(trip, ann)
        self.clock("2027-04-29T07:59:00Z")  # 08:59 in London
        self.assertEqual(self.mail("reminder"), [])
        self.clock("2027-04-29T08:00:00Z")
        self.assertEqual(self.reminders(), [ann[2]])
        self.stop(self.process)
        self.start()
        self.drop_out(trip, ann)
        self.sign_up(trip, ann)
        self.assertEqual(self.mail("reminder"), [])
        self.ok("PATCH", f"/trips/{trip}", {"starts_at": "2027-05-01T10:00:00Z"})
        self.assertEqual(self.reminders(), [ann[2]])

    def test_late_sign_up_is_reminded_straight_away(self):
        ann = self.member("Ann Archer")
        trip = self.trip(5)
        self.clock("2027-04-30T12:00:00Z")
        self.sign_up(trip, ann)
        self.assertEqual(self.reminders(), [ann[2]])


if __name__ == "__main__":
    unittest.main()
