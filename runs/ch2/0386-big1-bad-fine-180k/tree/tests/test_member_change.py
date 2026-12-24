"""PATCH /members/{id}: an organiser corrects a member's details."""

import unittest

from support import BOSS, ClubTest


class ChangeMemberTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann = self.member("Ann Lee", phone="111")
        self.bob = self.member("Bob Ray")

    def patch(self, who, body, member=None):
        return self.call("PATCH", f"/members/{member or self.ann}", body, who=who)

    def test_organiser_changes_details(self):
        status, reply = self.patch(1, {"name": " Ann Smith ", "phone": "222", "email": "new@example.org",
                                       "timezone": "Europe/London"})
        self.assertEqual(status, 200)
        self.assertEqual((reply["name"], reply["phone"], reply["email"], reply["timezone"]),
                         ("Ann Smith", "222", "new@example.org", "Europe/London"))

    def test_only_given_fields_change(self):
        self.ok("PATCH", f"/members/{self.ann}", {"phone": "999"})
        me = self.ok("GET", "/me", who=self.ann)
        self.assertEqual((me["name"], me["phone"], me["email"]), ("Ann Lee", "999", "ann@example.org"))

    def test_member_gets_403(self):
        self.refused(403, "PATCH", f"/members/{self.ann}", {"phone": "1"}, who=self.bob)
        self.refused(403, "PATCH", f"/members/{self.ann}", {"phone": "1"}, who=self.ann)

    def test_unknown_or_removed_is_404(self):
        self.refused(404, "PATCH", "/members/999", {"phone": "1"})
        self.ok("DELETE", f"/members/{self.bob}")
        self.refused(404, "PATCH", f"/members/{self.bob}", {"phone": "1"})

    def test_values_checked_as_when_added(self):
        for body in ({"email": "nope"}, {"email": ""}, {"name": "  "}, {"name": 5}, {"phone": 5},
                     {"timezone": "Mars/Base"}, {"email": None}):
            self.assertEqual(self.patch(1, body)[0], 400, body)
        self.assertEqual(self.ok("GET", "/me", who=self.ann)["name"], "Ann Lee")

    def test_refusal_changes_nothing(self):
        status, _ = self.patch(1, {"phone": "5", "email": "BOB@example.org "})
        self.assertEqual(status, 409)
        self.assertEqual(self.ok("GET", "/me", who=self.ann)["phone"], "111")

    def test_taken_address_is_409_ignoring_case_and_spaces(self):
        status, reply = self.patch(1, {"email": "  BOB@Example.org "})
        self.assertEqual(status, 409)
        self.assertTrue(reply["message"])

    def test_may_keep_own_address_written_differently(self):
        status, reply = self.patch(1, {"email": " Ann@EXAMPLE.org "})
        self.assertEqual(status, 200)
        self.assertEqual(reply["email"], "Ann@EXAMPLE.org")

    def test_address_of_removed_member_is_free(self):
        self.ok("DELETE", f"/members/{self.bob}")
        self.assertEqual(self.patch(1, {"email": "bob@example.org"})[0], 200)

    def test_bookings_stay(self):
        trip = self.trip()
        self.join(trip, self.ann)
        before = self.standing(trip, self.ann)
        self.patch(1, {"email": "new@example.org"})
        me = self.ok("GET", f"/trips/{trip}", who="new@example.org")["me"]
        self.assertEqual(me, before)
        self.assertEqual(len(self.ok("GET", f"/trips/{trip}")["going"]), 1)


class ChangeAddressLoginTest(ClubTest):
    environ = {}

    def setUp(self):
        super().setUp()
        session = self.login(BOSS)
        self.headers = {"Authorization": f"Bearer {session}"}
        self.ann = self.ok("POST", "/members", {"email": "ann@example.org", "name": "Ann"},
                           who=None, headers=self.headers)["id"]

    def ask(self, email):
        self.ok("POST", "/login/request", {"email": email}, who=None)

    def token(self):
        return self.mails("login")[-1]["body"].split("token=")[1].split()[0]

    def login(self, email):
        self.ask(email)
        return self.ok("POST", "/login", {"token": self.token()}, who=None)["session"]

    def test_links_go_to_new_address_only(self):
        self.ok("PATCH", f"/members/{self.ann}", {"email": "ann2@example.org"}, who=None, headers=self.headers)
        before = len(self.mails("login"))
        self.ask("ann@example.org")
        self.assertEqual(len(self.mails("login")), before)
        self.ask("ANN2@example.org")
        self.assertEqual(self.mails("login")[-1]["to"], "ann2@example.org")
        self.ok("POST", "/login", {"token": self.token()}, who=None)

    def test_link_sent_to_old_address_stops_working(self):
        self.ask("ann@example.org")
        old_token = self.token()
        self.ok("PATCH", f"/members/{self.ann}", {"email": "ann2@example.org"}, who=None, headers=self.headers)
        self.refused(401, "POST", "/login", {"token": old_token}, who=None)


class ChangeAddressHeaderTest(ClubTest):
    def test_old_header_address_stops_working(self):
        ann = self.member("Ann")
        self.ok("PATCH", f"/members/{ann}", {"email": "ann2@example.org"})
        self.refused(401, "GET", "/me", who="ann@example.org")
        self.assertEqual(self.ok("GET", "/me", who="ann2@example.org")["id"], ann)


if __name__ == "__main__":
    unittest.main()
