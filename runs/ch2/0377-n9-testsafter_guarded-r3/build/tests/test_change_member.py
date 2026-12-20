"""Organisers correct a member's details with PATCH /members/{id}."""
import unittest

from helpers import ClubTest
from test_time_and_mail import failing


class ChangeMemberTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann = self.member("Ann Ash")

    def patch(self, who, body):
        return self.call("PATCH", f"/members/{who['id']}", self.boss, body)

    def details(self, who):
        listed = self.call("GET", "/members", self.boss)["members"]
        return next(m for m in listed if m["id"] == who["id"])

    def test_changes_only_what_is_given(self):
        self.patch(self.ann, {"phone": " 0999 "})
        self.patch(self.ann, {"name": "Anne Ash"})
        got = self.details(self.ann)
        self.assertEqual((got["name"], got["phone"], got["email"]),
                         ("Anne Ash", "0999", self.ann["email"]))
        self.patch(self.ann, {"phone": ""})
        self.assertEqual(self.details(self.ann)["phone"], "")

    def test_bad_values_change_nothing(self):
        before = self.details(self.ann)
        for body in ({"name": " "}, {"name": None}, {"email": "nobody"}, {"email": None},
                     {"phone": "1" * 51}, {"name": "New", "email": "bad"}):
            with self.subTest(body=body):
                self.refused("invalid_request", "PATCH", f"/members/{self.ann['id']}",
                             self.boss, body)
        self.assertEqual(self.details(self.ann), before)

    def test_another_members_address_is_refused(self):
        bob = self.member("Bob Birch")
        path = f"/members/{self.ann['id']}"
        body = {"email": " BOB@Example.org "}
        self.refused("email_taken", "PATCH", path, self.boss, body)
        self.call("DELETE", f"/members/{bob['id']}", self.boss)
        self.refused("email_taken", "PATCH", path, self.boss, body)
        self.assertEqual(self.details(self.ann)["email"], self.ann["email"])

    def test_own_address_written_differently_keeps_the_login(self):
        self.patch(self.ann, {"email": "Ann@Example.org"})
        self.assertEqual(self.details(self.ann)["email"], "Ann@Example.org")
        self.call("GET", "/trips", self.ann["session"])

    def test_missing_or_removed_member_is_not_found(self):
        self.refused("not_found", "PATCH", "/members/999", self.boss, {"name": "X"})
        self.call("DELETE", f"/members/{self.ann['id']}", self.boss)
        self.refused("not_found", "PATCH", f"/members/{self.ann['id']}", self.boss,
                     {"name": "X"})
        self.assertEqual(self.details(self.ann)["name"], "Ann Ash")

    def test_members_cannot_change_details(self):
        self.refused("not_allowed", "PATCH", f"/members/{self.ann['id']}",
                     self.ann["session"], {"phone": "1"})

    def test_new_address_replaces_the_old_for_logging_in(self):
        self.call("POST", "/login/request", body={"email": self.ann["email"]})
        token = self.mail("login", self.ann["email"])[-1]["body"].split("token=")[1].split()[0]
        trip = self.trip()
        self.signup(self.ann, trip)

        self.patch(self.ann, {"email": "new@example.org"})

        self.refused("invalid_link", "POST", "/login", body={"token": token})
        self.refused("not_logged_in", "GET", "/trips", self.ann["session"])
        sent = len(self.mail("login"))
        self.call("POST", "/login/request", body={"email": self.ann["email"]})
        self.assertEqual(len(self.mail("login")), sent)
        session = self.login("new@example.org")
        self.assertEqual(self.call("GET", f"/trips/{trip}", session)["me"], {"status": "going"})


class UnsentLoginMailTest(ClubTest):
    sender = "failing_sender"

    def test_unsent_login_link_is_not_retried_to_the_old_address(self):
        self.addCleanup(setattr, failing, "broken", False)
        ann = self.member("Ann Ash")
        failing.broken = True
        self.call("POST", "/login/request", body={"email": ann["email"]})
        sent = len(self.mail("login", ann["email"]))
        self.call("PATCH", f"/members/{ann['id']}", self.boss, {"email": "new@example.org"})

        failing.broken = False
        self.at("2027-05-01T12:10:00Z")
        self.tick()
        self.assertEqual(len(self.mail("login", ann["email"])), sent)


if __name__ == "__main__":
    unittest.main()
