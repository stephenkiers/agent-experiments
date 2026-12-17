"""Tests for ticket 2: logging in, members and the organiser log."""

import re

from club import events
from tests.helpers import ORGANISER, TempDataDir, call

LINK_RE = re.compile(r"https://club\.example/login\?token=([A-Za-z0-9_\-]+)")


class Base(TempDataDir):
    def setUp(self):
        super().setUp()
        self.set_now("2027-03-01T10:00:00Z")

    def login_links(self, to):
        return [LINK_RE.search(m["body"]).group(1) for m in self.outbox() if m["kind"] == "login" and m["to"] == to]

    def log_in(self, app, email):
        self.assertEqual(call(app, "POST", "/login/request", {"email": email}), (200, {}))
        token = self.login_links(email)[-1]
        status, body = call(app, "POST", "/login", {"token": token})
        self.assertEqual(status, 200, body)
        return {"Authorization": f"Bearer {body['session']}"}

    def add(self, app, who, email, name="Mary Oak", **extra):
        return call(app, "POST", "/members", dict(email=email, name=name, **extra), headers=who)


class LoginTests(Base):
    def test_login_link_round_trip(self):
        app = self.make_app()
        self.assertEqual(call(app, "POST", "/login/request", {"email": " Boss@Example.org "}), (200, {}))
        [mail] = self.outbox()
        self.assertEqual((mail["to"], mail["kind"]), (ORGANISER, "login"))
        token = LINK_RE.search(mail["body"]).group(1)
        status, body = call(app, "POST", "/login", {"token": token})
        self.assertEqual(status, 200)
        self.assertEqual((body["member_id"], body["organiser"]), (1, True))
        self.assertIsInstance(body["session"], str)
        # The link works more than once (a second click, a mail scanner).
        status, again = call(app, "POST", "/login", {"token": token})
        self.assertEqual(status, 200)
        self.assertNotEqual(again["session"], body["session"])

    def test_same_reply_for_anyone_and_no_mail_for_strangers(self):
        app = self.make_app()
        self.assertEqual(call(app, "POST", "/login/request", {"email": "nobody@example.org"}), (200, {}))
        self.assertEqual(self.outbox(), [])
        status, body = call(app, "POST", "/login/request", {"email": "not an address"})
        self.assertEqual((status, body["error"]), (400, "invalid_input"))

    def test_throttle_counts_strangers_and_keeps_reply(self):
        app = self.make_app()
        for _ in range(5):
            self.assertEqual(call(app, "POST", "/login/request", {"email": ORGANISER}), (200, {}))
            self.assertEqual(call(app, "POST", "/login/request", {"email": "x@example.org"}), (200, {}))
        self.assertEqual(len(self.login_links(ORGANISER)), 3)
        self.set_now("2027-03-01T10:59:59Z")
        call(app, "POST", "/login/request", {"email": ORGANISER})
        self.assertEqual(len(self.login_links(ORGANISER)), 3)
        self.set_now("2027-03-01T11:00:01Z")
        call(app, "POST", "/login/request", {"email": ORGANISER})
        self.assertEqual(len(self.login_links(ORGANISER)), 4)

    def test_links_last_seven_days_and_older_links_still_work(self):
        app = self.make_app()
        call(app, "POST", "/login/request", {"email": ORGANISER})
        self.set_now("2027-03-02T10:00:00Z")
        call(app, "POST", "/login/request", {"email": ORGANISER})
        first, second = self.login_links(ORGANISER)
        self.set_now("2027-03-08T09:59:59Z")
        self.assertEqual(call(app, "POST", "/login", {"token": first})[0], 200)
        self.set_now("2027-03-08T10:00:00Z")
        status, body = call(app, "POST", "/login", {"token": first})
        self.assertEqual((status, body["error"]), (401, "invalid_token"))
        self.assertEqual(call(app, "POST", "/login", {"token": second})[0], 200)
        self.assertEqual(call(app, "POST", "/login", {"token": "made-up"})[0], 401)

    def test_sessions_last_ninety_days(self):
        app = self.make_app()
        me = self.log_in(app, ORGANISER)
        self.set_now("2027-05-30T09:59:59Z")
        self.assertEqual(call(app, "GET", "/members/me", headers=me)[0], 200)
        self.set_now("2027-05-30T10:00:00Z")
        self.assertEqual(call(app, "GET", "/members/me", headers=me)[0], 401)

    def test_logout_and_logout_all(self):
        app = self.make_app()
        phone, laptop, tablet = (self.log_in(app, ORGANISER) for _ in range(3))
        self.assertEqual(call(app, "POST", "/logout", headers=phone), (200, {}))
        self.assertEqual(call(app, "GET", "/members/me", headers=phone)[0], 401)
        self.assertEqual(call(app, "GET", "/members/me", headers=laptop)[0], 200)
        self.assertEqual(call(app, "POST", "/logout/all", headers=laptop), (200, {}))
        self.assertEqual(call(app, "GET", "/members/me", headers=laptop)[0], 401)
        self.assertEqual(call(app, "GET", "/members/me", headers=tablet)[0], 401)
        self.assertEqual(call(app, "POST", "/logout")[0], 401)

    def test_settings_change_link_and_session_lengths(self):
        self.write_config({"login_link_days": 1, "session_days": 2, "login_links_per_hour": 1})
        app = self.make_app()
        call(app, "POST", "/login/request", {"email": ORGANISER})
        call(app, "POST", "/login/request", {"email": ORGANISER})
        [token] = self.login_links(ORGANISER)
        session = call(app, "POST", "/login", {"token": token})[1]["session"]
        self.set_now("2027-03-02T10:00:00Z")
        self.assertEqual(call(app, "POST", "/login", {"token": token})[0], 401)
        self.set_now("2027-03-03T10:00:00Z")
        self.assertEqual(call(app, "GET", "/members/me", headers={"Authorization": f"Bearer {session}"})[0], 401)


class MemberTests(Base):
    def setUp(self):
        super().setUp()
        self.app = self.make_app()
        self.boss = self.log_in(self.app, ORGANISER)

    def test_first_organiser_exists(self):
        status, me = call(self.app, "GET", "/members/me", headers=self.boss)
        self.assertEqual(status, 200)
        self.assertEqual(me, {"id": 1, "name": "Boss", "email": ORGANISER, "phone": "", "organiser": True})

    def test_add_list_and_validation(self):
        status, body = self.add(self.app, self.boss, " Mary.Oak@Example.ORG", phone="0123")
        self.assertEqual((status, body), (201, {"id": 2}))
        status, body = self.add(self.app, self.boss, "mary.oak@example.org ", name="Other")
        self.assertEqual((status, body["error"]), (409, "email_taken"))
        for bad in ({"name": "No Address"}, {"email": "a@example.org"}, {"email": "a@example.org", "name": " "},
                    {"email": "nope", "name": "A"}, {"email": "a@example.org", "name": "A", "organiser": "yes"}):
            status, body = call(self.app, "POST", "/members", bad, headers=self.boss)
            self.assertEqual((status, body["error"]), (400, "invalid_input"), bad)
        status, body = call(self.app, "GET", "/members", headers=self.boss)
        self.assertEqual(body["members"][1], {"id": 2, "name": "Mary Oak", "email": "mary.oak@example.org",
                                              "phone": "0123", "organiser": False, "active": True})

    def test_members_cannot_manage_members(self):
        self.add(self.app, self.boss, "mary@example.org")
        mary = self.log_in(self.app, "mary@example.org")
        for method, path, body in (("POST", "/members", {"email": "b@example.org", "name": "B"}),
                                   ("GET", "/members", None), ("PATCH", "/members/1", {"name": "X"}),
                                   ("DELETE", "/members/1", None), ("POST", "/members/1/erase", None),
                                   ("GET", "/log", None)):
            status, reply = call(self.app, method, path, body, headers=mary)
            self.assertEqual((status, reply["error"]), (403, "not_allowed"), path)
        self.assertEqual(call(self.app, "GET", "/members")[0], 401)

    def test_members_edit_themselves_but_not_their_address(self):
        self.add(self.app, self.boss, "mary@example.org")
        mary = self.log_in(self.app, "mary@example.org")
        self.assertEqual(call(self.app, "PATCH", "/members/me", {"name": "Mary Ash", "phone": "07"}, headers=mary),
                         (200, {}))
        status, me = call(self.app, "GET", "/members/me", headers=mary)
        self.assertEqual((me["name"], me["phone"], me["organiser"]), ("Mary Ash", "07", False))
        status, body = call(self.app, "PATCH", "/members/me", {"email": "x@example.org"}, headers=mary)
        self.assertEqual((status, body["error"]), (403, "not_allowed"))
        status, body = call(self.app, "PATCH", "/members/me", {"organiser": True}, headers=mary)
        self.assertEqual(status, 403)
        status, body = call(self.app, "PATCH", "/members/me", {"name": ""}, headers=mary)
        self.assertEqual(status, 400)

    def test_organiser_changes_promote_demote_and_last_organiser(self):
        mary_id = self.add(self.app, self.boss, "mary@example.org")[1]["id"]
        self.add(self.app, self.boss, "john@example.org", name="John Smith")
        status, body = call(self.app, "PATCH", "/members/1", {"organiser": False}, headers=self.boss)
        self.assertEqual((status, body["error"]), (409, "last_organiser"))
        status, body = call(self.app, "DELETE", "/members/1", headers=self.boss)
        self.assertEqual((status, body["error"]), (409, "last_organiser"))
        status, body = call(self.app, "PATCH", f"/members/{mary_id}", {"email": "JOHN@example.org"}, headers=self.boss)
        self.assertEqual((status, body["error"]), (409, "email_taken"))
        self.assertEqual(call(self.app, "PATCH", "/members/99", {"name": "X"}, headers=self.boss)[0], 404)
        self.assertEqual(call(self.app, "PATCH", f"/members/{mary_id}", {}, headers=self.boss)[0], 400)

        self.assertEqual(call(self.app, "PATCH", f"/members/{mary_id}", {"organiser": True}, headers=self.boss),
                         (200, {}))
        mary = self.log_in(self.app, "mary@example.org")
        self.assertEqual(call(self.app, "GET", "/members", headers=mary)[0], 200)
        # Now Mary can demote and even switch off the first organiser.
        self.assertEqual(call(self.app, "PATCH", "/members/1", {"organiser": False}, headers=mary)[0], 200)
        self.assertEqual(call(self.app, "GET", "/members", headers=self.boss)[0], 403)
        status, body = call(self.app, "DELETE", f"/members/{mary_id}", headers=mary)
        self.assertEqual((status, body["error"]), (409, "last_organiser"))

    def test_organiser_changes_address_and_old_links_stop(self):
        mary_id = self.add(self.app, self.boss, "mary@example.org")[1]["id"]
        call(self.app, "POST", "/login/request", {"email": "mary@example.org"})
        [old_link] = self.login_links("mary@example.org")
        self.assertEqual(call(self.app, "PATCH", f"/members/{mary_id}", {"email": "Mary@New.org"}, headers=self.boss),
                         (200, {}))
        self.assertEqual(call(self.app, "POST", "/login", {"token": old_link})[0], 401)
        mary = self.log_in(self.app, "mary@new.org")
        self.assertEqual(call(self.app, "GET", "/members/me", headers=mary)[1]["email"], "mary@new.org")

    def test_switch_off_logs_out_kills_links_and_calls_hook(self):
        seen = []
        self.app.events.on(events.MEMBER_SWITCHED_OFF, lambda state, member, now: seen.append(member["id"]))
        mary_id = self.add(self.app, self.boss, "mary@example.org")[1]["id"]
        mary = self.log_in(self.app, "mary@example.org")
        [link] = self.login_links("mary@example.org")
        self.assertEqual(call(self.app, "DELETE", f"/members/{mary_id}", headers=self.boss), (200, {}))
        self.assertEqual(seen, [mary_id])
        self.assertEqual(call(self.app, "GET", "/members/me", headers=mary)[0], 401)
        self.assertEqual(call(self.app, "POST", "/login", {"token": link})[0], 401)
        before = len(self.outbox())
        call(self.app, "POST", "/login/request", {"email": "mary@example.org"})
        self.assertEqual(len(self.outbox()), before)  # no link, no "you were removed" mail
        self.assertEqual(call(self.app, "DELETE", f"/members/{mary_id}", headers=self.boss), (200, {}))
        self.assertEqual(seen, [mary_id])
        status, body = call(self.app, "GET", "/members", headers=self.boss)
        self.assertFalse(body["members"][1]["active"])

    def test_readding_revives_the_record(self):
        mary_id = self.add(self.app, self.boss, "mary@example.org", phone="1")[1]["id"]
        call(self.app, "DELETE", f"/members/{mary_id}", headers=self.boss)
        status, body = self.add(self.app, self.boss, "MARY@example.org", name="Mary Oak-Ash")
        self.assertEqual((status, body), (201, {"id": mary_id}))
        members = call(self.app, "GET", "/members", headers=self.boss)[1]["members"]
        self.assertEqual(len(members), 2)
        self.assertEqual((members[1]["name"], members[1]["phone"], members[1]["active"]), ("Mary Oak-Ash", "", True))
        self.log_in(self.app, "mary@example.org")

    def test_erase(self):
        mary_id = self.add(self.app, self.boss, "mary@example.org", phone="0123")[1]["id"]
        mary = self.log_in(self.app, "mary@example.org")
        self.assertEqual(call(self.app, "POST", f"/members/{mary_id}/erase", headers=self.boss), (200, {}))
        self.assertEqual(call(self.app, "GET", "/members/me", headers=mary)[0], 401)
        members = call(self.app, "GET", "/members", headers=self.boss)[1]["members"]
        self.assertEqual(members[1], {"id": mary_id, "name": "Former member", "email": None, "phone": "",
                                      "organiser": False, "active": False})
        self.assertEqual(call(self.app, "POST", f"/members/{mary_id}/erase", headers=self.boss), (200, {}))
        self.assertEqual(call(self.app, "PATCH", f"/members/{mary_id}", {"name": "X"}, headers=self.boss)[0], 404)
        # The address is free again, for a brand new record.
        self.assertEqual(self.add(self.app, self.boss, "mary@example.org")[1]["id"], mary_id + 1)
        status, body = call(self.app, "POST", "/members/1/erase", headers=self.boss)
        self.assertEqual((status, body["error"]), (409, "last_organiser"))

    def test_log_records_every_member_action(self):
        mary_id = self.add(self.app, self.boss, "mary@example.org")[1]["id"]
        mary = self.log_in(self.app, "mary@example.org")
        call(self.app, "PATCH", "/members/me", {"phone": "07"}, headers=mary)
        self.set_now("2027-03-01T11:00:00Z")
        call(self.app, "PATCH", f"/members/{mary_id}", {"organiser": True}, headers=self.boss)
        call(self.app, "DELETE", f"/members/{mary_id}", headers=self.boss)
        self.add(self.app, self.boss, "mary@example.org")
        call(self.app, "POST", f"/members/{mary_id}/erase", headers=self.boss)
        # Refused calls are not logged.
        call(self.app, "DELETE", "/members/1", headers=self.boss)

        status, body = call(self.app, "GET", "/log", headers=self.boss)
        self.assertEqual(status, 200)
        boss, former = ORGANISER, "Former member"
        t0, t1 = "2027-03-01T10:00:00Z", "2027-03-01T11:00:00Z"
        expected = [
            {"at": t0, "by": None, "action": "member_added", "member": boss, "trip_id": None},
            {"at": t0, "by": boss, "action": "member_added", "member": former, "trip_id": None},
            {"at": t0, "by": former, "action": "member_changed", "member": former, "trip_id": None},
            {"at": t1, "by": boss, "action": "member_changed", "member": former, "trip_id": None},
            {"at": t1, "by": boss, "action": "member_switched_off", "member": former, "trip_id": None},
            {"at": t1, "by": boss, "action": "member_added", "member": former, "trip_id": None},
            {"at": t1, "by": boss, "action": "member_erased", "member": former, "trip_id": None},
        ]
        self.assertEqual(body["log"], expected)

    def test_log_names_people_by_address(self):
        self.add(self.app, self.boss, "mary@example.org")
        log = call(self.app, "GET", "/log", headers=self.boss)[1]["log"]
        self.assertEqual((log[-1]["by"], log[-1]["member"]), (ORGANISER, "mary@example.org"))

    def test_survives_restart(self):
        self.add(self.app, self.boss, "mary@example.org")
        app = self.make_app()
        self.assertEqual(call(app, "GET", "/members/me", headers=self.boss)[0], 200)
        self.assertEqual(len(call(app, "GET", "/log", headers=self.boss)[1]["log"]), 2)
        self.assertEqual(len(call(app, "GET", "/members", headers=self.boss)[1]["members"]), 2)


class HeaderAuthTests(Base):
    def test_member_lifecycle_with_header_login(self):
        app = self.make_app(AUTH="header")
        boss = {"X-Member-Email": ORGANISER}
        mary = {"X-Member-Email": " Mary@Example.org"}
        status, body = call(app, "POST", "/login/request", {"email": ORGANISER})
        self.assertEqual(status, 404)
        self.assertEqual(call(app, "POST", "/login", {"token": "x"})[0], 404)
        self.assertFalse(self.outbox_exists_with_mail())

        self.assertEqual(call(app, "GET", "/members/me", headers=mary)[0], 401)
        mary_id = self.add(app, boss, "mary@example.org")[1]["id"]
        status, me = call(app, "GET", "/members/me", headers=mary)
        self.assertEqual((status, me["id"]), (200, mary_id))
        self.assertEqual(call(app, "PATCH", "/members/me", {"name": "Mary Ash"}, headers=mary), (200, {}))
        self.assertEqual(call(app, "POST", "/logout", headers=mary), (200, {}))
        self.assertEqual(call(app, "POST", "/logout/all", headers=mary), (200, {}))
        self.assertEqual(call(app, "DELETE", f"/members/{mary_id}", headers=boss), (200, {}))
        self.assertEqual(call(app, "GET", "/members/me", headers=mary)[0], 401)
        self.add(app, boss, "mary@example.org")
        self.assertEqual(call(app, "GET", "/members/me", headers=mary)[0], 200)
        log = call(app, "GET", "/log", headers=boss)[1]["log"]
        self.assertEqual([e["action"] for e in log],
                         ["member_added", "member_added", "member_changed", "member_switched_off", "member_added"])
        self.assertEqual(log[2]["by"], "mary@example.org")

    def outbox_exists_with_mail(self):
        try:
            return bool(self.outbox())
        except FileNotFoundError:
            return False
