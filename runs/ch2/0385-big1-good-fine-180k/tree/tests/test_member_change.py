"""Correcting a member's details: PATCH /members/{id}."""

import unittest

from support import BOSS, ClubTest


class ChangeMemberTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob = self.members("Ann Lee", "Bob Ray")

    def patch(self, member, body, who=1):
        return self.call("PATCH", f"/members/{member}", body, who=who)

    def test_changes_each_detail(self):
        reply = self.ok("PATCH", f"/members/{self.ann}", {"name": " Anna Lee ", "phone": "0711",
                                                           "email": " Anna@Example.org ",
                                                           "timezone": "Asia/Bishkek"})
        self.assertEqual(reply, {})
        me = self.ok("GET", "/me", who="anna@example.org")
        self.assertEqual((me["name"], me["phone"], me["email"], me["timezone"]),
                         ("Anna Lee", "0711", "Anna@Example.org", "Asia/Bishkek"))

    def test_only_given_values_change(self):
        self.ok("PATCH", f"/members/{self.ann}", {"phone": "0799"})
        me = self.ok("GET", "/me", who=self.ann)
        self.assertEqual((me["name"], me["phone"], me["email"]), ("Ann Lee", "0799", "ann@example.org"))

    def test_members_get_403_even_for_themselves(self):
        self.refused(403, "PATCH", f"/members/{self.ann}", {"phone": "1"}, who=self.ann)
        self.refused(403, "PATCH", f"/members/{self.bob}", {"phone": "1"}, who=self.ann)

    def test_unknown_or_removed_member_is_404(self):
        self.refused(404, "PATCH", "/members/99", {"phone": "1"})
        self.ok("DELETE", f"/members/{self.bob}")
        self.refused(404, "PATCH", f"/members/{self.bob}", {"phone": "1"})

    def test_values_are_checked_as_when_adding(self):
        url = f"/members/{self.ann}"
        self.refused(400, "PATCH", url, {"email": "nonsense"})
        self.refused(400, "PATCH", url, {"email": "  "})
        self.refused(400, "PATCH", url, {"email": 5})
        self.refused(400, "PATCH", url, {"name": "   "})
        self.refused(400, "PATCH", url, {"phone": 7})
        self.refused(400, "PATCH", url, {"timezone": "Mars/Base"})

    def test_a_refused_change_changes_nothing(self):
        self.refused(400, "PATCH", f"/members/{self.ann}", {"name": "New", "timezone": "Mars/Base"})
        self.refused(409, "PATCH", f"/members/{self.ann}", {"name": "New", "email": "bob@example.org"})
        me = self.ok("GET", "/me", who=self.ann)
        self.assertEqual((me["name"], me["timezone"]), ("Ann Lee", None))

    def test_address_used_by_another_is_409_ignoring_case_and_spaces(self):
        message = self.refused(409, "PATCH", f"/members/{self.ann}", {"email": " BOB@example.org "})
        self.assertTrue(message)
        self.refused(409, "PATCH", f"/members/{self.ann}", {"email": BOSS})

    def test_a_removed_members_address_is_free(self):
        self.ok("DELETE", f"/members/{self.bob}")
        self.ok("PATCH", f"/members/{self.ann}", {"email": "bob@example.org"})

    def test_may_keep_own_address_written_differently(self):
        self.ok("PATCH", f"/members/{self.ann}", {"email": " ANN@example.org "})
        self.assertEqual(self.ok("GET", "/me", who="ann@example.org")["email"], "ANN@example.org")

    def test_old_address_stops_working_and_bookings_stay(self):
        trip = self.trip()
        self.join(trip, self.ann)
        self.ok("PATCH", f"/members/{self.ann}", {"email": "new@example.org"})
        self.refused(401, "GET", "/me", who="ann@example.org")
        self.assertEqual(self.ok("GET", "/me", who="new@example.org")["id"], self.ann)
        self.assertEqual(self.standing(trip, "new@example.org"), {"status": "going"})

    def test_new_address_can_be_taken_by_a_later_member(self):
        self.ok("PATCH", f"/members/{self.ann}", {"email": "new@example.org"})
        self.ok("POST", "/members", {"email": "ann@example.org", "name": "Other"})

    def test_bunkmate_requests_follow_the_new_address(self):
        trip = self.trip()
        bob, cat = self.bob, self.member("Cat Poe")
        for who in (self.ann, self.bob, cat):
            self.join(trip, who)
        self.ok("POST", f"/trips/{trip}/bunkmates", {"with": ["ann@example.org"]}, who=cat)
        self.ok("POST", f"/trips/{trip}/bunkmates", {"with": ["cat@example.org"]}, who=self.ann)
        self.ok("PATCH", f"/members/{self.ann}", {"email": "new@example.org"})
        self.assertEqual(self.office.record.trips[trip].hut.requests[cat], ["new@example.org"])


class ChangeMemberLoginLinkTest(ClubTest):
    environ = {}

    def test_links_go_to_new_address_and_old_ones_stop(self):
        self.ok("POST", "/login/request", {"email": BOSS}, who=None)
        token = self.mails("login")[-1]["body"].split("token=")[1].split()[0]
        session = self.ok("POST", "/login", {"token": token}, who=None)["session"]
        auth = {"Authorization": f"Bearer {session}"}
        ann = self.ok("POST", "/members", {"email": "ann@example.org", "name": "Ann Lee"},
                      who=None, headers=auth)["id"]
        self.ok("POST", "/login/request", {"email": "ann@example.org"}, who=None)
        old_token = self.mails("login")[-1]["body"].split("token=")[1].split()[0]
        status, _ = self.call("PATCH", f"/members/{ann}", {"email": "new@example.org"}, who=None, headers=auth)
        self.assertEqual(status, 200)
        # a link mailed to the old address no longer works
        self.refused(401, "POST", "/login", {"token": old_token}, who=None)
        # the old address gets nothing; the new one does
        count = len(self.mails("login"))
        self.ok("POST", "/login/request", {"email": "ann@example.org"}, who=None)
        self.assertEqual(len(self.mails("login")), count)
        self.ok("POST", "/login/request", {"email": "new@example.org"}, who=None)
        mail = self.mails("login")[-1]
        self.assertEqual(mail["to"], "new@example.org")
        new_token = mail["body"].split("token=")[1].split()[0]
        self.assertEqual(self.ok("POST", "/login", {"token": new_token}, who=None)["member_id"], ann)


if __name__ == "__main__":
    unittest.main()
