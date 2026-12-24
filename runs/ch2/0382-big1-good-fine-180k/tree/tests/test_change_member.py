"""Correcting a member's details with PATCH /members/{id}."""

import unittest

from support import BOSS, ClubTest


class ChangeMemberTest(ClubTest):
    def test_changes_details(self):
        ann = self.member("Ann Lee")
        self.ok("PATCH", f"/members/{ann}", {"name": "Anne Lee", "phone": "0711", "timezone": "Asia/Bishkek"})
        member = [m for m in self.office.record.members.values() if m.id == ann][0]
        self.assertEqual((member.name, member.phone, member.timezone), ("Anne Lee", "0711", "Asia/Bishkek"))

    def test_partial_change_keeps_the_rest(self):
        ann = self.member("Ann Lee", phone="0700")
        self.ok("PATCH", f"/members/{ann}", {"phone": "0722"})
        member = self.office.record.members[ann]
        self.assertEqual((member.name, member.phone, member.email), ("Ann Lee", "0722", "ann@example.org"))

    def test_members_get_403(self):
        ann, bob = self.members("Ann Lee", "Bob Ray")
        self.refused(403, "PATCH", f"/members/{bob}", {"phone": "1"}, who=ann)

    def test_values_are_checked_and_nothing_changes(self):
        ann = self.member("Ann Lee")
        self.refused(400, "PATCH", f"/members/{ann}", {"phone": "1", "email": "nonsense"})
        self.refused(400, "PATCH", f"/members/{ann}", {"name": "  "})
        self.refused(400, "PATCH", f"/members/{ann}", {"email": None})
        self.refused(400, "PATCH", f"/members/{ann}", {"phone": 5})
        self.refused(400, "PATCH", f"/members/{ann}", {"timezone": "Nowhere/Land"})
        self.assertEqual(self.office.record.members[ann].phone, "0700")

    def test_email_taken_is_409_ignoring_case_and_spaces(self):
        ann, bob = self.members("Ann Lee", "Bob Ray")
        message = self.refused(409, "PATCH", f"/members/{bob}", {"email": "  ANN@Example.org "})
        self.assertTrue(message)
        self.assertEqual(self.office.record.members[bob].email, "bob@example.org")

    def test_may_keep_own_address_written_differently(self):
        ann = self.member("Ann Lee")
        self.ok("PATCH", f"/members/{ann}", {"email": " Ann@EXAMPLE.org "})
        self.assertEqual(self.office.record.members[ann].email, "Ann@EXAMPLE.org")

    def test_unknown_or_removed_member_is_404(self):
        ann = self.member("Ann Lee")
        self.refused(404, "PATCH", "/members/99", {"phone": "1"})
        self.ok("DELETE", f"/members/{ann}")
        self.refused(404, "PATCH", f"/members/{ann}", {"phone": "1"})

    def test_bookings_stay(self):
        ann = self.member("Ann Lee")
        trip = self.trip()
        self.join(trip, ann)
        before = self.standing(trip, ann)
        self.ok("PATCH", f"/members/{ann}", {"email": "new@example.org"})
        self._emails[ann] = "new@example.org"
        self.assertEqual(self.standing(trip, ann), before)


class ChangeAddressLoginTest(ClubTest):
    environ = {}

    def token(self):
        return self.mails("login")[-1]["body"].split("token=")[1].split()[0]

    def test_links_go_to_new_address_only(self):
        # the organiser logs in by link, then changes someone's address
        self.ok("POST", "/login/request", {"email": BOSS}, who=None)
        session = self.ok("POST", "/login", {"token": self.token()}, who=None)["session"]
        auth = {"Authorization": f"Bearer {session}"}
        ann = self.ok("POST", "/members", {"email": "ann@example.org", "name": "Ann", "organiser": False},
                      who=None, headers=auth)["id"]
        self.ok("POST", "/login/request", {"email": "ann@example.org"}, who=None)
        old_token = self.token()
        self.ok("PATCH", f"/members/{ann}", {"email": "ann@new.example.org"}, who=None, headers=auth)
        before = len(self.mails("login"))
        self.ok("POST", "/login/request", {"email": "ann@example.org"}, who=None)
        self.assertEqual(len(self.mails("login")), before)
        self.ok("POST", "/login/request", {"email": "ann@new.example.org"}, who=None)
        self.assertEqual(self.mails("login")[-1]["to"], "ann@new.example.org")
        self.refused(401, "POST", "/login", {"token": old_token}, who=None)
        self.ok("POST", "/login", {"token": self.token()}, who=None)

    def test_organiser_changing_own_address_survives_restart(self):
        self.ok("POST", "/login/request", {"email": BOSS}, who=None)
        session = self.ok("POST", "/login", {"token": self.token()}, who=None)["session"]
        auth = {"Authorization": f"Bearer {session}"}
        self.ok("PATCH", "/members/1", {"email": "boss@new.example.org"}, who=None, headers=auth)
        self.open()
        before = len(self.mails("login"))
        self.ok("POST", "/login/request", {"email": BOSS}, who=None)
        self.assertEqual(len(self.mails("login")), before)


class ChangeAddressHeaderLoginTest(ClubTest):
    def test_old_header_address_stops_working(self):
        ann = self.member("Ann Lee")
        self.ok("PATCH", f"/members/{ann}", {"email": "ann@new.example.org"})
        self.refused(401, "GET", "/me", who="ann@example.org")
        self.assertTrue(self.ok("GET", "/me", who="ann@new.example.org"))


if __name__ == "__main__":
    unittest.main()
