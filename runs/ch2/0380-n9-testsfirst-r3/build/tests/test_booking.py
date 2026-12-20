"""Signing up, dropping out, waiting lists, guests and the last 24 hours."""
from tests.support import ClubTest


class BookingTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.mary = self.member("Mary Oakes")
        self.ann = self.member("Ann Bell")
        self.cat = self.member("Cat Dunn")
        self.dan = self.member("Dan Eve")

    def status(self, trip, who):
        return self.view(trip, who)["me"]["status"]

    def late(self):
        self.at("2027-04-30T10:00:00Z")  # 22 hours before the trip


class Booking(BookingTest):
    def test_full_trip_gives_a_waiting_position(self):
        trip = self.trip(places=1)
        self.assertEqual(self.signup(trip, self.mary), {"status": "going"})
        self.assertEqual(self.signup(trip, self.ann), {"status": "waiting", "position": 1})
        self.assertEqual(self.signup(trip, self.cat), {"status": "waiting", "position": 2})
        self.assertEqual(self.signup(trip, self.ann), {"status": "waiting", "position": 1})
        self.assertEqual(self.view(trip, self.cat)["me"], {"status": "waiting", "position": 2})

    def test_first_waiting_gets_a_freed_place_and_an_email(self):
        trip = self.trip(places=1)
        for who in (self.mary, self.ann, self.cat):
            self.signup(trip, who)
        self.assertEqual(self.dropout(trip, self.mary), {"status": "none"})
        self.assertEqual(self.status(trip, self.ann), "going")
        self.assertEqual(len(self.mail("promoted", self.ann["email"])), 1)
        self.assertEqual(len(self.mail("dropped_out", self.mary["email"])), 1)

    def test_dropping_out_when_not_on_the_trip_succeeds(self):
        trip = self.trip()
        self.assertEqual(self.dropout(trip, self.mary), {"status": "none"})

    def test_signing_up_again_after_dropping_out_goes_to_the_back(self):
        trip = self.trip(places=1)
        for who in (self.mary, self.ann, self.cat):
            self.signup(trip, who)
        self.dropout(trip, self.ann)
        self.assertEqual(self.signup(trip, self.ann), {"status": "waiting", "position": 2})

    def test_nothing_changes_once_the_trip_has_started(self):
        trip = self.trip()
        self.signup(trip, self.mary)
        self.at("2027-05-01T08:00:00Z")
        self.assertEqual(self.signup(trip, self.ann, 409)["error"], "trip_started")
        self.assertIn("started", self.dropout(trip, self.mary, 409)["message"])
        self.assertEqual(self.status(trip, self.mary), "going")
        self.call("PATCH", f"/trips/{trip}", {"places": 9}, self.boss, 409)
        self.call("POST", f"/trips/{trip}/cancel", {}, self.boss, 409)

    def test_organiser_acts_for_a_member_but_cannot_exceed_the_limit(self):
        trip = self.trip(places=1)
        self.signup(trip, self.boss, member_id=self.mary["member_id"])
        self.assertEqual(self.signup(trip, self.boss, member_id=self.ann["member_id"]),
                         {"status": "waiting", "position": 1})
        self.assertEqual(len(self.mail("signed_up", self.mary["email"])), 1)
        self.dropout(trip, self.boss, member_id=self.mary["member_id"])
        self.assertEqual(self.status(trip, self.ann), "going")
        self.signup(trip, self.cat, 403, member_id=self.dan["member_id"])

    def test_reducing_places_throws_nobody_off(self):
        trip = self.trip(places=2)
        self.signup(trip, self.mary)
        self.signup(trip, self.ann)
        self.call("PATCH", f"/trips/{trip}", {"places": 1}, self.boss)
        self.assertEqual(self.view(trip)["places_taken"], 2)
        self.assertEqual(self.signup(trip, self.cat)["status"], "waiting")
        self.dropout(trip, self.ann)
        self.assertEqual(self.status(trip, self.cat), "waiting")

    def test_raising_places_moves_people_up(self):
        trip = self.trip(places=1)
        self.signup(trip, self.mary)
        self.signup(trip, self.ann)
        self.call("PATCH", f"/trips/{trip}", {"places": 2}, self.boss)
        self.assertEqual(self.status(trip, self.ann), "going")


class Guests(BookingTest):
    def test_guest_takes_a_place_and_pair_waits_together(self):
        trip = self.trip(places=2)
        self.signup(trip, self.mary)
        self.assertEqual(self.signup(trip, self.ann, guest_name="Bo")["status"], "waiting")
        self.assertEqual(self.view(trip)["places_taken"], 1)

    def test_pair_is_passed_over_but_stays_first_in_line(self):
        trip = self.trip(places=2)
        self.signup(trip, self.mary)
        self.signup(trip, self.ann)
        self.signup(trip, self.cat, guest_name="Bo")
        self.signup(trip, self.dan)
        self.dropout(trip, self.mary)
        self.assertEqual(self.status(trip, self.dan), "going")
        self.assertEqual(self.view(trip, self.cat)["me"], {"status": "waiting", "position": 1})
        self.dropout(trip, self.ann)
        self.dropout(trip, self.dan)
        self.assertEqual(self.status(trip, self.cat), "going")

    def test_adding_a_guest_on_a_full_trip_is_refused_and_booking_kept(self):
        trip = self.trip(places=1)
        self.signup(trip, self.mary)
        self.signup(trip, self.ann)
        self.assertEqual(self.signup(trip, self.mary, 409, guest_name="Bo")["error"],
                         "no_place_free")
        self.signup(trip, self.ann, 409, guest_name="Bo")
        self.assertEqual(self.status(trip, self.mary), "going")
        self.assertIsNone(self.view(trip, self.ann)["my_guest_name"])

    def test_removing_a_guest_keeps_the_place_and_frees_one(self):
        trip = self.trip(places=2)
        self.signup(trip, self.mary, guest_name="Bo")
        self.signup(trip, self.ann)
        reply = self.call("DELETE", f"/trips/{trip}/guest", {}, self.mary)
        self.assertEqual(reply, {"status": "going"})
        self.assertEqual(self.status(trip, self.ann), "going")

    def test_guest_limit_zero_refuses_guests(self):
        self.app.config["guest_limit"] = 0
        self.signup(self.trip(), self.mary, 409, guest_name="Bo")


class Visibility(BookingTest):
    def test_who_sees_what(self):
        trip = self.trip(places=2)
        self.signup(trip, self.mary, guest_name="Bo Zed")
        self.signup(trip, self.ann)
        seen = self.view(trip, self.mary)
        self.assertEqual(seen["going"], [{"name": "Mary O."}, {"name": "Mary O. + guest"}])
        self.assertNotIn("waiting", seen)
        other = self.view(trip, self.ann)
        self.assertNotIn("going", other)
        self.assertNotIn("waiting", other)
        self.assertEqual(other["places_taken"], 2)
        full = self.view(trip)
        self.assertEqual(full["going"][0], {"member_id": self.mary["member_id"],
                         "name": "Mary Oakes", "phone": "07700 900000", "guest_name": "Bo Zed"})
        self.assertEqual(full["waiting"][0]["name"], "Ann Bell")
        self.assertEqual(full["contacts"], [self.boss["member_id"]])


class LastDay(BookingTest):
    def setUp(self):
        super().setUp()
        self.walk = self.trip(places=1)
        for who in (self.mary, self.ann, self.cat):
            self.signup(self.walk, who)

    def accept(self, who, expect=200):
        return self.call("POST", f"/trips/{self.walk}/accept", {}, who, expect)

    def test_freed_place_is_offered_to_all_and_first_to_accept_gets_it(self):
        self.late()
        self.dropout(self.walk, self.mary)
        self.assertEqual(len(self.mail("offer")), 2)
        self.assertEqual(self.view(self.walk, self.ann)["me"], {"status": "offered"})
        self.assertEqual(self.accept(self.cat), {"status": "going"})
        self.assertEqual(self.accept(self.ann, 409)["error"], "no_place_free")
        self.assertEqual(self.view(self.walk, self.ann)["me"],
                         {"status": "waiting", "position": 1})

    def test_organisers_on_the_trip_hear_of_a_late_dropout(self):
        self.late()
        self.dropout(self.walk, self.mary)
        body = self.mail("late_dropout", "boss@club.example")[0]["body"]
        self.assertIn("Mary Oakes", body)
        self.assertIn("Ann Bell", body)

    def test_newcomer_joins_the_queue_and_is_offered_too(self):
        self.late()
        self.dropout(self.walk, self.mary)
        self.assertEqual(self.signup(self.walk, self.dan)["status"], "waiting")
        self.assertEqual(len(self.mail("offer", self.dan["email"])), 1)
        self.accept(self.dan)

    def test_waiting_pair_accepting_one_place_goes_without_the_guest(self):
        self.signup(self.walk, self.ann)
        self.dropout(self.walk, self.ann)
        self.signup(self.walk, self.dan, guest_name="Bo")
        self.late()
        self.dropout(self.walk, self.mary)
        self.assertEqual(len(self.mail("offer", self.dan["email"])), 1)
        self.call("POST", f"/trips/{self.walk}/accept", {}, self.dan)
        seen = self.view(self.walk, self.dan)
        self.assertEqual((seen["places_taken"], seen["my_guest_name"]), (1, None))

    def test_accept_before_the_last_day_is_refused(self):
        self.assertEqual(self.accept(self.ann, 409)["error"], "no_place_free")

    def test_leaving_the_waiting_list_does_not_repeat_the_offer(self):
        self.late()
        self.dropout(self.walk, self.mary)
        self.dropout(self.walk, self.ann)
        self.assertEqual(len(self.mail("offer", self.cat["email"])), 1)
