"""Behaviour of the club service, checked through its operations and the clock."""

import json
import os
import threading
import unittest

from walkclub.app import Settings, build_club
from walkclub.config import load_config
from walkclub.errors import ClubError, StartupError

from .support import REPO, ClubTestCase, ORGANISER_EMAIL, ORGANISER_ID


def build_on(data_dir, **overrides):
    """Start a club on a folder the way the server does, from the given settings."""
    values = dict(port=0, data_dir=data_dir, organiser_email=ORGANISER_EMAIL, auth_mode="link",
                  mail_sender=None, import_file=None)
    values.update(overrides)
    return build_club(Settings(**values), str(REPO))[0]


class SignInTests(ClubTestCase):
    def test_link_request_gives_same_reply_for_member_and_stranger(self):
        club = self.make_club()
        ann = self.add_member(club, "Ann Smith", "ann@example.com")
        member_reply = club.request_login("ann@example.com")
        stranger_reply = club.request_login("nobody@example.com")
        self.assertEqual(member_reply, stranger_reply)
        self.assertEqual(len(self.mails("ann@example.com", "login")), 1)
        self.assertEqual(self.mails("nobody@example.com"), [])
        self.assertTrue(ann)

    def test_link_request_is_limited_to_three_an_hour_and_reply_is_unchanged(self):
        club = self.make_club()
        self.add_member(club, "Ann Smith", "ann@example.com")
        replies = [club.request_login("ann@example.com") for _ in range(4)]
        self.assertEqual(len(self.mails("ann@example.com", "login")), 3)
        self.assertEqual(replies[0], replies[3])

    def test_address_comparison_ignores_case_and_spaces(self):
        club = self.make_club()
        self.add_member(club, "Ann Smith", "ann@example.com")
        with self.assertRaises(ClubError) as refused:
            club.add_member(ORGANISER_ID, {"email": " ANN@example.com ", "name": "Other", "phone": ""})
        self.assertEqual(refused.exception.status, 409)
        club.request_login("A N N@Example.com")
        self.assertEqual(len(self.mails("ann@example.com", "login")), 1)

    def test_link_works_twice_on_day_six_and_fails_on_day_eight(self):
        club = self.make_club()
        self.add_member(club, "Ann Smith", "ann@example.com")
        club.request_login("ann@example.com")
        token = self.login_token(self.mails("ann@example.com", "login")[-1])
        club.login(token)
        self.set_now("2027-04-07T08:00:00Z")
        club.login(token)
        self.set_now("2027-04-09T08:00:00Z")
        with self.assertRaises(ClubError) as refused:
            club.login(token)
        self.assertEqual(refused.exception.status, 401)

    def test_session_lasts_ninety_days(self):
        club = self.make_club()
        ann = self.add_member(club, "Ann Smith", "ann@example.com")
        session = self.sign_in(club, "ann@example.com")
        self.set_now("2027-06-29T08:00:00Z")
        self.assertEqual(club.member_for_session(session), ann)
        self.set_now("2027-07-02T08:00:00Z")
        with self.assertRaises(ClubError):
            club.member_for_session(session)

    def test_removed_member_cannot_sign_in_and_sessions_stop(self):
        club = self.make_club()
        ann = self.add_member(club, "Ann Smith", "ann@example.com")
        session = self.sign_in(club, "ann@example.com")
        club.remove_member(ORGANISER_ID, ann)
        with self.assertRaises(ClubError):
            club.member_for_session(session)
        club.request_login("ann@example.com")
        self.assertEqual(len(self.mails("ann@example.com", "login")), 1)

    def test_unknown_address_creates_no_member(self):
        club = self.make_club()
        club.request_login("stranger@example.com")
        members = club.list_members(ORGANISER_ID)["members"]
        self.assertEqual([m["email"] for m in members], [ORGANISER_EMAIL])

    def test_header_mode_refuses_links_and_trusts_the_header(self):
        club = self.make_club(auth_mode="header")
        ann = self.add_member(club, "Ann Smith", "ann@example.com")
        with self.assertRaises(ClubError) as refused:
            club.request_login("ann@example.com")
        self.assertEqual(refused.exception.status, 403)
        self.assertEqual(club.member_for_header("ann@example.com"), ann)
        with self.assertRaises(ClubError):
            club.member_for_header("nobody@example.com")


class SignUpTests(ClubTestCase):
    def setUp(self):
        super().setUp()
        self.club = self.make_club()
        self.ann = self.add_member(self.club, "Ann Smith", "ann@example.com")
        self.bob = self.add_member(self.club, "Bob Jones", "bob@example.com")
        self.cat = self.add_member(self.club, "Cat Lee", "cat@example.com")
        self.trip = self.add_trip(self.club, places=2)

    def trip_view(self, member_id):
        return self.club.get_trip(member_id, self.trip)

    def test_sign_up_takes_a_place_and_repeat_sign_up_changes_nothing(self):
        first = self.club.sign_up(self.ann, self.trip, {})
        again = self.club.sign_up(self.ann, self.trip, {})
        self.assertEqual(first, {"status": "going", "waiting": False})
        self.assertEqual(first, again)
        self.assertEqual(self.trip_view(self.ann)["places_taken"], 1)

    def test_full_trip_puts_people_on_the_waiting_list_in_order(self):
        self.club.sign_up(self.ann, self.trip, {})
        self.club.sign_up(self.bob, self.trip, {})
        reply = self.club.sign_up(self.cat, self.trip, {})
        self.assertEqual(reply, {"status": "waiting", "waiting": True, "position": 1})
        dan = self.add_member(self.club, "Dan Hill", "dan@example.com")
        self.assertEqual(self.club.sign_up(dan, self.trip, {})["position"], 2)

    def test_dropping_out_passes_the_place_to_the_first_waiting_member_with_mail(self):
        self.club.sign_up(self.ann, self.trip, {})
        self.club.sign_up(self.bob, self.trip, {})
        self.club.sign_up(self.cat, self.trip, {})
        self.mail.clear()
        self.club.drop_out(self.ann, self.trip, {})
        view = self.club.get_trip(ORGANISER_ID, self.trip)
        self.assertEqual([p["member_id"] for p in view["going"]], [self.bob, self.cat])
        self.assertEqual(len(self.mails("cat@example.com", "going")), 1)
        self.assertEqual(self.mails("bob@example.com"), [])

    def test_member_cannot_hold_two_places(self):
        self.club.sign_up(self.ann, self.trip, {})
        self.club.sign_up(self.ann, self.trip, {"guest_name": "Ann Junior"})
        self.assertEqual(self.trip_view(self.ann)["places_taken"], 2)

    def test_guest_takes_two_places_and_a_second_guest_is_refused(self):
        self.club.sign_up(self.ann, self.trip, {"guest_name": "Pat Doe"})
        self.assertEqual(self.trip_view(self.ann)["places_taken"], 2)
        with self.assertRaises(ClubError) as refused:
            self.club.sign_up(self.ann, self.trip, {"guest_name": "Sam Roe"})
        self.assertEqual(refused.exception.status, 409)

    def test_guest_cannot_be_added_on_a_full_trip_and_booking_is_unchanged(self):
        self.club.sign_up(self.ann, self.trip, {})
        self.club.sign_up(self.bob, self.trip, {})
        with self.assertRaises(ClubError):
            self.club.sign_up(self.ann, self.trip, {"guest_name": "Pat Doe"})
        self.assertEqual(self.club.get_trip(ORGANISER_ID, self.trip)["going"][0]["guest_name"], None)

    def test_single_goes_ahead_of_a_pair_when_one_place_frees(self):
        trip = self.add_trip(self.club, title="Pairs", places=2)
        self.club.sign_up(self.ann, trip, {})
        self.club.sign_up(self.bob, trip, {})
        self.club.sign_up(self.cat, trip, {"guest_name": "Pat Doe"})
        dan = self.add_member(self.club, "Dan Hill", "dan@example.com")
        self.club.sign_up(dan, trip, {})
        self.club.drop_out(self.ann, trip, {})
        view = self.club.get_trip(ORGANISER_ID, trip)
        self.assertEqual([p["member_id"] for p in view["going"]], [self.bob, dan])
        self.assertEqual(view["waiting"][0]["member_id"], self.cat)
        self.assertEqual(view["waiting"][0]["position"], 1)

    def test_dropout_after_start_is_refused_and_still_listed(self):
        self.club.sign_up(self.ann, self.trip, {})
        self.set_now("2027-05-02T08:00:00Z")
        with self.assertRaises(ClubError) as refused:
            self.club.drop_out(self.ann, self.trip, {})
        self.assertEqual(refused.exception.status, 409)
        self.assertEqual(self.club.get_trip(ORGANISER_ID, self.trip)["going"][0]["member_id"], self.ann)

    def test_sign_up_after_start_is_refused(self):
        self.set_now("2027-05-02T08:00:00Z")
        with self.assertRaises(ClubError):
            self.club.sign_up(self.ann, self.trip, {})

    def test_members_cannot_act_for_others_but_organisers_can(self):
        with self.assertRaises(ClubError) as refused:
            self.club.sign_up(self.ann, self.trip, {"member_id": self.bob})
        self.assertEqual(refused.exception.status, 403)
        self.club.sign_up(ORGANISER_ID, self.trip, {"member_id": self.bob})
        self.assertEqual(self.trip_view(self.bob)["me"]["status"], "going")
        self.assertTrue(any(e["action"] == "signed_up" and e["member"] == "bob@example.com"
                            for e in self.club.audit_log(ORGANISER_ID)["log"]))

    def test_member_cannot_create_or_cancel_trips(self):
        with self.assertRaises(ClubError) as refused:
            self.club.create_trip(self.ann, {"title": "Sneaky", "starts_at": "2027-06-01T08:00:00Z", "places": 3})
        self.assertEqual(refused.exception.status, 403)
        with self.assertRaises(ClubError):
            self.club.cancel_trip(self.ann, self.trip)

    def test_member_view_shows_names_and_count_only_as_allowed(self):
        trip = self.add_trip(self.club, places=4)
        self.club.sign_up(self.ann, trip, {})
        self.club.sign_up(self.bob, trip, {"guest_name": "Pat Quin"})
        going_view = self.club.get_trip(self.ann, trip)
        self.assertEqual(going_view["going"], [{"name": "Bob J."}, {"name": "Pat Q."}])
        self.assertNotIn("waiting", going_view)
        self.assertNotIn("phone", json.dumps(going_view))
        dan = self.add_member(self.club, "Dan Hill", "dan@example.com")
        outside = self.club.get_trip(dan, trip)
        self.assertEqual(outside["going_count"], 3)
        self.assertNotIn("going", outside)
        self.assertEqual(outside["me"], {"status": "none"})

    def test_waiting_member_sees_own_position_only(self):
        self.club.sign_up(self.ann, self.trip, {})
        self.club.sign_up(self.bob, self.trip, {})
        self.club.sign_up(self.cat, self.trip, {})
        view = self.trip_view(self.cat)
        self.assertEqual(view["me"], {"status": "waiting", "position": 1, "offer_until": None})
        self.assertNotIn("waiting", view)
        self.assertNotIn("going", view)

    def test_organiser_view_has_names_phones_and_waiting_list(self):
        self.club.sign_up(self.ann, self.trip, {"guest_name": "Pat Doe"})
        self.club.sign_up(self.bob, self.trip, {})
        view = self.club.get_trip(ORGANISER_ID, self.trip)
        self.assertEqual(view["going"][0], {"member_id": self.ann, "name": "Ann Smith",
                                            "phone": "07700 900000", "guest_name": "Pat Doe"})
        self.assertEqual(view["waiting"][0]["member_id"], self.bob)
        self.assertEqual(view["waiting"][0]["position"], 1)


class TripChangeTests(ClubTestCase):
    def setUp(self):
        super().setUp()
        self.club = self.make_club()
        self.members = [self.add_member(self.club, f"Member {n}", f"m{n}@example.com") for n in range(1, 8)]

    def test_cancelled_trip_stays_listed_and_everyone_is_told(self):
        trip = self.add_trip(self.club, places=1)
        self.club.sign_up(self.members[0], trip, {})
        self.club.sign_up(self.members[1], trip, {})
        self.mail.clear()
        self.club.cancel_trip(ORGANISER_ID, trip)
        listed = self.club.list_trips(ORGANISER_ID, include_past=False)["trips"]
        self.assertTrue(any(t["id"] == trip and t["cancelled"] for t in listed))
        self.assertEqual(len(self.mails(kind="trip_cancelled")), 2)

    def test_cutting_places_removes_nobody(self):
        trip = self.add_trip(self.club, places=5)
        for member in self.members[:5]:
            self.club.sign_up(member, trip, {})
        self.club.update_trip(ORGANISER_ID, trip, {"places": 3})
        self.assertEqual(self.club.get_trip(ORGANISER_ID, trip)["places_taken"], 5)
        self.assertEqual(self.club.sign_up(self.members[5], trip, {})["status"], "waiting")
        self.club.drop_out(self.members[0], trip, {})
        self.club.drop_out(self.members[1], trip, {})
        self.assertEqual(self.club.get_trip(ORGANISER_ID, trip)["places_taken"], 3)
        self.assertEqual(self.club.get_trip(ORGANISER_ID, trip)["waiting"][0]["member_id"], self.members[5])
        self.club.drop_out(self.members[2], trip, {})
        view = self.club.get_trip(ORGANISER_ID, trip)
        self.assertIn(self.members[5], [p["member_id"] for p in view["going"]])
        self.assertEqual(view["waiting"], [])

    def test_raising_places_moves_the_first_waiting_members_up_with_mail(self):
        trip = self.add_trip(self.club, places=1)
        for member in self.members[:4]:
            self.club.sign_up(member, trip, {})
        self.mail.clear()
        self.club.update_trip(ORGANISER_ID, trip, {"places": 3})
        view = self.club.get_trip(ORGANISER_ID, trip)
        self.assertEqual([p["member_id"] for p in view["going"]], self.members[:3])
        self.assertEqual(len(self.mails("m2@example.com", "going")), 1)
        self.assertEqual(len(self.mails("m4@example.com", "going")), 0)

    def test_organiser_cannot_remove_their_own_access(self):
        with self.assertRaises(ClubError):
            self.club.update_member(ORGANISER_ID, ORGANISER_ID, {"organiser": False})

    def test_trips_are_listed_soonest_first_and_past_trips_are_hidden(self):
        late = self.add_trip(self.club, title="Late", starts="2027-06-01T08:00:00Z")
        early = self.add_trip(self.club, title="Early", starts="2027-04-20T08:00:00Z")
        self.set_now("2027-04-10T08:00:00Z")
        self.assertEqual([t["id"] for t in self.club.list_trips(self.members[0], False)["trips"]], [early, late])
        self.set_now("2027-04-25T08:00:00Z")
        self.assertEqual([t["id"] for t in self.club.list_trips(self.members[0], False)["trips"]], [late])
        self.assertEqual(len(self.club.list_trips(self.members[0], True)["trips"]), 2)

    def test_past_start_time_is_refused(self):
        with self.assertRaises(ClubError):
            self.add_trip(self.club, starts="2026-01-01T08:00:00Z")


class LastHoursTests(ClubTestCase):
    def setUp(self):
        super().setUp()
        self.club = self.make_club()
        self.ann = self.add_member(self.club, "Ann Smith", "ann@example.com")
        self.bob = self.add_member(self.club, "Bob Jones", "bob@example.com")
        self.cat = self.add_member(self.club, "Cat Lee", "cat@example.com")

    def test_inside_the_late_window_everyone_waiting_is_told_and_first_to_accept_wins(self):
        trip = self.add_trip(self.club, places=1)
        self.club.sign_up(self.ann, trip, {})
        self.club.sign_up(self.bob, trip, {})
        self.club.sign_up(self.cat, trip, {})
        self.set_now("2027-04-30T09:00:00Z")
        self.mail.clear()
        self.club.drop_out(self.ann, trip, {})
        self.assertEqual(self.club.get_trip(ORGANISER_ID, trip)["going"], [])
        self.assertEqual(len(self.mails(kind="open_place")), 2)
        self.assertEqual(self.club.accept(self.cat, trip), {"status": "going", "waiting": False})
        with self.assertRaises(ClubError) as refused:
            self.club.accept(self.bob, trip)
        self.assertEqual(refused.exception.status, 409)
        self.assertEqual(len(self.mails("bob@example.com", "place_gone")), 1)
        self.assertEqual(len(self.mails("cat@example.com", "place_gone")), 0)

    def test_accepting_a_repeat_by_the_winner_succeeds(self):
        trip = self.add_trip(self.club, places=1)
        self.club.sign_up(self.ann, trip, {})
        self.club.sign_up(self.bob, trip, {})
        self.set_now("2027-04-30T09:00:00Z")
        self.club.drop_out(self.ann, trip, {})
        self.club.accept(self.bob, trip)
        self.assertEqual(self.club.accept(self.bob, trip)["status"], "going")

    def test_empty_place_alert_goes_once_to_the_contacts(self):
        trip = self.add_trip(self.club, places=3)
        self.club.sign_up(self.ann, trip, {})
        self.set_now("2027-05-01T02:30:00Z")
        self.mail.clear()
        self.club.tick()
        self.club.tick()
        alerts = self.mails(kind="empty_place")
        self.assertEqual(len(alerts), 1)
        self.assertEqual(alerts[0]["to"], ORGANISER_EMAIL)
        self.assertEqual(alerts[0]["reply_to"], [ORGANISER_EMAIL])


    def test_offer_to_a_pair_goes_one_at_a_time_and_passes_on_when_unclaimed(self):
        dan = self.add_member(self.club, "Dan Hill", "dan@example.com")
        trip = self.add_trip(self.club, places=3)
        self.club.sign_up(self.ann, trip, {"guest_name": "Pat Doe"})
        self.club.sign_up(self.bob, trip, {})
        self.club.sign_up(self.cat, trip, {"guest_name": "Sam Roe"})
        self.club.sign_up(dan, trip, {"guest_name": "Eve Roe"})
        self.mail.clear()
        self.club.drop_out(self.bob, trip, {})
        self.assertEqual(len(self.mails(kind="offer")), 1)
        self.assertEqual(len(self.mails("cat@example.com", "offer")), 1)
        self.assertEqual(self.mails("dan@example.com", "offer"), [])
        self.assertTrue(self.club.get_trip(ORGANISER_ID, trip)["waiting"][0]["offered"])
        with self.assertRaises(ClubError):
            self.club.accept(dan, trip)
        self.set_now("2027-04-02T09:00:00Z")
        self.club.tick()
        self.assertEqual(len(self.mails("dan@example.com", "offer")), 1)
        self.club.accept(dan, trip)
        view = self.club.get_trip(ORGANISER_ID, trip)
        dan_row = next(p for p in view["going"] if p["member_id"] == dan)
        self.assertIsNone(dan_row["guest_name"])
        self.assertEqual(view["places_taken"], 3)


class ConfiguredLateWindowTests(ClubTestCase):
    def test_late_window_follows_the_config(self):
        club = self.make_club(config={"late_window_hours": 48})
        ann = self.add_member(club, "Ann Smith", "ann@example.com")
        bob = self.add_member(club, "Bob Jones", "bob@example.com")
        trip = self.add_trip(club, places=1)
        club.sign_up(ann, trip, {})
        club.sign_up(bob, trip, {})
        self.set_now("2027-04-29T20:00:00Z")
        self.mail.clear()
        club.drop_out(ann, trip, {})
        self.assertEqual(len(self.mails(kind="open_place")), 1)
        self.assertEqual(self.mails("bob@example.com", "going"), [])


class ReminderTests(ClubTestCase):
    def setUp(self):
        super().setUp()
        self.club = self.make_club()
        self.ann = self.add_member(self.club, "Ann Smith", "ann@example.com")
        self.bob = self.add_member(self.club, "Bob Jones", "bob@example.com")
        self.trip = self.add_trip(self.club, places=1)
        self.club.sign_up(self.ann, self.trip, {})
        self.club.sign_up(self.bob, self.trip, {})

    def test_one_reminder_two_days_before_at_nine_club_time_only_to_people_with_a_place(self):
        self.mail.clear()
        self.set_now("2027-04-29T07:59:00Z")
        self.club.tick()
        self.assertEqual(self.mails(kind="reminder"), [])
        self.set_now("2027-04-29T08:00:00Z")
        self.club.tick()
        self.club.tick()
        reminders = self.mails(kind="reminder")
        self.assertEqual([m["to"] for m in reminders], ["ann@example.com"])
        self.assertIn("drop out", reminders[0]["body"])
        self.assertEqual(reminders[0]["reply_to"], [ORGANISER_EMAIL])
        self.assertIn("09:00", reminders[0]["body"])

    def test_member_moving_up_after_reminder_time_gets_one_reminder(self):
        # After the reminder time (29 April, 09:00) but before the late window (30 April, 08:00).
        self.set_now("2027-04-29T10:00:00Z")
        self.club.tick()
        self.mail.clear()
        self.club.drop_out(self.ann, self.trip, {})
        self.assertEqual(len(self.mails("bob@example.com", "reminder")), 1)
        self.club.tick()
        self.assertEqual(len(self.mails("bob@example.com", "reminder")), 1)

    def test_restart_and_clock_jumps_do_not_send_reminders_twice(self):
        self.set_now("2027-04-29T10:00:00Z")
        self.club.tick()
        self.set_now("2027-04-29T08:30:00Z")
        self.club.tick()
        self.set_now("2027-04-29T11:00:00Z")
        self.club.tick()
        restarted = self.make_club()
        restarted._send = self.mail.append
        restarted.tick()
        self.assertEqual(len(self.mails("ann@example.com", "reminder")), 1)
        self.assertEqual(len(self.mails("bob@example.com", "reminder")), 0)


class MailTests(ClubTestCase):
    def test_mail_is_plain_text_with_reply_to_the_trip_contacts(self):
        club = self.make_club()
        ann = self.add_member(club, "Ann Smith", "ann@example.com")
        co = self.add_member(club, "Co Organiser", "co@example.com", organiser=True)
        trip = self.add_trip(club, places=1)
        club.update_trip(ORGANISER_ID, trip, {"contacts": [co]})
        self.mail.clear()
        club.sign_up(ann, trip, {})
        message = self.mails("ann@example.com", "going")[0]
        self.assertEqual(sorted(message.keys()), ["body", "kind", "reply_to", "subject", "to"])
        self.assertNotIn("<", message["body"])
        self.assertEqual(message["reply_to"], ["co@example.com"])

    def test_club_contact_is_the_reply_when_no_contact_is_left(self):
        club = self.make_club(config={"club_contact": "office@example.com"})
        ann = self.add_member(club, "Ann Smith", "ann@example.com")
        trip = self.add_trip(club, places=1)
        club.update_trip(ORGANISER_ID, trip, {"contacts": []})
        self.mail.clear()
        club.sign_up(ann, trip, {})
        self.assertEqual(self.mails("ann@example.com", "going")[0]["reply_to"], ["office@example.com"])

    def test_a_failing_sender_keeps_the_action_and_records_the_mail(self):
        club = self.make_club()
        ann = self.add_member(club, "Ann Smith", "ann@example.com")
        trip = self.add_trip(club, places=1)

        def broken(message):
            raise OSError("mail service is down")

        club._send = broken
        reply = club.sign_up(ann, trip, {})
        self.assertEqual(reply["status"], "going")
        failures = club.mail_failures(ORGANISER_ID)["failures"]
        self.assertEqual(len(failures), 1)
        self.assertEqual(failures[0]["message"]["kind"], "going")
        self.assertIn("mail service is down", failures[0]["error"])

    def test_a_failed_sign_in_mail_is_kept_without_its_live_link(self):
        club = self.make_club()
        self.add_member(club, "Ann Smith", "ann@example.com")

        def broken(message):
            raise OSError("mail service is down")

        club._send = broken
        club.request_login("ann@example.com")
        failures = club.mail_failures(ORGANISER_ID)["failures"]
        self.assertEqual(len(failures), 1)
        self.assertNotIn("token=", failures[0]["message"]["body"].replace("token=[removed]", ""))
        self.assertIn("token=[removed]", failures[0]["message"]["body"])

    def test_outbox_file_is_written_by_default(self):
        club = build_on(self.data_dir)
        club.request_login(ORGANISER_EMAIL)
        files = os.listdir(os.path.join(self.data_dir, "outbox"))
        self.assertEqual(len(files), 1)
        with open(os.path.join(self.data_dir, "outbox", files[0]), encoding="utf-8") as handle:
            message = json.load(handle)
        self.assertEqual(message["to"], ORGANISER_EMAIL)
        self.assertEqual(message["kind"], "login")
        self.assertIn("https://club.example/login?token=", message["body"])


class MailSenderSettingTests(ClubTestCase):
    def test_mail_sender_setting_receives_every_message_and_the_outbox_stays_empty(self):
        from tests import recording_sender
        recording_sender.SENT.clear()
        club = build_on(self.data_dir, mail_sender="tests.recording_sender")
        club.request_login(ORGANISER_EMAIL)
        self.assertEqual([m["kind"] for m in recording_sender.SENT], ["login"])
        self.assertFalse(os.path.exists(os.path.join(self.data_dir, "outbox")))


class GuestSettingTests(ClubTestCase):
    def test_guest_limit_of_zero_refuses_guests_and_nothing_else_changes(self):
        club = self.make_club(config={"guest_limit": 0})
        ann = self.add_member(club, "Ann Smith", "ann@example.com")
        trip = self.add_trip(club, places=2)
        with self.assertRaises(ClubError) as refused:
            club.sign_up(ann, trip, {"guest_name": "Pat Doe"})
        self.assertEqual(refused.exception.status, 400)
        self.assertEqual(club.sign_up(ann, trip, {}), {"status": "going", "waiting": False})


class RecordTests(ClubTestCase):
    def test_organisers_can_read_what_was_done_for_a_member(self):
        club = self.make_club()
        ann = self.add_member(club, "Ann Smith", "ann@example.com")
        trip = self.add_trip(club, places=1)
        club.sign_up(ORGANISER_ID, trip, {"member_id": ann})
        club.drop_out(ORGANISER_ID, trip, {"member_id": ann})
        entries = club.audit_log(ORGANISER_ID)["log"]
        actions = [(e["by"], e["action"], e["member"], e["trip_id"]) for e in entries]
        self.assertIn((ORGANISER_EMAIL, "signed_up", "ann@example.com", trip), actions)
        self.assertIn((ORGANISER_EMAIL, "dropped_out", "ann@example.com", trip), actions)
        self.assertTrue(all("at" in e for e in entries))
        self.assertIn("dropped", [m["kind"] for m in self.mail])

    def test_removing_a_member_frees_their_future_places_and_keeps_history(self):
        club = self.make_club()
        ann = self.add_member(club, "Ann Smith", "ann@example.com")
        bob = self.add_member(club, "Bob Jones", "bob@example.com")
        past = self.add_trip(club, title="Past", starts="2027-04-05T08:00:00Z", places=2)
        future = self.add_trip(club, title="Future", starts="2027-05-01T08:00:00Z", places=1)
        club.sign_up(ann, past, {})
        club.sign_up(ann, future, {})
        club.sign_up(bob, future, {})
        self.set_now("2027-04-10T08:00:00Z")
        self.mail.clear()
        club.remove_member(ORGANISER_ID, ann)
        view = club.get_trip(ORGANISER_ID, future)
        self.assertEqual([p["member_id"] for p in view["going"]], [bob])
        past_view = club.get_trip(ORGANISER_ID, past)
        self.assertEqual([p["member_id"] for p in past_view["going"]], [ann])
        self.assertEqual(self.mails("ann@example.com"), [])
        self.assertEqual(len(self.mails("bob@example.com", "going")), 1)


class ConcurrencyAndDurabilityTests(ClubTestCase):
    def test_twenty_people_at_once_for_one_place_get_one_place_and_keep_order(self):
        club = self.make_club()
        trip = self.add_trip(club, places=1)
        members = [self.add_member(club, f"Member {n:02d}", f"m{n:02d}@example.com") for n in range(20)]
        barrier = threading.Barrier(len(members))
        replies = {}

        def sign(member_id):
            barrier.wait()
            replies[member_id] = club.sign_up(member_id, trip, {})

        threads = [threading.Thread(target=sign, args=(m,)) for m in members]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        view = club.get_trip(ORGANISER_ID, trip)
        self.assertEqual(len(view["going"]), 1)
        waiting = [p["member_id"] for p in view["waiting"]]
        self.assertEqual(len(waiting), 19)
        positions = [p["position"] for p in view["waiting"]]
        self.assertEqual(positions, list(range(1, 20)))
        arrival = sorted(replies, key=lambda m: replies[m].get("position", 0))
        self.assertEqual(waiting, [m for m in arrival if m in waiting])

    def test_a_confirmed_sign_up_survives_a_restart_from_disk(self):
        club = self.make_club()
        ann = self.add_member(club, "Ann Smith", "ann@example.com")
        trip = self.add_trip(club, places=2)
        club.sign_up(ann, trip, {"guest_name": "Pat Doe"})
        restarted = build_on(self.data_dir)
        view = restarted.get_trip(ORGANISER_ID, trip)
        self.assertEqual(view["going"][0]["member_id"], ann)
        self.assertEqual(view["places_taken"], 2)


class ExportImportTests(ClubTestCase):
    def test_export_and_import_give_the_same_trips_members_places_and_order(self):
        club = self.make_club()
        ann = self.add_member(club, "Ann Smith", "ann@example.com")
        bob = self.add_member(club, "Bob Jones", "bob@example.com")
        cat = self.add_member(club, "Cat Lee", "cat@example.com")
        trip = self.add_trip(club, places=2)
        club.sign_up(ann, trip, {})
        club.sign_up(bob, trip, {"guest_name": "Pat Doe"})
        club.sign_up(cat, trip, {})
        export_path = os.path.join(self.data_dir, "export.json")
        with open(export_path, "w", encoding="utf-8") as handle:
            json.dump(club.export(ORGANISER_ID), handle)

        new_dir = os.path.join(self.data_dir, "new-server")
        os.makedirs(new_dir)
        imported = build_on(new_dir, organiser_email=None, import_file=export_path)
        self.assertEqual(imported.get_trip(ORGANISER_ID, trip), club.get_trip(ORGANISER_ID, trip))
        self.assertEqual(imported.list_members(ORGANISER_ID), club.list_members(ORGANISER_ID))
        self.assertEqual(imported.audit_log(ORGANISER_ID), club.audit_log(ORGANISER_ID))


class ConfigTests(ClubTestCase):
    def test_wrong_time_zone_refuses_to_start(self):
        self.write_config({"timezone": "Mars/Olympus"})
        with self.assertRaises(StartupError) as refused:
            load_config(self.data_dir)
        self.assertIn("Mars/Olympus", str(refused.exception))

    def test_unknown_setting_is_reported_not_silently_ignored(self):
        self.write_config({"club_name": "Hillwalkers", "mystery": 1})
        config, warnings = load_config(self.data_dir)
        self.assertEqual(config.club_name, "Hillwalkers")
        self.assertTrue(any("mystery" in w for w in warnings))

    def test_reminder_hour_outside_the_day_is_refused(self):
        self.write_config({"reminder_hour": 25})
        with self.assertRaises(StartupError):
            load_config(self.data_dir)
