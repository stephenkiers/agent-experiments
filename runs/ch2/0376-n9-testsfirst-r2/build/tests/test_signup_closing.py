"""Change 5: sign-ups can close a number of hours before the trip starts."""
import json
import subprocess
import sys

from support import ROOT, TRIP_AT, ServerCase

# The trip starts at 09:00 on 15 May.
AT_CLOSE = "2027-05-14T21:00:00Z"          # exactly 12 hours before
JUST_AFTER = "2027-05-14T21:00:01Z"


class SignUpsClose(ServerCase):
    config = {"signup_closes_hours": 12}

    def closed(self, t, person, body=None, session=None):
        status, reply = self.call("POST", f"/trips/{t}/signup", body or {},
                                  session or person.session)
        self.assertEqual((status, reply["error"]), (409, "signups_closed"), reply)
        self.assertTrue(reply["message"])

    def test_open_up_to_exactly_the_closing_time(self):
        ann = self.member("Ann")
        t = self.trip(places=3)
        self.clock(AT_CLOSE)
        self.assertEqual(self.signup(t, ann), {"status": "going"})

    def test_refused_after_it_and_nothing_changes(self):
        ann = self.member("Ann")
        t = self.trip(places=3)
        self.clock(JUST_AFTER)
        self.closed(t, ann)
        self.closed(t, ann, {"member_id": ann.id}, self.boss)      # organisers too
        self.assertEqual(self.view(t, self.boss)["places_taken"], 0)

    def test_waiting_list_and_guests_are_closed_too(self):
        ann, bob, cat = self.member("Ann"), self.member("Bob"), self.member("Cat")
        t = self.trip(places=1)
        self.signup(t, ann)
        self.signup(t, bob)
        self.clock(JUST_AFTER)
        self.closed(t, cat)                                        # cannot join the queue
        self.closed(t, ann, {"guest_name": "Gus"})
        self.closed(t, bob, {"guest_name": "Gus"})

    def test_signing_up_again_still_just_shows_status(self):
        ann = self.member("Ann")
        t = self.trip(places=3)
        self.signup(t, ann, guest_name="Gus")
        self.clock(JUST_AFTER)
        self.assertEqual(self.signup(t, ann), {"status": "going"})
        self.assertEqual(self.signup(t, ann, guest_name="Gus"), {"status": "going"})

    def test_drop_out_works_and_there_is_no_way_back(self):
        ann = self.member("Ann")
        t = self.trip(places=3)
        self.signup(t, ann, guest_name="Gus")
        self.clock(JUST_AFTER)
        self.assertEqual(self.dropout(t, ann, guest_only=True), {"status": "going"})
        self.assertEqual(self.dropout(t, ann), {"status": "not_going"})
        self.closed(t, ann)

    def test_offered_place_can_be_accepted(self):
        ann, bob = self.member("Ann"), self.member("Bob")
        t = self.trip(places=1)
        self.signup(t, ann)
        self.signup(t, bob)
        self.clock(JUST_AFTER)
        self.dropout(t, ann)
        self.assertEqual(self.view(t, bob.session)["me"]["status"], "offered")
        self.assertEqual(self.ok("POST", f"/trips/{t}/accept", {}, bob.session),
                         {"status": "going"})

    def test_follows_the_trip_when_it_moves(self):
        ann = self.member("Ann")
        t = self.trip(places=3)
        self.clock(JUST_AFTER)
        self.ok("PATCH", f"/trips/{t}", {"starts_at": "2027-05-16T09:00:00Z"}, self.boss)
        self.assertEqual(self.signup(t, ann), {"status": "going"})


class PartHours(ServerCase):
    config = {"signup_closes_hours": 1.5}

    def test_part_of_an_hour_counts(self):
        ann, bob = self.member("Ann"), self.member("Bob")
        t = self.trip(places=3)
        self.clock("2027-05-15T07:30:00Z")
        self.assertEqual(self.signup(t, ann), {"status": "going"})
        self.clock("2027-05-15T07:30:01Z")
        self.refused("signups_closed", "POST", f"/trips/{t}/signup", {}, bob.session)


class OpenByDefault(ServerCase):
    def test_default_is_zero_and_open_until_the_start(self):
        config = json.loads((self.data / "config.json").read_text())
        self.assertEqual(config["signup_closes_hours"], 0)
        ann = self.member("Ann")
        t = self.trip()
        self.clock("2027-05-15T08:59:59Z")
        self.assertEqual(self.signup(t, ann), {"status": "going"})
        self.clock(TRIP_AT)
        self.refused("trip_started", "POST", f"/trips/{t}/signup", {}, ann.session)


class BadSetting(ServerCase):
    def test_bad_values_stop_the_start_and_say_why(self):
        self.stop()
        for value in ("-1", "-0.5", '"12"', "null", "true", "[1]", "NaN", "Infinity"):
            with self.subTest(value=value):
                (self.data / "config.json").write_text('{"signup_closes_hours": %s}' % value)
                result = subprocess.run([sys.executable, "server.py"], cwd=ROOT, env=self.env(),
                                        capture_output=True, text=True, timeout=10)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("signup_closes_hours", result.stderr)
