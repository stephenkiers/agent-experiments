"""Logging in, privacy, permissions and removing members."""

from __future__ import annotations

import json

from support import BOSS, ServiceCase


class LoginTest(ServiceCase):
    def test_links_are_limited_per_address(self) -> None:
        for _ in range(5):
            reply = self.call("POST", "/login/request", {"email": " Boss@Example.org"})
            self.assertEqual(reply[0], 200)
        self.assertEqual(len(self.mail("login", BOSS)), 3)  # one of them from setUp

    def test_strangers_get_the_same_reply_and_no_mail(self) -> None:
        before = len(self.mail())
        self.assertEqual(self.call("POST", "/login/request", {"email": "who@example.org"})[0], 200)
        self.assertEqual(len(self.mail()), before)


class PrivacyTest(ServiceCase):
    def test_only_those_with_a_place_see_short_names(self) -> None:
        ann, bob = self.member("ann"), self.member("bob")
        trip = self.trip(places=5)
        self.signup(trip, ann.session)
        self.assertNotIn("going", self.view(trip, bob.session))
        self.signup(trip, bob.session)
        seen = self.view(trip, bob.session)
        self.assertEqual(seen["going"], [{"name": "Ann O.", "guest": False}])
        self.assertNotIn("0700", json.dumps(seen))

    def test_members_cannot_act_for_others_or_read_the_log(self) -> None:
        ann, bob = self.member("ann"), self.member("bob")
        trip = self.trip()
        self.signup(trip, ann.session)
        self.assertEqual(self.drop(trip, bob.session, member_id=ann.id)[0], 403)
        self.assertEqual(self.call("GET", "/log", session=ann.session)[0], 403)


class HistoryTest(ServiceCase):
    def test_acting_for_someone_is_recorded(self) -> None:
        ann = self.member("ann")
        trip = self.trip()
        self.signup(trip, ann.session)
        self.assertEqual(self.drop(trip, self.boss, member_id=ann.id)[0], 200)
        entries = self.call("GET", "/log", session=self.boss)[1]["entries"]
        self.assertEqual((entries[-1]["action"], entries[-1]["member_id"]), ("dropped out", ann.id))

    def test_log_is_read_in_pages(self) -> None:
        self.trip()
        self.trip()
        newest = self.call("GET", "/log?limit=1", session=self.boss)[1]
        older = self.call("GET", f"/log?limit=1&before={newest['next_before']}", session=self.boss)[1]
        self.assertLess(older["entries"][0]["id"], newest["entries"][0]["id"])


class RemovalTest(ServiceCase):
    def test_removed_member_is_logged_out_not_emailed_and_their_place_passed_on(self) -> None:
        ann, bob = self.member("ann"), self.member("bob")
        trip = self.trip()
        self.signup(trip, ann.session)
        self.signup(trip, bob.session)
        before = len(self.mail(to=ann.email))
        self.assertEqual(self.call("DELETE", f"/members/{ann.id}", session=self.boss)[0], 200)
        self.assertEqual(len(self.mail(to=ann.email)), before)
        self.assertEqual(self.call("GET", "/trips", session=ann.session)[0], 401)
        self.assertEqual(self.view(trip, bob.session)["your_status"], "going")

    def test_last_organiser_cannot_be_removed(self) -> None:
        self.assertEqual(self.call("DELETE", "/members/1", session=self.boss)[0], 409)
