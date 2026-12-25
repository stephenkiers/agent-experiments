"""Organisers correcting a member's name, phone, email address and time zone."""

import unittest

from support import BOSS, ClubTest


class ChangeMemberTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob = self.members("Ann Smith", "Bob Jones")

    def person(self, member_id):
        return next(m for m in self.ok("GET", "/export")["members"] if m["id"] == member_id)

    def change(self, member_id, **body):
        return self.ok("PATCH", f"/members/{member_id}", body)

    def test_organiser_changes_any_of_the_details(self):
        self.change(self.ann, name=" Ann Brown ", phone="0711", timezone="Asia/Bishkek")
        ann = self.person(self.ann)
        self.assertEqual((ann["name"], ann["phone"], ann["timezone"], ann["email"]),
                         ("Ann Brown", "0711", "Asia/Bishkek", "ann@example.org"))
        self.change(self.ann, timezone=None)
        self.assertIsNone(self.person(self.ann)["timezone"])

    def test_who_may_and_who_can_be_changed(self):
        self.refused(403, "PATCH", f"/members/{self.ann}", {"phone": "1"}, who=self.ann)
        self.refused(404, "PATCH", "/members/99", {"phone": "1"})
        self.ok("DELETE", f"/members/{self.ann}")
        self.refused(404, "PATCH", f"/members/{self.ann}", {"phone": "1"})

    def test_bad_values_change_nothing(self):
        before = self.person(self.ann)
        for bad in ({"name": " "}, {"name": None}, {"email": "nowhere"}, {"email": None},
                    {"phone": 7}, {"timezone": "Mars/Base"}):
            self.refused(400, "PATCH", f"/members/{self.ann}", {"phone": "1", **bad})
        self.refused(409, "PATCH", f"/members/{self.ann}", {"phone": "1", "email": " BOB@example.org "})
        self.assertEqual(self.person(self.ann), before)

    def test_own_address_written_differently(self):
        self.change(self.ann, email=" Ann@Example.org ")
        self.assertEqual(self.person(self.ann)["email"], "Ann@Example.org")

    def test_bookings_and_bunkmate_requests_stay(self):
        trip = self.trip()
        self.join(trip, self.ann)
        self.join(trip, self.bob)
        self.ok("POST", f"/trips/{trip}/bunkmates", {"with": ["ann@example.org"]}, who=self.bob)
        self.change(self.ann, email="new@example.org")
        self._emails[self.ann] = "new@example.org"
        self.assertEqual(self.standing(trip, self.ann)["status"], "going")
        requests = self.office.record.trips[trip].hut.requests
        self.assertEqual(requests[self.bob], ["new@example.org"])

    def test_first_organiser_does_not_come_back_at_the_old_address(self):
        self.change(1, email="chief@example.org")
        self._emails[1] = "chief@example.org"
        self.open()
        self.refused(401, "GET", "/trips", who=BOSS)
        self.assertEqual(len(self.ok("GET", "/export")["members"]), 3)
        self.assertEqual(self.office.post.reply_to(self.office.record, None), ["chief@example.org"])


class ChangedAddressLoginTest(ClubTest):
    environ = {}

    def ask(self, email):
        self.ok("POST", "/login/request", {"email": email}, who=None)

    def token(self):
        return self.mails("login")[-1]["body"].split("token=")[1].split()[0]

    def test_only_the_new_address_logs_in(self):
        self.ask(BOSS)
        old_link = self.token()
        session = self.ok("POST", "/login", {"token": old_link}, who=None)["session"]
        self.ok("PATCH", "/members/1", {"email": "chief@example.org"}, who=None,
                headers={"Authorization": f"Bearer {session}"})
        self.refused(401, "POST", "/login", {"token": old_link}, who=None)
        self.ask(BOSS)
        self.assertEqual(len(self.mails("login")), 1)
        self.ask("chief@example.org")
        self.assertEqual(self.mails("login")[-1]["to"], "chief@example.org")
        self.ok("POST", "/login", {"token": self.token()}, who=None)


if __name__ == "__main__":
    unittest.main()
