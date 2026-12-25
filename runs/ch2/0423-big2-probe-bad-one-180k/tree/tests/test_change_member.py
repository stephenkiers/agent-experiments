"""Correcting a member's details."""

import unittest

from support import BOSS, ClubTest


class ChangeMemberTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob = self.members("Ann Lee", "Bob Ray")

    def test_changes_each_field(self):
        self.ok("PATCH", f"/members/{self.ann}", {"name": " Anna Lee ", "phone": "0711", "timezone": "Asia/Bishkek"})
        mine = self.ok("GET", "/me", who=self.ann)
        self.assertEqual((mine["name"], mine["phone"], mine["timezone"]), ("Anna Lee", "0711", "Asia/Bishkek"))
        self.ok("PATCH", f"/members/{self.ann}", {"timezone": None, "phone": None})
        mine = self.ok("GET", "/me", who=self.ann)
        self.assertEqual((mine["phone"], mine["timezone"]), ("", None))

    def test_refusals(self):
        url = f"/members/{self.ann}"
        self.refused(403, "PATCH", url, {"name": "X"}, who=self.bob)
        self.refused(400, "PATCH", url, {"name": " "})
        self.refused(400, "PATCH", url, {"name": None})
        self.refused(400, "PATCH", url, {"email": "nope"})
        self.refused(400, "PATCH", url, {"timezone": "Mars/Base"})
        self.refused(400, "PATCH", url, {"phone": 5})
        self.refused(409, "PATCH", url, {"email": " BOB@example.ORG "})
        self.refused(404, "PATCH", "/members/99", {"name": "X"})
        self.ok("DELETE", f"/members/{self.bob}")
        self.refused(404, "PATCH", f"/members/{self.bob}", {"name": "X"})
        self.assertEqual(self.ok("GET", "/me", who=self.ann)["name"], "Ann Lee")

    def test_keep_own_address_written_differently(self):
        self.ok("PATCH", f"/members/{self.ann}", {"email": " ANN@example.org"})
        self.assertEqual(self.ok("GET", "/me", who=self.ann)["email"], "ANN@example.org")

    def test_bookings_stay(self):
        walk = self.trip()
        self.join(walk, self.ann)
        self.ok("PATCH", f"/members/{self.ann}", {"email": "anna@new.org"})
        self.assertEqual(self.ok("GET", f"/trips/{walk}", who="anna@new.org")["me"]["status"], "going")


class ChangeAddressLoginTest(ClubTest):
    environ = {}

    def token(self):
        return self.mails("login")[-1]["body"].split("token=")[1].split()[0]

    def test_links_go_to_the_new_address_only(self):
        self.ok("POST", "/login/request", {"email": BOSS}, who=None)
        boss = {"Authorization": "Bearer " + self.ok("POST", "/login", {"token": self.token()}, who=None)["session"]}
        ann = self.ok("POST", "/members", {"email": "ann@example.org", "name": "Ann Lee", "organiser": False},
                      headers=boss, who=None)["id"]
        self.ok("POST", "/login/request", {"email": "ann@example.org"}, who=None)
        pending = self.token()
        self.ok("PATCH", f"/members/{ann}", {"email": "anna@new.org"}, headers=boss, who=None)
        self.refused(401, "POST", "/login", {"token": pending}, who=None)
        before = len(self.mails("login"))
        self.ok("POST", "/login/request", {"email": "ann@example.org"}, who=None)
        self.assertEqual(len(self.mails("login")), before)
        self.ok("POST", "/login/request", {"email": "anna@new.org"}, who=None)
        self.assertEqual(self.mails("login")[-1]["to"], "anna@new.org")
        self.ok("POST", "/login", {"token": self.token()}, who=None)

    def test_the_boss_changing_address_is_not_recreated_on_restart(self):
        self.ok("POST", "/login/request", {"email": BOSS}, who=None)
        boss = {"Authorization": "Bearer " + self.ok("POST", "/login", {"token": self.token()}, who=None)["session"]}
        self.ok("PATCH", "/members/1", {"email": "boss@new.org"}, headers=boss, who=None)
        self.open()
        got = self.ok("GET", "/me", headers=boss, who=None)
        self.assertEqual(got["email"], "boss@new.org")
        self.refused(401, "POST", "/login", {"token": "x"}, who=None)
        self.ok("POST", "/login/request", {"email": BOSS}, who=None)
        self.assertEqual([m for m in self.mails("login") if m["to"] == BOSS][1:], [])


if __name__ == "__main__":
    unittest.main()
