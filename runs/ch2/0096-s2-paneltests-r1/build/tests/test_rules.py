"""Rules from ANSWERS.md that the worked examples do not reach."""

import os
import tempfile
import unittest
from unittest import mock

from club import wording
from tests.helpers import FRIDAY_1500, SATURDAY, Club, ClubTest, later


class Logins(ClubTest):
    def test_three_links_an_hour_and_the_same_reply_for_strangers(self):
        club = Club(self)
        ann = club.member("Ann Ash")  # uses the first link
        club.forget_mail()
        replies = [club.call("POST", "/login/request", {"email": " ANN@Club.Example "},
                             expect=200) for _ in range(4)]
        stranger = club.call("POST", "/login/request", {"email": "who@club.example"}, expect=200)
        self.assertEqual(replies + [stranger], [stranger] * 5)
        self.assertEqual([m["to"] for m in club.mails()], [ann.email] * 2)

    def test_links_and_sessions_expire(self):
        club = Club(self)
        ann = club.member("Ann Ash")
        token = club.token_for(ann.email)
        club.set_now(later("2027-01-20T12:00:00Z", days=7), wait=False)
        club.call("POST", "/login", {"token": token}, expect=401)
        club.set_now(later("2027-01-20T12:00:00Z", days=90), wait=False)
        ann.call("GET", "/trips", expect=401)

    def test_sign_out_everywhere(self):
        club = Club(self)
        ann = club.member("Ann Ash")
        phone = club.login(ann.email)
        ann.call("POST", "/logout/all", expect=200)
        phone.call("GET", "/trips", expect=401)


class Members(ClubTest):
    def test_duplicates_removal_and_coming_back(self):
        club = Club(self)
        ann = club.member("Ann Ash")
        new = {"email": "ANN@club.example", "name": "Ann Ash"}
        club.sam.call("POST", "/members", new, 409)
        club.sam.call("DELETE", f"/members/{ann.id}", expect=200)
        ann.call("GET", "/trips", expect=401)
        self.assertEqual(club.sam.call("POST", "/members", new, 201)["id"], ann.id)

    def test_last_organiser_stays_and_members_cannot_organise(self):
        club = Club(self)
        ann = club.member("Ann Ash")
        club.sam.call("DELETE", f"/members/{club.sam.id}", expect=409)
        club.sam.call("PATCH", f"/members/{club.sam.id}", {"organiser": False}, 409)
        trip = club.trip()
        ann.call("POST", f"/trips/{trip}/cancel", expect=403)
        ann.call("POST", f"/trips/{trip}/signup", {"member_id": club.sam.id}, 403)
        ann.call("GET", "/log", expect=403)


class Bookings(ClubTest):
    def test_members_see_short_names_only_when_they_have_a_place(self):
        club = Club(self)
        mary, bo, cy = club.members("Mary Olsen", "Bo Ek", "Cy Dee")
        trip = club.trip(places=3)
        mary.signup(trip, guest_name="Zed")
        self.assertNotIn("going", club.view(trip, cy))
        bo.signup(trip)
        self.assertEqual(club.view(trip, bo)["going"], ["Mary O.", "guest of Mary O."])

    def test_no_room_for_a_later_guest_leaves_the_booking_alone(self):
        club = Club(self)
        ann = club.member("Ann Ash")
        trip = club.trip(places=1)
        ann.signup(trip)
        ann.call("POST", f"/trips/{trip}/signup", {"guest_name": "Gus"}, 409)
        self.assertEqual(club.view(trip)["places_taken"], 1)
        ann.call("POST", f"/trips/{trip}/signup", {"guest_name": " "}, 400)

    def test_nothing_changes_once_started(self):
        club = Club(self)
        ann = club.member("Ann Ash")
        trip = club.trip(places=2)
        ann.signup(trip)
        club.set_now(SATURDAY)
        reply = ann.call("POST", f"/trips/{trip}/dropout", {}, 409)
        self.assertIn("started", reply["error"])
        club.sam.call("PATCH", f"/trips/{trip}", {"places": 3}, 409)
        self.assertEqual(club.going(trip), [ann.id])
        self.assertEqual(ann.call("GET", "/trips")["trips"], [])
        self.assertEqual(len(ann.call("GET", "/trips?past=true")["trips"]), 1)

    def test_a_held_place_ends_when_the_late_window_starts(self):
        club = Club(self)
        ann, tom = club.members("Ann Ash", "Tom Reed")
        trip = club.trip(places=1)
        ann.signup(trip)
        tom.signup(trip, guest_name="Gail")
        club.set_now("2027-02-05T06:00:00Z")
        ann.dropout(trip)
        self.assertEqual(club.view(trip, tom)["my_offer_until"], "2027-02-05T10:00:00Z")
        club.forget_mail()
        club.set_now(FRIDAY_1500)
        self.assertEqual([m["kind"] for m in tom.mails()], ["place_free"])

    def test_reminder_is_sent_once_even_after_a_restart(self):
        club = Club(self)
        ann = club.member("Ann Ash")
        trip = club.trip(places=2)
        ann.signup(trip)
        club.stop()
        club.set_now("2027-02-04T12:00:00Z", wait=False)
        club.start()
        club.set_now(FRIDAY_1500)
        club.stop()
        club.start()
        club.set_now(FRIDAY_1500)
        self.assertEqual(len(ann.mails("reminder")), 1)


class Wording(unittest.TestCase):
    def render(self, template):
        with tempfile.TemporaryDirectory() as folder, mock.patch.object(wording, "FOLDER", folder):
            if template is not None:
                with open(os.path.join(folder, "login.txt"), "w") as handle:
                    handle.write(template)
            return wording.render("login", name="Ann", link="LINK")

    GOOD = "Subject: Hi $name\n\nHere: $link\n"

    def test_the_secretarys_words_are_used(self):
        self.assertEqual(self.render(self.GOOD), ("Hi Ann", "Here: LINK\n"))

    def test_missing_or_broken_files_fall_back_to_the_standard_words(self):
        for broken in (None, "no subject", "Subject: x\n\n$lnik $link", "Subject: x\n\nno link"):
            with self.subTest(broken=broken), self.assertLogs("club", "WARNING"):
                subject, body = self.render(broken)
                self.assertEqual(subject, "Your login link")
                self.assertIn("LINK", body)
