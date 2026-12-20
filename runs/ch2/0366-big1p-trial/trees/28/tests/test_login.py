"""Emailed login links, sessions and the trusted-header alternative."""

import json
import unittest

from support import BOSS, ClubTest


class LinkLoginTest(ClubTest):
    environ = {}

    def ask(self, email=BOSS):
        return self.ok("POST", "/login/request", {"email": email}, who=None)

    def token(self):
        return self.mails("login")[-1]["body"].split("token=")[1].split()[0]

    def log_in(self):
        self.ask()
        return self.ok("POST", "/login", {"token": self.token()}, who=None)

    def get_trips(self, session):
        return self.call("GET", "/trips", who=None, headers={"Authorization": f"Bearer {session}"})[0]

    def test_link_gives_a_session_and_can_be_reused(self):
        first = self.log_in()
        self.assertEqual((first["member_id"], first["organiser"]), (1, True))
        self.assertEqual(self.get_trips(first["session"]), 200)
        self.ok("POST", "/login", {"token": self.token()}, who=None)

    def test_no_session_or_header_alone_is_not_enough(self):
        self.refused(401, "GET", "/trips", who=None)
        self.refused(401, "GET", "/trips", who=BOSS)
        self.assertEqual(self.get_trips("made-up"), 401)

    def test_unknown_address_gets_the_same_reply_and_no_mail(self):
        self.assertEqual(self.ask("stranger@example.org"), self.ask())
        self.assertEqual([m["to"] for m in self.mails("login")], [BOSS])
        self.assertEqual(len(self.office.record.members), 1)

    def test_three_links_an_hour(self):
        for _ in range(5):
            self.ask(" Boss@Example.org ")
        self.assertEqual(len(self.mails("login")), 3)
        self.set_time("2027-04-01T13:00:01Z")
        self.ask()
        self.assertEqual(len(self.mails("login")), 4)

    def test_link_lasts_seven_days(self):
        self.ask()
        self.set_time("2027-04-08T11:59:59Z")
        self.ok("POST", "/login", {"token": self.token()}, who=None)
        self.set_time("2027-04-08T12:00:00Z")
        self.refused(401, "POST", "/login", {"token": self.token()}, who=None)

    def test_session_lasts_ninety_days(self):
        session = self.log_in()["session"]
        self.set_time("2027-06-30T11:59:59Z")
        self.assertEqual(self.get_trips(session), 200)
        self.set_time("2027-06-30T12:00:00Z")
        self.assertEqual(self.get_trips(session), 401)

    def test_sessions_survive_a_restart(self):
        session = self.log_in()["session"]
        self.open()
        self.assertEqual(self.get_trips(session), 200)

    def test_removed_member_cannot_use_link_or_session(self):
        session = self.log_in()["session"]
        headers = {"Authorization": f"Bearer {session}"}
        other = self.ok("POST", "/members", {"email": "ann@example.org", "name": "Ann"},
                        who=None, headers=headers)["id"]
        self.ask("ann@example.org")
        token = self.token()
        theirs = self.ok("POST", "/login", {"token": token}, who=None)["session"]
        self.ok("DELETE", f"/members/{other}", who=None, headers=headers)
        self.refused(401, "POST", "/login", {"token": token}, who=None)
        self.assertEqual(self.get_trips(theirs), 401)

    def test_missing_values(self):
        self.refused(400, "POST", "/login/request", {"email": " "}, who=None)
        self.refused(400, "POST", "/login/request", {}, who=None)
        self.refused(401, "POST", "/login", {"token": "nope"}, who=None)


class HeaderLoginTest(ClubTest):
    def test_header_names_the_member(self):
        self.ok("GET", "/trips", who=" BOSS@example.org")
        self.refused(401, "GET", "/trips", who="stranger@example.org")
        self.refused(401, "GET", "/trips", who=None)

    def test_links_are_not_used(self):
        self.refused(400, "POST", "/login/request", {"email": BOSS}, who=None)
        self.refused(400, "POST", "/login", {"token": "x"}, who=None)


if __name__ == "__main__":
    unittest.main()
