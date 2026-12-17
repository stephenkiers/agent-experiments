"""Tests for logging in, sessions, members and the action log.

Run from the repository root:  python3 -m unittest discover -s tests -t .
"""

import re

from tests.helpers import AppTestCase

BOSS = "boss@example.com"


class LoginHelpers(AppTestCase):
    def setUp(self):
        super().setUp()
        self.set_now("2027-05-01T08:00:00Z")

    def login_mails(self, to=None):
        return [m for m in self.outbox() if m["kind"] == "login" and (to is None or m["to"] == to)]

    def token_from(self, mail):
        found = re.search(r"https://club\.example/login\?token=([A-Za-z0-9_\-]+)", mail["body"])
        self.assertIsNotNone(found, mail["body"])
        return found.group(1)

    def log_in(self, app, email):
        """Ask for a link, use it, and return the bearer headers."""
        before = len(self.login_mails(email))
        self.assertEqual(self.call(app, "POST", "/login/request", {"email": email}), (200, {}))
        mails = self.login_mails(email)
        self.assertEqual(len(mails), before + 1)
        status, body = self.call(app, "POST", "/login", {"token": self.token_from(mails[-1])})
        self.assertEqual(status, 200, body)
        return {"Authorization": f"Bearer {body['session']}"}

    def add(self, app, headers, email, name="Mary Oliver", organiser=False, phone="0123"):
        status, body = self.call(app, "POST", "/members", {"email": email, "name": name,
                                                           "phone": phone, "organiser": organiser},
                                 headers=headers)
        self.assertEqual(status, 201, body)
        return body["id"]


class LoginTests(LoginHelpers):
    def test_organiser_from_environment_can_log_in(self):
        app = self.make_app()
        self.call(app, "POST", "/login/request", {"email": " Boss@Example.com "})
        status, body = self.call(app, "POST", "/login", {"token": self.token_from(self.login_mails()[0])})
        self.assertEqual(status, 200)
        self.assertEqual((body["member_id"], body["organiser"]), (1, True))
        self.assertIsInstance(body["session"], str)

    def test_same_reply_for_anyone_and_no_mail_for_strangers(self):
        app = self.make_app()
        boss = self.log_in(app, BOSS)
        gone = self.add(app, boss, "gone@example.com")
        self.call(app, "DELETE", f"/members/{gone}", headers=boss)
        for address in ("stranger@example.com", "gone@example.com", "not an address"):
            self.assertEqual(self.call(app, "POST", "/login/request", {"email": address}), (200, {}))
        self.assertEqual(len(self.login_mails()), 1)  # only the boss's
        self.assertEqual(self.call(app, "POST", "/login/request", {})[1]["error"], "invalid_input")

    def test_links_are_reusable_for_seven_days_and_older_ones_keep_working(self):
        app = self.make_app()
        self.call(app, "POST", "/login/request", {"email": BOSS})
        self.set_now("2027-05-03T08:00:00Z")
        self.call(app, "POST", "/login/request", {"email": BOSS})
        first, second = (self.token_from(m) for m in self.login_mails())
        for token in (first, first, second):
            self.assertEqual(self.call(app, "POST", "/login", {"token": token})[0], 200)
        self.set_now("2027-05-08T08:00:00Z")  # first is exactly 7 days old
        status, body = self.call(app, "POST", "/login", {"token": first})
        self.assertEqual((status, body["error"]), (401, "invalid_token"))
        self.assertEqual(self.call(app, "POST", "/login", {"token": second})[0], 200)
        self.assertEqual(self.call(app, "POST", "/login", {"token": "made-up"})[0], 401)

    def test_link_lifetime_follows_config(self):
        app = self.make_app(config={"login_link_days": 1})
        self.call(app, "POST", "/login/request", {"email": BOSS})
        self.set_now("2027-05-02T08:00:01Z")
        self.assertEqual(self.call(app, "POST", "/login", {"token": self.token_from(self.login_mails()[0])})[0], 401)

    def test_throttle_counts_every_address_and_resets_after_an_hour(self):
        app = self.make_app()
        for _ in range(5):
            self.assertEqual(self.call(app, "POST", "/login/request", {"email": BOSS}), (200, {}))
        self.assertEqual(len(self.login_mails()), 3)
        self.set_now("2027-05-01T09:00:01Z")
        self.call(app, "POST", "/login/request", {"email": "BOSS@example.com"})
        self.assertEqual(len(self.login_mails()), 4)
        with app.store.read() as state:
            self.assertNotIn(BOSS, str(state["login_requests"]))  # only hashes are kept

    def test_sessions_last_session_days(self):
        app = self.make_app(config={"session_days": 2})
        headers = self.log_in(app, BOSS)
        self.set_now("2027-05-03T07:59:59Z")
        self.assertEqual(self.call(app, "GET", "/members/me", headers=headers)[0], 200)
        self.set_now("2027-05-03T08:00:00Z")
        self.assertEqual(self.call(app, "GET", "/members/me", headers=headers)[1]["error"], "invalid_token")

    def test_logout_and_logout_everywhere(self):
        app = self.make_app()
        one, two, three = (self.log_in(app, BOSS) for _ in range(3))
        self.assertEqual(self.call(app, "POST", "/logout", headers=one), (200, {}))
        self.assertEqual(self.call(app, "GET", "/members/me", headers=one)[0], 401)
        self.assertEqual(self.call(app, "GET", "/members/me", headers=two)[0], 200)
        self.assertEqual(self.call(app, "POST", "/logout/all", headers=two), (200, {}))
        self.assertEqual(self.call(app, "GET", "/members/me", headers=three)[0], 401)
        # Old links die too, which is what you want after losing a phone.
        token = self.token_from(self.login_mails()[0])
        self.assertEqual(self.call(app, "POST", "/login", {"token": token})[0], 401)

    def test_header_mode_sends_no_links(self):
        app = self.make_app(AUTH="header")
        self.assertEqual(self.call(app, "POST", "/login/request", {"email": BOSS})[0], 404)
        self.assertEqual(self.call(app, "POST", "/login", {"token": "x"})[0], 404)
        boss = {"X-Member-Email": BOSS}
        member_id = self.add(app, boss, "Mary@Example.com")
        mary = {"X-Member-Email": "mary@example.com"}
        self.assertEqual(self.call(app, "GET", "/members/me", headers=mary)[1]["id"], member_id)
        self.assertEqual(self.call(app, "GET", "/members", headers=mary)[1]["error"], "not_allowed")
        self.assertEqual(self.call(app, "POST", "/logout", headers=mary), (200, {}))
        self.call(app, "DELETE", f"/members/{member_id}", headers=boss)
        self.assertEqual(self.call(app, "GET", "/members/me", headers=mary)[0], 401)
        log = self.call(app, "GET", "/log", headers=boss)[1]["log"]
        self.assertEqual([(e["by"], e["action"]) for e in log][-1], (BOSS, "member_switched_off"))
        self.assertEqual(self.outbox(), [])


class MemberTests(LoginHelpers):
    def setUp(self):
        super().setUp()
        self.app = self.make_app()
        self.boss = self.log_in(self.app, BOSS)

    def members(self):
        return {m["id"]: m for m in self.call(self.app, "GET", "/members", headers=self.boss)[1]["members"]}

    def test_add_and_list(self):
        mary = self.add(self.app, self.boss, " Mary@Example.COM ", phone="")
        self.assertEqual(self.members()[mary], {"id": mary, "name": "Mary Oliver", "email": "mary@example.com",
                                                "phone": "", "organiser": False, "active": True})
        headers = self.log_in(self.app, "mary@example.com")
        self.assertEqual(self.call(self.app, "GET", "/members/me", headers=headers)[1],
                         {"id": mary, "name": "Mary Oliver", "email": "mary@example.com",
                          "phone": "", "organiser": False})
        self.assertEqual(self.call(self.app, "GET", "/members", headers=headers)[0], 403)
        self.assertEqual(self.call(self.app, "POST", "/members", {"email": "x@example.com", "name": "X"},
                                   headers=headers)[0], 403)

    def test_name_and_email_are_required_and_emails_unique(self):
        for body in ({"name": "No Email"}, {"email": "a@example.com"}, {"email": "a@example.com", "name": " "},
                     {"email": "nope", "name": "A"}, {"email": "a@example.com", "name": "A", "colour": "red"}):
            status, reply = self.call(self.app, "POST", "/members", body, headers=self.boss)
            self.assertEqual((status, reply["error"]), (400, "invalid_input"), body)
        self.add(self.app, self.boss, "mary@example.com")
        status, reply = self.call(self.app, "POST", "/members", {"email": " MARY@example.com", "name": "M"},
                                  headers=self.boss)
        self.assertEqual((status, reply["error"]), (409, "email_taken"))

    def test_members_edit_own_name_and_phone_only(self):
        mary = self.add(self.app, self.boss, "mary@example.com")
        headers = self.log_in(self.app, "mary@example.com")
        self.assertEqual(self.call(self.app, "PATCH", "/members/me", {"name": "Mary O'Brien", "phone": ""},
                                   headers=headers), (200, {}))
        self.assertEqual(self.members()[mary]["name"], "Mary O'Brien")
        for body in ({"email": "new@example.com"}, {"organiser": True}, {"name": ""}):
            self.assertEqual(self.call(self.app, "PATCH", "/members/me", body, headers=headers)[0], 400)

    def test_organiser_edits_promotes_and_demotes(self):
        mary = self.add(self.app, self.boss, "mary@example.com")
        self.add(self.app, self.boss, "john@example.com")
        mary_headers = self.log_in(self.app, "mary@example.com")
        status, reply = self.call(self.app, "PATCH", f"/members/{mary}", {"email": "JOHN@example.com"},
                                  headers=self.boss)
        self.assertEqual((status, reply["error"]), (409, "email_taken"))
        self.assertEqual(self.call(self.app, "PATCH", f"/members/{mary}",
                                   {"email": "Mary2@example.com", "organiser": True, "phone": "999"},
                                   headers=self.boss), (200, {}))
        self.assertEqual(self.members()[mary]["email"], "mary2@example.com")
        self.assertTrue(self.members()[mary]["organiser"])
        # Her session survives; links sent to the old address do not.
        self.assertEqual(self.call(self.app, "GET", "/members", headers=mary_headers)[0], 200)
        old_link = self.token_from(self.login_mails("mary@example.com")[0])
        self.assertEqual(self.call(self.app, "POST", "/login", {"token": old_link})[0], 401)
        # Now there are two organisers, the first one can be demoted.
        self.assertEqual(self.call(self.app, "PATCH", "/members/1", {"organiser": False},
                                   headers=mary_headers), (200, {}))
        self.assertEqual(self.call(self.app, "GET", "/members", headers=self.boss)[0], 403)
        self.assertEqual(self.call(self.app, "PATCH", "/members/999", {"name": "X"}, headers=mary_headers)[0], 404)

    def test_last_organiser_is_guarded(self):
        for method, path, body in (("PATCH", "/members/1", {"organiser": False}),
                                   ("DELETE", "/members/1", None),
                                   ("POST", "/members/1/erase", None)):
            status, reply = self.call(self.app, method, path, body, headers=self.boss)
            self.assertEqual((status, reply["error"]), (409, "last_organiser"), path)
        other = self.add(self.app, self.boss, "other@example.com", organiser=True)
        self.call(self.app, "DELETE", f"/members/{other}", headers=self.boss)
        # A switched-off organiser does not count.
        self.assertEqual(self.call(self.app, "DELETE", "/members/1", headers=self.boss)[0], 409)

    def test_switch_off_logs_out_kills_links_and_runs_hooks(self):
        seen = []
        self.app.member_hooks.switched_off.append(lambda state, member, now: seen.append(member["id"]))
        mary = self.add(self.app, self.boss, "mary@example.com")
        headers = self.log_in(self.app, "mary@example.com")
        link = self.token_from(self.login_mails("mary@example.com")[0])
        self.assertEqual(self.call(self.app, "DELETE", f"/members/{mary}", headers=self.boss), (200, {}))
        self.assertEqual(self.call(self.app, "DELETE", f"/members/{mary}", headers=self.boss), (200, {}))
        self.assertEqual(seen, [mary])
        self.assertEqual(self.call(self.app, "GET", "/members/me", headers=headers)[0], 401)
        self.assertEqual(self.call(self.app, "POST", "/login", {"token": link})[0], 401)
        self.assertFalse(self.members()[mary]["active"])

    def test_demote_runs_hooks(self):
        seen = []
        self.app.member_hooks.demoted.append(lambda state, member, now: seen.append(member["id"]))
        org = self.add(self.app, self.boss, "org@example.com", organiser=True)
        self.call(self.app, "PATCH", f"/members/{org}", {"organiser": False}, headers=self.boss)
        self.assertEqual(seen, [org])

    def test_re_adding_a_switched_off_address_revives_the_record(self):
        mary = self.add(self.app, self.boss, "mary@example.com")
        self.log_in(self.app, "mary@example.com")
        old_link = self.token_from(self.login_mails("mary@example.com")[0])
        self.call(self.app, "DELETE", f"/members/{mary}", headers=self.boss)
        again = self.add(self.app, self.boss, "MARY@example.com", name="Mary Oliver-Smith", phone="")
        self.assertEqual(again, mary)
        self.assertEqual(self.members()[mary]["name"], "Mary Oliver-Smith")
        self.assertTrue(self.members()[mary]["active"])
        self.assertEqual(self.call(self.app, "POST", "/login", {"token": old_link})[0], 401)
        self.log_in(self.app, "mary@example.com")

    def test_erase_wipes_details_and_shows_former_member(self):
        mary = self.add(self.app, self.boss, "mary@example.com")
        self.call(self.app, "PATCH", f"/members/{mary}", {"name": "Mary O."}, headers=self.boss)
        self.assertEqual(self.call(self.app, "POST", f"/members/{mary}/erase", headers=self.boss), (200, {}))
        self.assertEqual(self.call(self.app, "POST", f"/members/{mary}/erase", headers=self.boss), (200, {}))
        self.assertEqual(self.members()[mary], {"id": mary, "name": "Former member", "email": None,
                                                "phone": "", "organiser": False, "active": False})
        self.assertEqual(self.call(self.app, "PATCH", f"/members/{mary}", {"name": "Back"},
                                   headers=self.boss)[0], 404)
        log = self.call(self.app, "GET", "/log", headers=self.boss)[1]["log"]
        self.assertNotIn("mary@example.com", str(log))
        self.assertEqual(log[-1]["member"], "Former member")
        # The address is free again and makes a brand-new member.
        self.assertNotEqual(self.add(self.app, self.boss, "mary@example.com"), mary)

    def test_every_member_action_is_logged_with_who_and_when(self):
        mary = self.add(self.app, self.boss, "mary@example.com")
        self.set_now("2027-05-01T09:00:00Z")
        mary_headers = self.log_in(self.app, "mary@example.com")
        self.call(self.app, "PATCH", "/members/me", {"phone": "555"}, headers=mary_headers)
        self.call(self.app, "PATCH", "/members/me", {"phone": "555"}, headers=mary_headers)  # no change
        self.call(self.app, "PATCH", f"/members/{mary}", {"organiser": True}, headers=self.boss)
        self.call(self.app, "PATCH", f"/members/{mary}", {"organiser": False}, headers=mary_headers)
        self.call(self.app, "DELETE", f"/members/{mary}", headers=self.boss)
        self.add(self.app, self.boss, "mary@example.com")
        self.call(self.app, "POST", f"/members/{mary}/erase", headers=self.boss)
        self.assertEqual(self.call(self.app, "GET", "/log", headers=self.boss)[1]["log"], [
            {"at": "2027-05-01T08:00:00Z", "by": None, "action": "member_added", "member": BOSS, "trip_id": None},
            {"at": "2027-05-01T08:00:00Z", "by": BOSS, "action": "member_added",
             "member": "Former member", "trip_id": None},
            {"at": "2027-05-01T09:00:00Z", "by": "Former member", "action": "member_changed",
             "member": "Former member", "trip_id": None},
            {"at": "2027-05-01T09:00:00Z", "by": BOSS, "action": "member_changed",
             "member": "Former member", "trip_id": None},
            {"at": "2027-05-01T09:00:00Z", "by": "Former member", "action": "member_changed",
             "member": "Former member", "trip_id": None},
            {"at": "2027-05-01T09:00:00Z", "by": BOSS, "action": "member_switched_off",
             "member": "Former member", "trip_id": None},
            {"at": "2027-05-01T09:00:00Z", "by": BOSS, "action": "member_added",
             "member": "Former member", "trip_id": None},
            {"at": "2027-05-01T09:00:00Z", "by": BOSS, "action": "member_erased",
             "member": "Former member", "trip_id": None},
        ])
        only_boss = self.call(self.app, "GET", "/log?member_id=1", headers=self.boss)[1]["log"]
        self.assertTrue(all(BOSS in (e["by"], e["member"]) for e in only_boss))
        self.assertEqual(self.call(self.app, "GET", "/log?trip_id=x", headers=self.boss)[0], 400)

    def test_log_is_for_organisers_only(self):
        self.add(self.app, self.boss, "mary@example.com")
        headers = self.log_in(self.app, "mary@example.com")
        self.assertEqual(self.call(self.app, "GET", "/log", headers=headers)[1]["error"], "not_allowed")
        self.assertEqual(self.call(self.app, "GET", "/log")[1]["error"], "not_logged_in")
