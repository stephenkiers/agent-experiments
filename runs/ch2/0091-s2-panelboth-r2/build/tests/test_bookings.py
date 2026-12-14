import unittest

from support import IN_LATE_WINDOW, ORGANISER, ClubTest


class Bookings(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann = self.member("Ann Ames")
        self.bob = self.member("Bob Brown")
        self.cat = self.member("Cat Cole")

    def test_waiting_list_moves_up_on_dropout(self):
        trip = self.trip()
        self.assertEqual(self.signup(trip, self.ann), {"status": "going"})
        self.assertEqual(self.signup(trip, self.bob), {"status": "waiting", "position": 1})
        self.assertEqual(self.signup(trip, self.cat), {"status": "waiting", "position": 2})
        self.ok("POST", f"/trips/{trip}/dropout", {}, self.ann[2])
        self.assertEqual(self.show(trip, self.bob)["me"], {"status": "going"})
        self.assertEqual(self.show(trip, self.cat)["me"], {"status": "waiting", "position": 1})
        self.assertEqual(len(self.server.outbox("going", self.bob[1])), 1)
        self.assertEqual(self.server.outbox("going", self.bob[1])[0]["reply_to"], [ORGANISER])

    def test_pair_is_passed_over_but_keeps_its_place_in_the_queue(self):
        trip = self.trip(places=2)
        self.signup(trip, self.ann)
        self.signup(trip, self.bob, guest_name="Bea")
        self.assertEqual(self.show(trip)["waiting"][0]["guest_name"], "Bea")
        self.assertEqual(self.signup(trip, self.cat), {"status": "going"})
        self.ok("POST", f"/trips/{trip}/dropout", {}, self.cat[2])
        self.assertEqual(self.show(trip, self.bob)["me"], {"status": "waiting", "position": 1})
        self.ok("POST", f"/trips/{trip}/dropout", {}, self.ann[2])
        self.assertEqual(self.show(trip)["places_taken"], 2)

    def test_guest_rules(self):
        trip = self.trip(places=2)
        self.signup(trip, self.ann)
        self.signup(trip, self.ann, guest_name="Al")
        self.signup(trip, self.ann)  # no mention of the guest changes nothing
        self.assertEqual(self.show(trip)["places_taken"], 2)
        self.signup(trip, self.bob)
        self.refused(409, "trip_full", "POST", f"/trips/{trip}/signup", {"guest_name": "Bo"},
                     self.bob[2])
        self.signup(trip, self.ann, guest_name="")
        self.assertEqual(self.show(trip, self.bob)["me"], {"status": "going"})

    def test_what_members_may_see(self):
        trip = self.trip(places=3)
        self.signup(trip, self.ann, guest_name="Al")
        self.signup(trip, self.bob)
        self.assertEqual(self.show(trip, self.bob)["going"], [{"name": "Ann A. + guest"}])
        outsider = self.show(trip, self.cat)
        self.assertNotIn("going", outsider)
        self.assertNotIn("waiting", outsider)
        self.assertEqual(outsider["places_taken"], 3)
        self.assertEqual(self.show(trip)["going"][0]["phone"], "0700 1")

    def test_late_window_first_to_accept_gets_the_place(self):
        trip = self.trip()
        self.signup(trip, self.ann)
        self.signup(trip, self.bob)
        self.signup(trip, self.cat)
        self.server.clock(IN_LATE_WINDOW)
        self.ok("POST", f"/trips/{trip}/dropout", {}, self.ann[2])
        for who in (self.bob, self.cat):
            self.assertEqual(self.show(trip, who)["me"], {"status": "offered"})
            self.assertEqual(len(self.server.outbox("free_place", who[1])), 1)
        self.assertEqual(len(self.server.outbox("late_dropout", ORGANISER)), 1)
        self.assertEqual(self.ok("POST", f"/trips/{trip}/accept", {}, self.cat[2]),
                         {"status": "going"})
        self.refused(409, "place_taken", "POST", f"/trips/{trip}/accept", {}, self.bob[2])

    def test_late_accept_of_one_place_leaves_the_guest_behind(self):
        trip = self.trip(places=2)
        self.signup(trip, self.ann)
        self.signup(trip, self.cat)
        self.signup(trip, self.bob, guest_name="Bea")
        self.server.clock(IN_LATE_WINDOW)
        self.ok("POST", f"/trips/{trip}/dropout", {}, self.ann[2])
        self.ok("POST", f"/trips/{trip}/accept", {}, self.bob[2])
        self.assertIn("guest is not booked", self.server.outbox("going", self.bob[1])[-1]["body"])
        self.assertEqual(self.show(trip)["places_taken"], 2)

    def test_place_passed_over_is_offered_when_the_late_window_opens(self):
        trip = self.trip()
        self.signup(trip, self.bob, guest_name="Bea")
        self.assertEqual(self.server.outbox("free_place"), [])
        self.server.clock(IN_LATE_WINDOW)
        self.wait_for(lambda: self.server.outbox("free_place", self.bob[1]))

    def test_reminder_once_and_across_restart(self):
        trip = self.trip()
        self.signup(trip, self.ann)
        self.signup(trip, self.bob)
        self.server.clock("2027-05-18T07:59:00Z")  # 08:59 in London
        self.assertEqual(self.server.outbox("reminder"), [])
        self.server.clock("2027-05-18T08:00:00Z")
        self.wait_for(lambda: self.server.outbox("reminder", self.ann[1]))
        self.server.stop()
        self.server.start()
        self.ok("POST", f"/trips/{trip}/dropout", {}, self.ann[2])  # Bob moves up late
        self.wait_for(lambda: self.server.outbox("reminder", self.bob[1]))
        self.assertEqual(len(self.server.outbox("reminder")), 2)
        self.assertIn("drop out", self.server.outbox("reminder")[0]["body"])

    def test_new_time_sends_both_times_and_a_new_reminder(self):
        trip = self.trip()
        self.signup(trip, self.ann)
        self.server.clock("2027-05-18T10:00:00Z")
        self.wait_for(lambda: self.server.outbox("reminder"))
        self.ok("PATCH", f"/trips/{trip}", {"starts_at": "2027-05-27T09:00:00Z"})
        body = self.server.outbox("time_changed")[0]["body"]
        self.assertIn("Thursday 20 May 2027 at 10:00", body)
        self.assertIn("Thursday 27 May 2027 at 10:00", body)
        self.server.clock("2027-05-25T08:00:00Z")
        self.wait_for(lambda: len(self.server.outbox("reminder")) == 2)

    def test_more_places_fewer_places_cancel_and_start(self):
        trip = self.trip()
        self.signup(trip, self.ann)
        self.signup(trip, self.bob)
        self.ok("PATCH", f"/trips/{trip}", {"places": 2})
        self.assertEqual(self.show(trip)["places_taken"], 2)
        self.ok("PATCH", f"/trips/{trip}", {"places": 1})
        self.assertEqual(self.show(trip)["places_taken"], 2)
        other = self.trip(title="Cancelled one")
        self.signup(other, self.cat)
        self.ok("POST", f"/trips/{other}/cancel", {"reason": "Flooding"})
        self.assertIn("Flooding", self.server.outbox("cancelled", self.cat[1])[0]["body"])
        self.assertTrue(self.show(other)["cancelled"])
        self.refused(409, "trip_cancelled", "PATCH", f"/trips/{other}", {"places": 3})
        self.server.clock("2027-05-20T09:00:00Z")
        self.refused(409, "trip_started", "POST", f"/trips/{trip}/dropout", {}, self.ann[2])
        self.assertEqual(self.ok("GET", "/trips")["trips"], [])
        self.assertEqual(len(self.ok("GET", "/trips?past=true")["trips"]), 2)

    def test_organiser_acts_for_a_member_and_it_is_logged(self):
        trip = self.trip()
        self.ok("POST", f"/trips/{trip}/signup", {"member_id": self.ann[0]})
        self.refused(403, "organisers_only", "POST", f"/trips/{trip}/dropout",
                     {"member_id": self.ann[0]}, self.bob[2])
        self.ok("POST", f"/trips/{trip}/dropout", {"member_id": self.ann[0]})
        last = self.ok("GET", "/log")["log"][-1]
        self.assertEqual((last["by"], last["action"], last["member"], last["trip_id"]),
                         (ORGANISER, "dropped_out", self.ann[1], trip))


if __name__ == "__main__":
    unittest.main()
