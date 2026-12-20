import json
import unittest

from helpers import ORGANISER, ClubTest

from club.app import App
from club.config import load_config
from club.errors import StartupError

# START is 2027-05-10T08:00:00Z, so with 12 hours sign-ups close at 20:00 the night before.
AT_CLOSING = "2027-05-09T20:00:00Z"
CLOSED = "2027-05-09T20:00:01Z"


class SignupsClose(ClubTest):
    config = {"signup_closes_hours": 12}

    def test_open_until_exactly_the_closing_time(self):
        ann, trip = self.member("Ann"), self.trip(places=2)
        self.at(AT_CLOSING)
        self.assertEqual(self.signup(ann, trip), {"status": "going"})

    def test_refused_after_closing_even_for_the_waiting_list(self):
        ann, bob = self.member("Ann"), self.member("Bob")
        empty, full = self.trip(places=1), self.trip(places=1)
        self.signup(ann, full)
        self.at(CLOSED)
        for trip in (empty, full):
            self.refused("signups_closed", "POST", f"/trips/{trip}/signup", bob["session"])
            self.assertEqual(self.me(bob, trip), {"status": "none"})

    def test_organiser_cannot_sign_someone_up_after_closing(self):
        ann, trip = self.member("Ann"), self.trip()
        self.at(CLOSED)
        self.refused("signups_closed", "POST", f"/trips/{trip}/signup", self.boss,
                     {"member_id": ann["id"]})

    def test_guest_cannot_be_added_but_can_be_renamed_or_removed(self):
        ann, bob = self.member("Ann"), self.member("Bob")
        trip = self.trip(places=4)
        self.signup(ann, trip)
        self.signup(bob, trip, guest_name="Cat")
        self.at(CLOSED)
        self.refused("signups_closed", "POST", f"/trips/{trip}/signup", ann["session"],
                     {"guest_name": "Dee"})
        self.assertEqual(self.signup(ann, trip), {"status": "going"})  # a second click
        self.assertEqual(self.signup(bob, trip, guest_name="Eve"), {"status": "going"})
        self.call("DELETE", f"/trips/{trip}/guest", bob["session"])
        shown = self.call("GET", f"/trips/{trip}", self.boss)
        self.assertEqual(shown["places_taken"], 2)

    def test_dropping_out_and_accepting_still_work(self):
        ann, bob = self.member("Ann"), self.member("Bob")
        trip = self.trip(places=1)
        self.signup(ann, trip)
        self.signup(bob, trip)
        self.at(CLOSED)
        self.assertEqual(self.dropout(ann, trip), {"status": "none"})
        self.assertEqual(self.me(bob, trip), {"status": "offered"})
        self.assertEqual(self.call("POST", f"/trips/{trip}/accept", bob["session"]),
                         {"status": "going"})


class SignupsStayOpenByDefault(ClubTest):
    def test_sign_up_just_before_the_start(self):
        ann, trip = self.member("Ann"), self.trip()
        self.at("2027-05-10T07:59:59Z")
        self.assertEqual(self.signup(ann, trip), {"status": "going"})


class SignupClosingSetting(ClubTest):
    def write(self, text):
        (self.data / "config.json").write_text('{"signup_closes_hours": %s}' % text)

    def test_any_number_from_zero_is_accepted(self):
        for value in (0, 1.5, 48, 10 ** 9):
            self.write(json.dumps(value))
            self.assertEqual(load_config(self.data).signup_closes_hours, value)

    def test_bad_values_stop_the_start(self):
        for text in ("-1", "-0.5", '"12"', "true", "null", "NaN", "Infinity"):
            with self.subTest(text=text):
                self.write(text)
                with self.assertRaises(StartupError):
                    App(self.data, ORGANISER, None)


if __name__ == "__main__":
    unittest.main()
