import json
import os
import unittest

from tests.support import ClubTest, TRIP

# With 12 hours, sign-ups for TRIP close at 20:00 UTC the evening before.
CLOSES = "2027-04-30T20:00:00Z"
AFTER = "2027-04-30T20:00:01Z"


class SignUpClosing(ClubTest):
    def setUp(self):
        super().setUp()
        self.config(signup_closes_hours=12)
        self.ann = self.member("Ann")
        self.bob = self.member("Bob")

    def closed(self, trip, person, body=None, session=None):
        return self.refused(409, "POST", f"/trips/{trip}/signup", body or {},
                            session or person.session)

    def test_open_up_to_exactly_the_closing_time(self):
        t = self.trip(places=5)
        self.at(CLOSES)
        self.assertEqual(self.signup(t, self.ann), {"status": "going"})

    def test_refused_after_it_with_no_booking_or_email(self):
        t = self.trip(places=5)
        self.at(AFTER)
        self.clear_mail()
        self.assertIn("closed", self.closed(t, self.ann))
        self.assertEqual(self.view(t)["places_taken"], 0)
        self.assertEqual(self.mail(), [])

    def test_the_waiting_list_is_closed_too(self):
        t = self.trip()
        self.signup(t, self.ann)
        self.at(AFTER)
        self.closed(t, self.bob)
        self.assertEqual(self.view(t)["waiting"], [])

    def test_organisers_cannot_sign_someone_up_either(self):
        t = self.trip(places=5)
        self.at(AFTER)
        self.closed(t, self.ann, {"member_id": self.ann.id}, self.org)

    def test_a_guest_cannot_be_added_but_can_be_renamed_or_removed(self):
        t = self.trip(places=5)
        self.signup(t, self.ann)
        self.signup(t, self.bob, "Gail")
        self.at(AFTER)
        self.closed(t, self.ann, {"guest_name": "Guy"})
        self.assertEqual(self.signup(t, self.bob, "Gill"), {"status": "going"})
        self.ok("DELETE", f"/trips/{t}/guest", {}, self.bob.session)
        self.assertEqual(self.view(t)["places_taken"], 2)

    def test_signing_up_again_still_says_where_you_stand(self):
        t = self.trip()
        self.signup(t, self.ann)
        self.signup(t, self.bob)
        self.at(AFTER)
        self.assertEqual(self.signup(t, self.ann), {"status": "going"})
        self.assertEqual(self.signup(t, self.bob), {"status": "waiting", "position": 1})

    def test_dropping_out_and_accepting_still_work(self):
        t = self.trip()
        self.signup(t, self.ann)
        self.signup(t, self.bob)
        self.at(AFTER)
        self.assertEqual(self.dropout(t, self.ann), {"status": "none"})
        self.assertEqual(self.accept(t, self.bob), {"status": "going"})
        self.closed(t, self.ann)   # having dropped out, there is no way back

    def test_fractions_of_an_hour(self):
        self.config(signup_closes_hours=1.5)
        t = self.trip(places=5)
        self.at("2027-05-01T06:30:00Z")
        self.signup(t, self.ann)
        self.at("2027-05-01T06:30:01Z")
        self.closed(t, self.bob)

    def test_zero_and_default_stay_open_until_the_start(self):
        t = self.trip(places=5)
        self.at("2027-05-01T07:59:59Z")
        self.config(signup_closes_hours=0)
        self.signup(t, self.ann)
        self.config()
        self.signup(t, self.bob)

    def test_a_very_large_number_closes_sign_ups(self):
        t = self.trip(places=5, starts_at=TRIP)
        self.config(signup_closes_hours=10 ** 30)
        self.closed(t, self.ann)

    def test_bad_values_stop_the_start(self):
        for bad in (-1, -0.5, "12", None, True, [1], float("nan"), float("inf")):
            with self.subTest(bad=bad):
                self.config(signup_closes_hours=bad)
                with self.assertRaisesRegex(Exception, "signup_closes_hours"):
                    self.boot()

    def test_a_bad_value_while_running_keeps_the_last_good_one(self):
        t = self.trip(places=5)
        self.at(AFTER)
        self.closed(t, self.ann)
        self.config(signup_closes_hours=-1)
        self.closed(t, self.ann)


if __name__ == "__main__":
    unittest.main()
