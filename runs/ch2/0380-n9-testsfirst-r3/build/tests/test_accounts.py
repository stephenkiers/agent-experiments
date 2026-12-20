"""Logging in, members and settings."""
import json
import os

from club.app import App
from club.config import ConfigError
from tests.support import BOSS, ClubTest


class Login(ClubTest):
    def test_first_organiser_can_log_in(self):
        self.assertTrue(self.boss["organiser"])

    def test_link_works_for_seven_days_and_more_than_once(self):
        self.call("POST", "/login/request", {"email": BOSS})
        token = self.mail("login")[-1]["body"].split("token=")[1].split()[0]
        self.clock("2027-04-08T07:59:00Z")
        self.call("POST", "/login", {"token": token})
        self.call("POST", "/login", {"token": token})
        self.clock("2027-04-08T08:01:00Z")
        self.call("POST", "/login", {"token": token}, expect=401)

    def test_unknown_address_gets_same_reply_and_no_mail(self):
        before = len(self.mail())
        self.assertEqual(self.call("POST", "/login/request", {"email": "x@y.org"}), {})
        self.assertEqual(len(self.mail()), before)

    def test_at_most_three_links_an_hour(self):
        for _ in range(5):
            self.assertEqual(self.call("POST", "/login/request", {"email": " BOSS@club.example"}), {})
        self.assertEqual(len(self.mail("login", BOSS)), 3)  # one was used by setUp
        self.clock("2027-04-01T09:01:00Z")
        self.call("POST", "/login/request", {"email": BOSS})
        self.assertEqual(len(self.mail("login", BOSS)), 4)

    def test_session_lasts_90_days(self):
        self.clock("2027-06-29T08:00:00Z")
        self.call("GET", "/trips", who=self.boss)
        self.clock("2027-07-01T08:00:00Z")
        self.call("GET", "/trips", who=self.boss, expect=401)

    def test_logout_ends_one_session_and_logout_all_ends_every_one(self):
        second, third = self.login(BOSS), self.login(BOSS)
        self.call("POST", "/logout", {}, self.boss)
        self.call("GET", "/trips", who=self.boss, expect=401)
        self.call("GET", "/trips", who=second)
        self.call("POST", "/logout/all", {}, second)
        self.call("GET", "/trips", who=third, expect=401)


class Members(ClubTest):
    def test_new_member_is_welcomed(self):
        self.member("Mary Oakes")
        self.assertEqual(len(self.mail("welcome", "mary@example.org")), 1)

    def test_same_address_ignoring_case_and_spaces_is_refused(self):
        self.member("Mary Oakes")
        reply = self.call("POST", "/members", {"email": " Mary @Example.org", "name": "M"},
                          self.boss, 409)
        self.assertEqual(reply["error"], "email_taken")

    def test_ordinary_member_cannot_manage_members_or_trips(self):
        mary = self.member("Mary Oakes")
        self.call("GET", "/members", who=mary, expect=403)
        self.call("POST", "/trips", {"title": "a", "starts_at": "2027-05-01T08:00:00Z",
                                     "places": 1}, mary, 403)

    def test_last_organiser_cannot_be_removed_or_demoted(self):
        me = self.boss["member_id"]
        self.call("DELETE", f"/members/{me}", who=self.boss, expect=409)
        self.call("PATCH", f"/members/{me}", {"organiser": False}, self.boss, 409)

    def test_removed_member_is_switched_off_silently_and_place_passes_on(self):
        mary, ann = self.member("Mary Oakes"), self.member("Ann Bell")
        trip = self.trip(places=1)
        self.signup(trip, mary)
        self.signup(trip, ann)
        before = len(self.mail(to=mary["email"]))
        self.call("DELETE", f"/members/{mary['member_id']}", who=self.boss)
        self.call("GET", "/trips", who=mary, expect=401)
        self.assertEqual(len(self.mail(to=mary["email"])), before)
        self.assertEqual([p["name"] for p in self.view(trip)["going"]], ["Ann Bell"])
        listed = self.call("GET", "/members", who=self.boss)["members"]
        self.assertIn(False, [m["active"] for m in listed])

    def test_past_trips_still_show_a_removed_member(self):
        mary = self.member("Mary Oakes")
        trip = self.trip()
        self.signup(trip, mary)
        self.at("2027-05-02T08:00:00Z")
        self.call("DELETE", f"/members/{mary['member_id']}", who=self.boss)
        self.assertEqual(self.view(trip)["places_taken"], 1)

    def test_adding_a_removed_address_again_revives_the_record(self):
        mary = self.member("Mary Oakes")
        self.call("DELETE", f"/members/{mary['member_id']}", who=self.boss)
        again = self.call("POST", "/members", {"email": mary["email"], "name": "Mary Smith"},
                          self.boss, 201)
        self.assertEqual(again["id"], mary["member_id"])


class Settings(ClubTest):
    def test_missing_config_is_written_with_usual_values(self):
        with open(os.path.join(self.dir, "config.json")) as f:
            config = json.load(f)
        self.assertEqual((config["late_window_hours"], config["reminder_days"],
                          config["reminder_hour"], config["guest_limit"],
                          config["timezone"]), (24, 2, 9, 1, "Europe/London"))

    def test_a_mistake_in_config_stops_startup(self):
        for bad in ("{oops", '{"reminder_hour": 24}', '{"guest_limit": 2}', '{"remindr_days": 1}'):
            with open(os.path.join(self.dir, "config.json"), "w") as f:
                f.write(bad)
            with self.assertRaises(ConfigError, msg=bad):
                App(self.dir, BOSS)
