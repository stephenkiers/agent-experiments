"""Ticket 11: correct a member's details."""

import unittest

from support import BOSS, ClubTest


class ChangeMemberTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob = self.members("Ann Lee", "Bob Ray")

    def patch(self, member, body, who=1):
        return self.call("PATCH", f"/members/{member}", body, who=who)

    def test_changes_each_detail(self):
        self.assertEqual(self.patch(self.ann, {"name": "Ann Smith", "phone": "07999", "timezone": "Asia/Bishkek"})[0], 200)
        mine = self.ok("GET", "/me", who="ann@example.org")
        self.assertEqual((mine["name"], mine["phone"], mine["timezone"]), ("Ann Smith", "07999", "Asia/Bishkek"))
        self.assertEqual(self.patch(self.ann, {"timezone": None, "phone": ""})[0], 200)
        mine = self.ok("GET", "/me", who="ann@example.org")
        self.assertEqual((mine["phone"], mine["timezone"]), ("", None))

    def test_members_may_not(self):
        self.assertEqual(self.patch(self.ann, {"name": "X"}, who=self.bob)[0], 403)
        self.assertEqual(self.patch(self.ann, {"name": "X"}, who=self.ann)[0], 403)

    def test_values_are_checked_and_nothing_changes_when_one_is_bad(self):
        for body in ({"name": ""}, {"name": "  "}, {"name": 5}, {"name": None}, {"email": "nobody"}, {"email": ""},
                     {"email": None}, {"email": 5}, {"phone": 5}, {"timezone": "Mars/Base"}, {"timezone": 5}):
            with self.subTest(body=body):
                got, reply = self.patch(self.ann, {"phone": "07000999", **body})
                self.assertEqual(got, 400, reply)
                self.assertTrue(reply["message"])
        mine = self.ok("GET", "/me", who="ann@example.org")
        self.assertEqual((mine["name"], mine["phone"]), ("Ann Lee", "0700"))

    def test_an_address_in_use_is_refused_but_ones_own_can_be_rewritten(self):
        got, reply = self.patch(self.ann, {"email": "  BOB@example.ORG "})
        self.assertEqual(got, 409)
        self.assertTrue(reply["message"])
        self.assertEqual(self.patch(self.ann, {"email": " Ann@Example.org "})[0], 200)
        self.assertEqual(self.ok("GET", "/me", who="ann@example.org")["email"], "Ann@Example.org")

    def test_unknown_or_removed_members_are_not_found(self):
        self.assertEqual(self.patch(99, {"name": "X"})[0], 404)
        self.ok("DELETE", f"/members/{self.bob}")
        self.assertEqual(self.patch(self.bob, {"name": "X"})[0], 404)

    def test_new_address_takes_mail_and_bookings_stay(self):
        walk = self.trip()
        self.join(walk, self.ann)
        self.patch(self.ann, {"email": "ann.new@example.org"})
        self.ok("POST", f"/trips/{walk}/cancel")
        self.assertEqual(self.mailed("cancelled"), ["ann.new"])
        self.assertEqual(self.ok("GET", f"/trips/{walk}", who="ann.new@example.org")["me"]["status"], "going")

    def test_an_old_address_can_be_taken_by_someone_else(self):
        self.patch(self.ann, {"email": "ann.new@example.org"})
        self.assertEqual(self.patch(self.bob, {"email": "ann@example.org"})[0], 200)


class ChangeMemberLoginTest(ClubTest):
    environ = {}

    def session(self, email):
        self.ok("POST", "/login/request", {"email": email}, who=None)
        token = self.mails("login")[-1]["body"].split("token=")[1].split()[0]
        return self.ok("POST", "/login", {"token": token}, who=None)["session"]

    def as_member(self, session, method, path, body=None):
        return self.call(method, path, body, who=None, headers={"Authorization": f"Bearer {session}"})

    def test_links_go_to_the_new_address_only(self):
        boss = self.session(BOSS)
        got, reply = self.as_member(boss, "POST", "/members",
                                    {"email": "ann@example.org", "name": "Ann Lee", "phone": "1"})
        ann = reply["id"]
        self.ok("POST", "/login/request", {"email": "ann@example.org"}, who=None)
        stale = self.mails("login")[-1]["body"].split("token=")[1].split()[0]
        self.assertEqual(self.as_member(boss, "PATCH", f"/members/{ann}", {"email": "new@example.org"})[0], 200)
        before = len(self.mails("login"))
        self.ok("POST", "/login/request", {"email": "ann@example.org"}, who=None)
        self.assertEqual(len(self.mails("login")), before)
        self.refused(401, "POST", "/login", {"token": stale}, who=None)
        self.ok("POST", "/login/request", {"email": "new@example.org"}, who=None)
        last = self.mails("login")[-1]
        self.assertEqual(last["to"], "new@example.org")
        token = last["body"].split("token=")[1].split()[0]
        self.assertEqual(self.ok("POST", "/login", {"token": token}, who=None)["member_id"], ann)


if __name__ == "__main__":
    unittest.main()
