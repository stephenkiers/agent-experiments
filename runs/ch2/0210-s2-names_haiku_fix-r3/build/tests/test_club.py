"""Behaviour of the club's rules, checked through the same calls the HTTP server makes."""

import json
import os
import re
import unittest

from tests.harness import ORGANISER, ClubTestCase
from walkclub.config import load_config
from walkclub.errors import StartupError
from walkclub.app import build_club
from walkclub.mailtext import MailText


class FirstStart(ClubTestCase):
    def test_creates_default_config_and_first_organiser(self):
        with open(os.path.join(self.data_dir, "config.json"), encoding="utf-8") as handle:
            config = json.load(handle)
        self.assertEqual(config["timezone"], "Europe/London")
        self.assertEqual(config["reminder_hour"], 9)
        status, body = self.call("GET", "/members", session=self.org)
        self.assertEqual(status, 200)
        self.assertEqual([m["email"] for m in body["members"]], [ORGANISER])
        self.assertTrue(body["members"][0]["organiser"])

    def test_refuses_to_start_without_organiser_email_on_empty_data(self):
        temp = os.path.join(self.data_dir, "fresh")
        os.makedirs(temp)
        with self.assertRaisesRegex(StartupError, "ORGANISER_EMAIL"):
            build_club(temp, {})

    def test_bad_setting_stops_startup_and_says_which(self):
        temp = os.path.join(self.data_dir, "bad")
        os.makedirs(temp)
        with open(os.path.join(temp, "config.json"), "w", encoding="utf-8") as handle:
            json.dump({"reminder_hour": 25}, handle)
        with self.assertRaisesRegex(StartupError, "reminder_hour"):
            load_config(temp)

    def test_unknown_setting_is_refused(self):
        temp = os.path.join(self.data_dir, "typo")
        os.makedirs(temp)
        with open(os.path.join(temp, "config.json"), "w", encoding="utf-8") as handle:
            json.dump({"reminder_our": 9}, handle)
        with self.assertRaisesRegex(StartupError, "reminder_our"):
            load_config(temp)


class Logins(ClubTestCase):
    def test_unknown_address_gets_same_reply_and_no_email(self):
        self.clear_outbox()
        status, body = self.call("POST", "/login/request", {"email": "nobody@example.com"})
        self.assertEqual((status, body), (200, {}))
        self.assertEqual(self.outbox(), [])

    def test_link_rate_limited_to_three_an_hour(self):
        self.add_member("Rita Ray", "rita@example.com")
        self.clear_outbox()
        for _ in range(4):
            self.assertEqual(self.call("POST", "/login/request", {"email": "rita@example.com"})[0], 200)
        self.assertEqual(len(self.mails_to("rita@example.com", "login")), 3)

    def test_rate_limit_counts_addresses_that_are_not_members(self):
        for _ in range(4):
            self.call("POST", "/login/request", {"email": "stranger@example.com"})
        self.clear_outbox()
        self.assertEqual(self.call("POST", "/login/request", {"email": "stranger@example.com"}), (200, {}))
        self.assertEqual(self.outbox(), [])

    def test_link_can_be_used_more_than_once(self):
        self.clear_outbox()
        self.call("POST", "/login/request", {"email": ORGANISER})
        link = self.mails_to(ORGANISER, "login")[-1]["body"]
        token = link.split("token=")[1].split()[0]
        self.assertEqual(self.call("POST", "/login", {"token": token})[0], 200)
        self.assertEqual(self.call("POST", "/login", {"token": token})[0], 200)

    def test_bad_token_refused(self):
        status, body = self.call("POST", "/login", {"token": "nonsense"})
        self.assertEqual(status, 401)
        self.assertEqual(body["error"], "bad_token")

    def test_link_expires_after_seven_days(self):
        self.clear_outbox()
        self.call("POST", "/login/request", {"email": ORGANISER})
        token = self.mails_to(ORGANISER, "login")[-1]["body"].split("token=")[1].split()[0]
        self.set_now("2027-04-09T12:00:00Z")
        status, body = self.call("POST", "/login", {"token": token})
        self.assertEqual(status, 401)
        self.assertEqual(body["error"], "link_expired")

    def test_logout_and_logout_everywhere(self):
        first = self.login(ORGANISER)
        second = self.login(ORGANISER)
        self.assertEqual(self.call("POST", "/logout", session=first), (200, {}))
        self.assertEqual(self.call("GET", "/trips", session=first)[0], 401)
        self.assertEqual(self.call("GET", "/trips", session=second)[0], 200)
        self.assertEqual(self.call("POST", "/logout/all", session=second), (200, {}))
        self.assertEqual(self.call("GET", "/trips", session=second)[0], 401)
        self.assertEqual(self.call("GET", "/trips", session=self.org)[0], 401)

    def test_switched_off_member_cannot_log_in(self):
        mid = self.add_member("Alice Smith", "alice@example.com")
        self.login("alice@example.com")
        self.assertEqual(self.call("DELETE", f"/members/{mid}", session=self.org), (200, {}))
        self.clear_outbox()
        self.call("POST", "/login/request", {"email": "alice@example.com"})
        self.assertEqual(self.mails_to("alice@example.com"), [])


class Members(ClubTestCase):
    def test_welcome_email_and_duplicate_address_refused_ignoring_case_and_spaces(self):
        self.clear_outbox()
        self.add_member("Alice Smith", "alice@example.com")
        self.assertEqual(len(self.mails_to("alice@example.com", "welcome")), 1)
        status, body = self.call("POST", "/members",
                                 {"email": " ALICE@example.com ", "name": "Other", "phone": "", "organiser": False},
                                 session=self.org)
        self.assertEqual((status, body["error"]), (409, "email_taken"))

    def test_member_cannot_add_members_or_read_log(self):
        self.add_member("Alice Smith", "alice@example.com")
        alice = self.login("alice@example.com")
        self.assertEqual(self.call("POST", "/members", {"email": "x@example.com", "name": "X"}, session=alice)[0], 403)
        self.assertEqual(self.call("GET", "/log", session=alice)[0], 403)

    def test_last_organiser_cannot_be_removed_or_demoted(self):
        status, body = self.call("PATCH", f"/members/{self._org_id()}", {"organiser": False}, session=self.org)
        self.assertEqual((status, body["error"]), (409, "last_organiser"))
        status, body = self.call("DELETE", f"/members/{self._org_id()}", session=self.org)
        self.assertEqual((status, body["error"]), (409, "last_organiser"))

    def test_a_second_organiser_can_take_over(self):
        oid = self.add_member("Olive Organiser", "olive@example.com", organiser=True)
        olive = self.login("olive@example.com")
        self.assertEqual(self.call("PATCH", f"/members/{self._org_id()}", {"organiser": False}, session=olive)[0], 200)
        self.assertEqual(self.call("GET", "/members", session=self.org)[0], 403)
        status, body = self.call("PATCH", f"/members/{oid}", {"organiser": False}, session=olive)
        self.assertEqual((status, body["error"]), (409, "last_organiser"))

    def test_switched_off_member_comes_back_with_same_record(self):
        mid = self.add_member("Alice Smith", "alice@example.com")
        self.call("DELETE", f"/members/{mid}", session=self.org)
        status, body = self.call("POST", "/members",
                                 {"email": "alice@example.com", "name": "Alice Jones", "phone": "07700"},
                                 session=self.org)
        self.assertEqual((status, body["id"]), (201, mid))
        listed = {m["id"]: m for m in self.call("GET", "/members", session=self.org)[1]["members"]}
        self.assertEqual(listed[mid]["name"], "Alice Jones")
        self.assertTrue(listed[mid]["active"])

    def _org_id(self):
        return self.call("GET", "/members", session=self.org)[1]["members"][0]["id"]


class Places(ClubTestCase):
    def setUp(self):
        super().setUp()
        self.alice = self.add_member("Alice Smith", "alice@example.com")
        self.bob = self.add_member("Bob Jones", "bob@example.com")
        self.cara = self.add_member("Cara Lee", "cara@example.com")
        self.sess = {
            "alice": self.login("alice@example.com"),
            "bob": self.login("bob@example.com"),
            "cara": self.login("cara@example.com"),
        }

    def test_waiting_list_is_first_come_and_freed_place_goes_to_first_in_line(self):
        trip = self.add_trip(places=1)
        self.assertEqual(self.call("POST", f"/trips/{trip}/signup", {}, self.sess["alice"]),
                         (200, {"status": "going"}))
        self.assertEqual(self.call("POST", f"/trips/{trip}/signup", {}, self.sess["bob"]),
                         (200, {"status": "waiting", "position": 1}))
        self.assertEqual(self.call("POST", f"/trips/{trip}/signup", {}, self.sess["cara"]),
                         (200, {"status": "waiting", "position": 2}))
        self.clear_outbox()
        self.assertEqual(self.call("POST", f"/trips/{trip}/dropout", {}, self.sess["alice"]),
                         (200, {"status": "none"}))
        self.assertEqual(len(self.mails_to("bob@example.com", "promoted")), 1)
        self.assertEqual(self.mails_to("alice@example.com", "dropped_out")[0]["kind"], "dropped_out")
        _, view = self.call("GET", f"/trips/{trip}", session=self.sess["bob"])
        self.assertEqual(view["me"], {"status": "going"})
        self.assertNotIn("waiting", view)
        _, view = self.call("GET", f"/trips/{trip}", session=self.sess["cara"])
        self.assertEqual(view["me"], {"status": "waiting", "position": 1})

    def test_dropping_out_when_not_on_trip_succeeds(self):
        trip = self.add_trip()
        self.assertEqual(self.call("POST", f"/trips/{trip}/dropout", {}, self.sess["bob"]),
                         (200, {"status": "none"}))

    def test_signing_up_again_repeats_where_you_stand(self):
        trip = self.add_trip(places=1)
        self.call("POST", f"/trips/{trip}/signup", {}, self.sess["alice"])
        self.call("POST", f"/trips/{trip}/signup", {}, self.sess["bob"])
        self.assertEqual(self.call("POST", f"/trips/{trip}/signup", {}, self.sess["bob"]),
                         (200, {"status": "waiting", "position": 1}))

    def test_member_view_shows_first_name_and_initial_and_guest_marker(self):
        trip = self.add_trip(places=3)
        self.call("POST", f"/trips/{trip}/signup", {}, self.sess["alice"])
        self.call("POST", f"/trips/{trip}/signup", {"guest_name": "Dana Park"}, self.sess["bob"])
        _, view = self.call("GET", f"/trips/{trip}", session=self.sess["alice"])
        self.assertEqual(view["going"], [{"name": "Alice S."}, {"name": "Bob J. + guest"}])
        self.assertEqual(view["places_taken"], 3)
        _, view = self.call("GET", f"/trips/{trip}", session=self.sess["cara"])
        self.assertNotIn("going", view)
        self.assertEqual(view["places_taken"], 3)

    def test_organiser_sees_full_names_phones_and_guests(self):
        trip = self.add_trip(places=1)
        self.call("POST", f"/trips/{trip}/signup", {"member_id": self.alice}, self.org)
        self.call("POST", f"/trips/{trip}/signup", {"member_id": self.bob, "guest_name": "Dana Park"}, self.org)
        _, view = self.call("GET", f"/trips/{trip}", session=self.org)
        self.assertEqual(view["going"][0]["name"], "Alice Smith")
        self.assertEqual(view["waiting"][0]["name"], "Bob Jones")
        self.assertEqual(view["waiting"][0]["guest_name"], "Dana Park")

    def test_organiser_adding_over_the_limit_joins_waiting_list(self):
        trip = self.add_trip(places=1)
        self.call("POST", f"/trips/{trip}/signup", {}, self.sess["alice"])
        self.assertEqual(self.call("POST", f"/trips/{trip}/signup", {"member_id": self.bob}, self.org),
                         (200, {"status": "waiting", "position": 1}))

    def test_organisers_take_a_place_like_anyone(self):
        trip = self.add_trip(places=1)
        self.assertEqual(self.call("POST", f"/trips/{trip}/signup", {}, self.org), (200, {"status": "going"}))

    def test_reducing_places_keeps_everyone_and_blocks_new_sign_ups(self):
        trip = self.add_trip(places=2)
        self.call("POST", f"/trips/{trip}/signup", {}, self.sess["alice"])
        self.call("POST", f"/trips/{trip}/signup", {}, self.sess["bob"])
        self.assertEqual(self.call("PATCH", f"/trips/{trip}", {"places": 1}, self.org), (200, {}))
        _, view = self.call("GET", f"/trips/{trip}", session=self.sess["alice"])
        self.assertEqual(view["me"], {"status": "going"})
        self.assertEqual(view["places_taken"], 2)
        self.assertEqual(self.call("POST", f"/trips/{trip}/signup", {}, self.sess["cara"]),
                         (200, {"status": "waiting", "position": 1}))

    def test_removing_a_member_frees_their_place(self):
        trip = self.add_trip(places=1)
        self.call("POST", f"/trips/{trip}/signup", {}, self.sess["alice"])
        self.call("POST", f"/trips/{trip}/signup", {}, self.sess["bob"])
        self.clear_outbox()
        self.assertEqual(self.call("DELETE", f"/members/{self.alice}", session=self.org), (200, {}))
        self.assertEqual(len(self.mails_to("bob@example.com", "promoted")), 1)
        self.assertEqual(self.mails_to("alice@example.com"), [])

    def test_trip_started_refuses_sign_up_and_dropout(self):
        trip = self.add_trip(starts_at="2027-04-01T13:00:00Z", places=2)
        self.call("POST", f"/trips/{trip}/signup", {}, self.sess["alice"])
        self.set_now("2027-04-01T13:00:00Z")
        status, body = self.call("POST", f"/trips/{trip}/signup", {}, self.sess["bob"])
        self.assertEqual((status, body["error"]), (409, "trip_started"))
        status, body = self.call("POST", f"/trips/{trip}/dropout", {}, self.sess["alice"])
        self.assertEqual((status, body["error"]), (409, "trip_started"))
        _, view = self.call("GET", f"/trips/{trip}", session=self.sess["alice"])
        self.assertEqual(view["me"], {"status": "going"})

    def test_dropout_and_signup_again_goes_to_back_of_queue(self):
        trip = self.add_trip(places=1)
        self.call("POST", f"/trips/{trip}/signup", {}, self.sess["alice"])
        self.call("POST", f"/trips/{trip}/signup", {}, self.sess["bob"])
        self.call("POST", f"/trips/{trip}/signup", {}, self.sess["cara"])
        self.call("POST", f"/trips/{trip}/dropout", {}, self.sess["bob"])
        self.assertEqual(self.call("POST", f"/trips/{trip}/signup", {}, self.sess["bob"]),
                         (200, {"status": "waiting", "position": 2}))

    def test_organiser_list_of_trips_hides_past_unless_asked(self):
        self.add_trip(title="Future", starts_at="2027-06-01T09:00:00Z")
        self.add_trip(title="Soon", starts_at="2027-04-05T09:00:00Z")
        self.set_now("2027-04-06T00:00:00Z")
        titles = [t["title"] for t in self.call("GET", "/trips", session=self.org)[1]["trips"]]
        self.assertEqual(titles, ["Future"])
        titles = [t["title"] for t in self.call("GET", "/trips?past=true", session=self.org)[1]["trips"]]
        self.assertEqual(titles, ["Soon", "Future"])


class Guests(ClubTestCase):
    def setUp(self):
        super().setUp()
        self.alice = self.add_member("Alice Smith", "alice@example.com")
        self.bob = self.add_member("Bob Jones", "bob@example.com")
        self.alice_s = self.login("alice@example.com")
        self.bob_s = self.login("bob@example.com")

    def test_guest_waits_with_member_and_is_passed_over_for_single_places(self):
        trip = self.add_trip(places=1)
        self.call("POST", f"/trips/{trip}/signup", {}, self.alice_s)
        self.assertEqual(self.call("POST", f"/trips/{trip}/signup", {"guest_name": "Carol Diaz"}, self.bob_s),
                         (200, {"status": "waiting", "position": 1}))
        self.assertEqual(self.call("POST", f"/trips/{trip}/dropout", {}, self.alice_s), (200, {"status": "none"}))
        _, view = self.call("GET", f"/trips/{trip}", session=self.bob_s)
        self.assertEqual(view["me"], {"status": "waiting", "position": 1})

    def test_guest_on_full_trip_refused_and_booking_unchanged(self):
        trip = self.add_trip(places=1)
        self.call("POST", f"/trips/{trip}/signup", {}, self.alice_s)
        status, body = self.call("POST", f"/trips/{trip}/signup", {"guest_name": "Pat"}, self.alice_s)
        self.assertEqual((status, body["error"]), (409, "no_place_free"))
        _, view = self.call("GET", f"/trips/{trip}", session=self.alice_s)
        self.assertIsNone(view["my_guest_name"])
        self.assertEqual(view["places_taken"], 1)

    def test_member_with_place_adds_guest_when_room_then_removes_it(self):
        trip = self.add_trip(places=2)
        self.call("POST", f"/trips/{trip}/signup", {}, self.alice_s)
        self.assertEqual(self.call("POST", f"/trips/{trip}/signup", {"guest_name": "Pat"}, self.alice_s),
                         (200, {"status": "going"}))
        _, view = self.call("GET", f"/trips/{trip}", session=self.alice_s)
        self.assertEqual(view["places_taken"], 2)
        self.assertEqual(self.call("DELETE", f"/trips/{trip}/guest", {}, self.alice_s),
                         (200, {"status": "going"}))
        _, view = self.call("GET", f"/trips/{trip}", session=self.alice_s)
        self.assertEqual(view["places_taken"], 1)


class NoGuests(ClubTestCase):
    config = {"guest_limit": 0}

    def test_guests_refused_when_club_allows_none(self):
        self.add_member("Alice Smith", "alice@example.com")
        alice = self.login("alice@example.com")
        trip = self.add_trip(places=2)
        status, body = self.call("POST", f"/trips/{trip}/signup", {"guest_name": "Pat"}, alice)
        self.assertEqual((status, body["error"]), (400, "guests_not_allowed"))
        self.assertEqual(self.call("POST", f"/trips/{trip}/signup", {}, alice), (200, {"status": "going"}))


class TripsAndCancellation(ClubTestCase):
    def setUp(self):
        super().setUp()
        self.ids = {n: self.add_member(n, f"{n.lower()}@example.com") for n in ("Ann", "Ben", "Cy")}
        self.sess = {n: self.login(f"{n.lower()}@example.com") for n in self.ids}

    def test_cancel_emails_everyone_signed_up_or_waiting_and_trip_stays_listed(self):
        trip = self.add_trip(places=1)
        for name in ("Ann", "Ben", "Cy"):
            self.call("POST", f"/trips/{trip}/signup", {}, self.sess[name])
        self.clear_outbox()
        self.assertEqual(self.call("POST", f"/trips/{trip}/cancel", {}, self.org), (200, {}))
        for address in ("ann@example.com", "ben@example.com", "cy@example.com"):
            self.assertEqual(len(self.mails_to(address, "cancelled")), 1)
        listed = self.call("GET", "/trips", session=self.sess["Ann"])[1]["trips"]
        self.assertTrue(listed[0]["cancelled"])
        status, body = self.call("POST", f"/trips/{trip}/signup", {}, self.sess["Ann"])
        self.assertEqual((status, body["error"]), (409, "trip_cancelled"))

    def test_time_change_emails_all_keep_places_and_title_change_emails_nobody(self):
        trip = self.add_trip(places=1)
        self.call("POST", f"/trips/{trip}/signup", {}, self.sess["Ann"])
        self.call("POST", f"/trips/{trip}/signup", {}, self.sess["Ben"])
        self.clear_outbox()
        self.call("PATCH", f"/trips/{trip}", {"title": "Ridge walk"}, self.org)
        self.assertEqual(self.outbox(), [])
        self.call("PATCH", f"/trips/{trip}", {"starts_at": "2027-06-02T09:00:00Z"}, self.org)
        self.assertEqual(len(self.mails_to("ann@example.com", "time_changed")), 1)
        ben_mail = self.mails_to("ben@example.com", "time_changed")[0]
        self.assertIn("Ridge walk", ben_mail["subject"])
        self.assertIn("Was: Tuesday 1 June 2027 at 10:00", ben_mail["body"])
        self.assertIn("Now: Wednesday 2 June 2027 at 10:00", ben_mail["body"])

    def test_past_and_nonexistent_times_refused(self):
        status, body = self.call("POST", "/trips",
                                 {"title": "Old", "starts_at": "2020-01-01T09:00:00Z", "places": 1},
                                 session=self.org)
        self.assertEqual((status, body["error"]), (400, "time_in_past"))
        status, body = self.call("POST", "/trips",
                                 {"title": " ", "starts_at": "2027-06-01T09:00:00Z", "places": 1},
                                 session=self.org)
        self.assertEqual(status, 400)
        status, body = self.call("POST", "/trips",
                                 {"title": "Ok", "starts_at": "2027-06-01T09:00:00Z", "places": 0},
                                 session=self.org)
        self.assertEqual(status, 400)

    def test_members_cannot_create_or_edit_trips(self):
        status, body = self.call("POST", "/trips",
                                 {"title": "Mine", "starts_at": "2027-06-01T09:00:00Z", "places": 1},
                                 session=self.sess["Ann"])
        self.assertEqual((status, body["error"]), (403, "organisers_only"))

    def test_contacts_must_be_organisers_and_get_replies(self):
        trip = self.add_trip()
        status, body = self.call("PATCH", f"/trips/{trip}", {"contacts": [self.ids["Ann"]]}, self.org)
        self.assertEqual((status, body["error"]), (400, "not_organiser"))
        self.assertEqual(self.call("PATCH", f"/trips/{trip}", {"contacts": []}, self.org), (200, {}))
        self.call("POST", f"/trips/{trip}/signup", {}, self.sess["Ann"])
        self.clear_outbox()
        self.call("PATCH", f"/trips/{trip}", {"starts_at": "2027-06-02T09:00:00Z"}, self.org)
        mail = self.mails_to("ann@example.com", "time_changed")[0]
        self.assertEqual(mail["reply_to"], [ORGANISER])  # no contacts left: the club contact (first organiser)

    def test_removing_a_member_removes_them_from_future_trips_only(self):
        future = self.add_trip(places=2)
        self.call("POST", f"/trips/{future}/signup", {}, self.sess["Ann"])
        self.assertEqual(self.call("DELETE", f"/members/{self.ids['Ann']}", session=self.org), (200, {}))
        _, view = self.call("GET", f"/trips/{future}", session=self.org)
        self.assertEqual(view["places_taken"], 0)
        self.assertEqual(view["going"], [])


class LateWindowAndReminders(ClubTestCase):
    def setUp(self):
        super().setUp()
        self.ids = {n: self.add_member(n, f"{n.lower()}@example.com") for n in ("Ann", "Ben", "Cy")}
        self.sess = {n: self.login(f"{n.lower()}@example.com") for n in self.ids}

    def test_late_window_offers_freed_place_to_everyone_waiting_first_to_accept_gets_it(self):
        trip = self.add_trip(starts_at="2027-04-02T12:00:00Z", places=1)
        self.set_now("2027-04-01T13:00:00Z")  # inside the last 24 hours
        self.assertEqual(self.call("POST", f"/trips/{trip}/signup", {}, self.sess["Ann"]),
                         (200, {"status": "going"}))
        self.assertEqual(self.call("POST", f"/trips/{trip}/signup", {}, self.sess["Ben"]),
                         (200, {"status": "waiting", "position": 1}))
        self.assertEqual(self.call("POST", f"/trips/{trip}/signup", {}, self.sess["Cy"]),
                         (200, {"status": "waiting", "position": 2}))
        self.clear_outbox()
        self.call("POST", f"/trips/{trip}/dropout", {}, self.sess["Ann"])
        self.assertEqual(self.mails_to("ben@example.com", "promoted"), [])
        self.assertEqual(len(self.mails_to("ben@example.com", "offer")), 1)
        self.assertEqual(len(self.mails_to("cy@example.com", "offer")), 1)
        organiser_mails = self.mails_to(ORGANISER, "late_dropout")
        self.assertEqual(len(organiser_mails), 1)
        self.assertIn("1. Ben", organiser_mails[0]["body"])
        self.assertIn("Ann", organiser_mails[0]["body"])
        _, view = self.call("GET", f"/trips/{trip}", session=self.sess["Ben"])
        self.assertEqual(view["me"], {"status": "offered"})
        self.assertEqual(self.call("POST", f"/trips/{trip}/accept", {}, self.sess["Ben"]),
                         (200, {"status": "going"}))
        status, body = self.call("POST", f"/trips/{trip}/accept", {}, self.sess["Cy"])
        self.assertEqual((status, body["error"]), (409, "no_place_free"))
        _, view = self.call("GET", f"/trips/{trip}", session=self.sess["Cy"])
        self.assertEqual(view["me"], {"status": "waiting", "position": 1})

    def test_late_sign_up_with_free_place_and_nobody_waiting_takes_it(self):
        trip = self.add_trip(starts_at="2027-04-02T12:00:00Z", places=1)
        self.set_now("2027-04-01T13:00:00Z")
        self.assertEqual(self.call("POST", f"/trips/{trip}/signup", {}, self.sess["Ann"]),
                         (200, {"status": "going"}))

    def test_reminder_once_two_days_before_at_nine_club_time_going_only(self):
        trip = self.add_trip(starts_at="2027-04-10T12:00:00Z", places=1)
        self.call("POST", f"/trips/{trip}/signup", {}, self.sess["Ann"])
        self.call("POST", f"/trips/{trip}/signup", {}, self.sess["Ben"])
        self.set_now("2027-04-08T07:59:59Z")  # 08:59:59 club time
        self.tick()
        self.assertEqual(self.mails_to("ann@example.com", "reminder"), [])
        self.set_now("2027-04-08T08:00:00Z")  # 09:00 BST
        self.tick()
        self.tick()
        reminders = self.mails_to("ann@example.com", "reminder")
        self.assertEqual(len(reminders), 1)
        self.assertIn("drop out", reminders[0]["body"])
        self.assertEqual(self.mails_to("ben@example.com", "reminder"), [])

    def test_late_joiner_after_reminder_time_gets_reminder_at_once(self):
        trip = self.add_trip(starts_at="2027-04-10T12:00:00Z", places=2)
        self.set_now("2027-04-08T10:00:00Z")
        self.call("POST", f"/trips/{trip}/signup", {}, self.sess["Cy"])
        self.assertEqual(len(self.mails_to("cy@example.com", "reminder")), 1)

    def test_time_change_gives_fresh_reminder_for_new_time(self):
        trip = self.add_trip(starts_at="2027-04-10T12:00:00Z", places=2)
        self.call("POST", f"/trips/{trip}/signup", {}, self.sess["Ann"])
        self.set_now("2027-04-08T08:00:00Z")
        self.tick()
        self.assertEqual(len(self.mails_to("ann@example.com", "reminder")), 1)
        self.call("PATCH", f"/trips/{trip}", {"starts_at": "2027-04-12T12:00:00Z"}, self.org)
        self.set_now("2027-04-10T08:00:00Z")
        self.tick()
        self.assertEqual(len(self.mails_to("ann@example.com", "reminder")), 2)


class Log(ClubTestCase):
    def test_organisers_can_read_who_did_what_and_when(self):
        ann = self.add_member("Ann", "ann@example.com")
        s = self.login("ann@example.com")
        trip = self.add_trip(places=2)
        self.call("POST", f"/trips/{trip}/signup", {}, s)
        self.call("POST", f"/trips/{trip}/dropout", {}, s)
        status, body = self.call("GET", "/log", session=self.org)
        self.assertEqual(status, 200)
        actions = [(e["action"], e["by"], e["member"], e["trip_id"]) for e in body["log"]]
        self.assertIn(("member_added", ORGANISER, "ann@example.com", None), actions)
        self.assertIn(("signed_up", "ann@example.com", "ann@example.com", trip), actions)
        self.assertIn(("dropped_out", "ann@example.com", "ann@example.com", trip), actions)
        self.assertIn(("trip_created", ORGANISER, None, trip), actions)
        self.assertEqual(self.call("DELETE", f"/members/{ann}", session=self.org)[0], 200)


class MailFailures(ClubTestCase):
    """The mail service is down for the whole class, so nothing reaches the outbox.

    Logins are made from the token recorded in the failed mail, which is what a
    retry would send.
    """

    mail_sender = "tests.failing_mail"
    login_organiser = False

    def login_from_failed_mail(self, address):
        self.call("POST", "/login/request", {"email": address})
        failed = [f for f in self.club.store.data["mail_failures"].values() if f["to"] == address]
        token = re.search(r"token=([A-Za-z0-9_\-]+)", failed[-1]["message"]["body"]).group(1)
        return self.call("POST", "/login", {"token": token})[1]["session"]

    def test_failed_mail_is_kept_listed_and_retried(self):
        session = self.login_from_failed_mail(ORGANISER)
        status, body = self.call("GET", "/mail/failures", session=session)
        self.assertEqual(status, 200)
        failure = body["failures"][0]
        self.assertEqual((failure["kind"], failure["attempts"], failure["retrying"]), ("login", 1, True))
        self.assertIn("mail service is down", failure["error"])
        self.set_now("2027-04-01T12:06:00Z")
        self.tick()
        body = self.call("GET", "/mail/failures", session=session)[1]
        self.assertEqual(body["failures"][0]["attempts"], 2)

    def test_action_still_goes_through_when_mail_is_down(self):
        session = self.login_from_failed_mail(ORGANISER)
        status, body = self.call("POST", "/members",
                                 {"email": "ben@example.com", "name": "Ben", "phone": ""}, session=session)
        self.assertEqual(status, 201)
        kinds = [f["kind"] for f in self.call("GET", "/mail/failures", session=session)[1]["failures"]]
        self.assertIn("welcome", kinds)


class MailWording(ClubTestCase):
    def test_broken_template_falls_back_to_builtin_wording(self):
        folder = os.path.join(self.data_dir, "templates")
        os.makedirs(folder)
        with open(os.path.join(folder, "login.txt"), "w", encoding="utf-8") as handle:
            handle.write("Subject: Hi {nope}\n\nbody")
        subject, body = MailText(folder).render("login", {"name": "Ann", "link": "https://x/login?token=t"})
        self.assertEqual(subject, "Your login link for the walking club")
        self.assertIn("https://x/login?token=t", body)

    def test_edited_template_is_used_and_missing_one_falls_back(self):
        folder = os.path.join(self.data_dir, "templates")
        os.makedirs(folder)
        with open(os.path.join(folder, "welcome.txt"), "w", encoding="utf-8") as handle:
            handle.write("Subject: Welcome, {name}\n\nHello {name}, do come along.\n")
        subject, body = MailText(folder).render("welcome", {"name": "Ann"})
        self.assertEqual(subject, "Welcome, Ann")
        self.assertIn("do come along", body)
        subject, _ = MailText(folder).render("cancelled", {"name": "Ann", "trip_title": "T", "trip_time": "X"})
        self.assertIn("cancelled", subject)


if __name__ == "__main__":
    unittest.main()
