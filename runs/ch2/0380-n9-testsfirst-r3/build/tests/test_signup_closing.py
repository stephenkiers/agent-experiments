"""Change 5: sign-ups can close some hours before the start."""
import json
import os

from club.app import App
from club.config import ConfigError
from tests.support import BOSS, ClubTest

# The trip starts 2027-05-01T08:00:00Z, so with 12 hours sign-ups close after 20:00 the night before.
ON_THE_LINE = "2027-04-30T20:00:00Z"
CLOSED = "2027-04-30T20:00:01Z"


class Closing(ClubTest):
    config = {"signup_closes_hours": 12}

    def setUp(self):
        super().setUp()
        self.mary = self.member("Mary Oakes")
        self.ann = self.member("Ann Bell")

    def test_open_until_exactly_that_many_hours_before(self):
        trip = self.trip()
        self.at(ON_THE_LINE)
        self.assertEqual(self.signup(trip, self.mary), {"status": "going"})

    def test_refused_later_with_a_plain_message(self):
        trip = self.trip()
        self.at(CLOSED)
        reply = self.signup(trip, self.mary, 409)
        self.assertEqual(reply["error"], "signups_closed")
        self.assertTrue(reply["message"])
        self.assertEqual(self.view(trip)["places_taken"], 0)

    def test_organiser_cannot_sign_a_member_up_either(self):
        trip = self.trip()
        self.at(CLOSED)
        self.signup(trip, self.boss, 409, member_id=self.mary["member_id"])

    def test_signing_up_again_repeats_where_you_stand(self):
        trip = self.trip(places=1)
        self.signup(trip, self.mary)
        self.signup(trip, self.ann)
        self.at(CLOSED)
        self.assertEqual(self.signup(trip, self.mary), {"status": "going"})
        self.assertEqual(self.signup(trip, self.ann), {"status": "waiting", "position": 1})

    def test_no_new_guest_but_one_can_be_renamed_or_removed(self):
        trip = self.trip(places=4)
        self.signup(trip, self.mary)
        self.signup(trip, self.ann, guest_name="Bo")
        self.at(CLOSED)
        self.assertEqual(self.signup(trip, self.mary, 409, guest_name="Cy")["error"],
                         "signups_closed")
        self.signup(trip, self.ann, guest_name="Di")
        self.assertEqual(self.view(trip, self.ann)["my_guest_name"], "Di")
        self.call("DELETE", f"/trips/{trip}/guest", {}, self.ann)
        self.assertEqual(self.view(trip)["places_taken"], 2)

    def test_dropping_out_and_accepting_an_offer_still_work(self):
        trip = self.trip(places=1)
        self.signup(trip, self.mary)
        self.signup(trip, self.ann)
        self.at(CLOSED)
        self.assertEqual(self.dropout(trip, self.mary), {"status": "none"})
        self.assertEqual(self.call("POST", f"/trips/{trip}/accept", {}, self.ann),
                         {"status": "going"})

    def test_waiting_list_still_moves_up_before_the_last_day(self):
        self.app.config["signup_closes_hours"] = 48
        trip = self.trip(places=1)
        self.signup(trip, self.mary)
        self.signup(trip, self.ann)
        self.at("2027-04-29T12:00:00Z")  # 44 hours before
        self.dropout(trip, self.mary)
        self.assertEqual(self.view(trip, self.ann)["me"], {"status": "going"})

    def test_a_started_trip_still_says_it_has_started(self):
        trip = self.trip()
        self.at("2027-05-01T08:00:00Z")
        self.assertEqual(self.signup(trip, self.mary, 409)["error"], "trip_started")


class Setting(ClubTest):
    def write(self, text):
        self.app.close()
        with open(os.path.join(self.dir, "config.json"), "w") as f:
            f.write(text)

    def test_default_is_open_until_the_start(self):
        with open(os.path.join(self.dir, "config.json")) as f:
            self.assertEqual(json.load(f)["signup_closes_hours"], 0)
        trip = self.trip()
        mary = self.member("Mary Oakes")
        self.at("2027-05-01T07:59:59Z")
        self.signup(trip, mary)

    def test_part_hours_and_very_large_numbers_are_accepted(self):
        for value, expect in (("1.5", 200), ("1e300", 409), ("1" + "0" * 400, 409)):
            self.write('{"signup_closes_hours": %s}' % value)
            self.clock("2027-04-01T08:00:00Z")
            self.start()
            trip = self.trip()
            self.signup(trip, self.boss, expect)

    def test_bad_values_stop_the_start(self):
        for value in ("-1", "-0.5", '"12"', "true", "null", "[1]", "NaN", "Infinity"):
            self.write('{"signup_closes_hours": %s}' % value)
            with self.subTest(value=value), self.assertRaises(ConfigError) as caught:
                App(self.dir, BOSS)
            self.assertIn("signup_closes_hours", str(caught.exception))
