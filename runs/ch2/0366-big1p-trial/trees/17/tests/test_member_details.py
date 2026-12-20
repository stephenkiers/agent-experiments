"""Organisers correct a member's details."""

import unittest

from support import BOSS, ClubTest


class CorrectDetailsTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob = self.members("Ann Lee", "Bob Ray")

    def change(self, member, **body):
        return self.ok("PATCH", f"/members/{member}", body)

    def saved(self, member):
        return self.office.record.members[member]

    def test_every_value_is_changed_and_kept(self):
        self.change(self.ann, name=" Ann Fox ", phone="0711", email="fox@example.org",
                    timezone="Europe/Paris")
        self.open()
        ann = self.saved(self.ann)
        self.assertEqual((ann.name, ann.phone, ann.email, ann.timezone),
                         ("Ann Fox", "0711", "fox@example.org", "Europe/Paris"))

    def test_who_may_and_whom(self):
        self.refused(403, "PATCH", f"/members/{self.bob}", {"name": "X"}, who=self.ann)
        self.refused(404, "PATCH", "/members/99", {"name": "X"})
        self.ok("DELETE", f"/members/{self.bob}")
        self.refused(404, "PATCH", f"/members/{self.bob}", {"name": "X"})

    def test_a_refusal_changes_nothing(self):
        path = f"/members/{self.ann}"
        self.refused(409, "PATCH", path, {"name": "New", "email": " BOB@example.org "})
        for body in ({"name": " "}, {"name": None}, {"email": "nope"}, {"phone": 7},
                     {"timezone": "Mars/Base"}):
            self.refused(400, "PATCH", path, {"phone": "1", **body})
        ann = self.saved(self.ann)
        self.assertEqual((ann.name, ann.phone, ann.email), ("Ann Lee", "0700", "ann@example.org"))

    def test_own_address_written_differently(self):
        self.change(self.ann, email=" Ann@Example.org ")
        self.assertEqual(self.saved(self.ann).email, "Ann@Example.org")

    def test_bookings_stay_and_mail_follows(self):
        trip = self.trip()
        self.join(trip, self.ann)
        self.change(self.ann, email="fox@example.org")
        self._emails[self.ann] = "fox@example.org"
        self.assertEqual(len(self.office.record.trips[trip].going), 1)
        self.refused(401, "GET", "/trips", who="ann@example.org")
        self.ok("GET", "/trips", who=self.ann)
        self.ok("PATCH", f"/trips/{trip}", {"title": "Other walk"})
        self.assertEqual(self.mails("changed")[-1]["to"], "fox@example.org")

    def test_bunkmates_still_match(self):
        trip = self.trip()
        for member, other in ((self.ann, "bob"), (self.bob, "ann")):
            self.ok("POST", f"/trips/{trip}/bunkmates", {"with": [f"{other}@example.org"]}, who=member)
        self.change(self.ann, email="fox@example.org")
        self._emails[self.ann] = "fox@example.org"
        self.join(trip, self.ann)
        self.join(trip, self.bob)
        self.ok("PUT", f"/trips/{trip}/rooms", {"rooms": [{"name": "A", "beds": 1},
                                                          {"name": "B", "beds": 2}]})
        assigned = self.office.record.trips[trip].hut.assigned
        self.assertEqual(assigned[self.ann], assigned[self.bob])

    def test_first_organisers_old_address_stays_gone(self):
        self.change(1, email="new@example.org")
        self.open()
        self.assertEqual(len(self.office.record.members), 3)
        self.refused(401, "GET", "/trips", who=BOSS)
        self.assertEqual(self.office.post.reply_to(self.office.record, None), ["new@example.org"])


class LinksAfterChangeTest(ClubTest):
    environ = {}

    def log_in(self, email):
        self.ok("POST", "/login/request", {"email": email}, who=None)
        token = self.mails("login")[-1]["body"].split("token=")[1].split()[0]
        session = self.ok("POST", "/login", {"token": token}, who=None)["session"]
        return token, {"Authorization": f"Bearer {session}"}

    def test_old_address_cannot_log_in(self):
        _, boss = self.log_in(BOSS)
        ann = self.ok("POST", "/members", {"email": "ann@example.org", "name": "Ann"},
                      who=None, headers=boss)["id"]
        token, theirs = self.log_in("ann@example.org")
        self.ok("PATCH", f"/members/{ann}", {"email": "fox@example.org"}, who=None, headers=boss)
        self.refused(401, "POST", "/login", {"token": token}, who=None)
        self.refused(401, "GET", "/trips", who=None, headers=theirs)
        sent = len(self.mails("login"))
        self.ok("POST", "/login/request", {"email": "ann@example.org"}, who=None)
        self.assertEqual(len(self.mails("login")), sent)
        self.log_in("fox@example.org")
        self.assertEqual(self.mails("login")[-1]["to"], "fox@example.org")


if __name__ == "__main__":
    unittest.main()
