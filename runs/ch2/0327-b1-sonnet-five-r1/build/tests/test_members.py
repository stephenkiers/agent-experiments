import json
import re
import unittest
from datetime import timedelta

from test_foundation import ORGANISER, Case

from club.clock import iso, parse_time


class MemberCase(Case):
    mode = "link"

    def setUp(self):
        super().setUp()
        self.write("now.txt", "2027-05-01T08:00:00Z")
        self.club = self.app(AUTH=self.mode)

    def later(self, **delta):
        self.write("now.txt", iso(parse_time("2027-05-01T08:00:00Z") + timedelta(**delta)))

    def call(self, method, path, who=None, body=None):
        headers = []
        if who:
            headers = [f"X-Member-Email: {who}" if self.mode == "header"
                       else f"Authorization: Bearer {who}"]
        raw = b"" if body is None else json.dumps(body).encode()
        return self.http(self.club, f"{method} {path}", headers, raw)

    def links(self, email):
        try:
            mails = self.outbox()
        except FileNotFoundError:
            return []
        return [re.search(r"token=(\S+)", m["body"]).group(1)
                for m in mails if m["to"] == email and m["kind"] == "login"]

    def ask(self, email):
        return self.call("POST", "/login/request", body={"email": email})

    def login(self, email):
        """The credential this mode uses for `email`."""
        if self.mode == "header":
            return email
        before = set(self.links(email))
        self.ask(email)
        [token] = set(self.links(email)) - before
        return self.call("POST", "/login", body={"token": token})[1]["session"]

    def add(self, who, email="ann@x.org", **extra):
        return self.call("POST", "/members", who,
                         {"email": email, "name": "Ann Bee", **extra})


class Lifecycle(MemberCase):
    def test_add_change_switch_off_revive_erase_and_log(self):
        boss = self.login(ORGANISER)
        status, reply = self.add(boss, " Ann@X.org ", phone="1")
        self.assertEqual((status, reply), (201, {"id": 2}))
        status, reply = self.add(boss, "ann @x.ORG")
        self.assertEqual((status, reply["error"]), (409, "email_taken"))
        for bad in ({"name": "A"}, {"email": "a@x.org", "name": "  "},
                    {"email": "nope", "name": "A"}):
            self.assertEqual(self.call("POST", "/members", boss, bad)[0], 400, bad)

        ann = self.login("Ann@X.org")
        self.assertEqual(self.call("GET", "/members", ann)[0], 403)
        self.assertEqual(self.call("GET", "/log", ann)[0], 403)
        self.assertEqual(self.call("PATCH", "/members/me", ann, {"phone": "2"})[0], 200)
        self.assertEqual(self.call("PATCH", "/members/me", ann,
                                   {"email": "b@x.org"})[0], 403)
        self.assertEqual(self.call("GET", "/members/me", ann)[1], {
            "id": 2, "name": "Ann Bee", "email": "Ann@X.org", "phone": "2",
            "organiser": False})

        for _ in range(2):
            self.assertEqual(self.call("DELETE", "/members/2", boss), (200, {}))
        self.assertEqual(self.call("GET", "/members/me", ann)[0], 401)
        self.assertEqual(self.add(boss, "ann@x.org"), (201, {"id": 2}))
        self.assertEqual(self.call("GET", "/members", boss)[1]["members"][1]["phone"], "2")

        self.assertEqual(self.call("POST", "/members/2/erase", boss), (200, {}))
        erased = self.call("GET", "/members", boss)[1]["members"][1]
        self.assertEqual(erased, {"id": 2, "name": "Former member", "email": "",
                                  "phone": "", "organiser": False, "active": False})
        self.assertEqual(self.call("PATCH", "/members/2", boss, {"name": "Ann"})[0], 400)
        self.assertEqual(self.add(boss, "ann@x.org"), (201, {"id": 3}))

        log = self.call("GET", "/log", boss)[1]["log"]
        self.assertEqual([e["action"] for e in log], [
            "member_added", "member_changed", "member_switched_off", "member_added",
            "member_erased", "member_added"])
        self.assertEqual(log[1], {
            "at": "2027-05-01T08:00:00Z", "by": "Former member",
            "action": "member_changed", "member": "Former member", "trip_id": None})
        self.assertEqual((log[0]["by"], log[5]["member"]), (ORGANISER, "ann@x.org"))

    def test_last_organiser_promote_demote_and_hooks(self):
        freed, demoted = [], []
        self.club.on_switched_off.append(lambda app, conn, i: freed.append(i))
        self.club.on_demoted.append(lambda app, conn, i: demoted.append(i))
        boss = self.login(ORGANISER)
        for method, path, body in [("DELETE", "/members/1", None),
                                   ("POST", "/members/1/erase", None),
                                   ("PATCH", "/members/1", {"organiser": False})]:
            status, reply = self.call(method, path, boss, body)
            self.assertEqual((status, reply["error"]), (409, "last_organiser"), path)
        self.add(boss)
        self.assertEqual(self.call("PATCH", "/members/2", boss, {"organiser": True})[0], 200)
        self.assertEqual(self.call("PATCH", "/members/1", boss, {"organiser": False})[0], 200)
        self.assertEqual(self.call("GET", "/members", boss)[0], 403)
        ann = self.login("ann@x.org")
        self.assertEqual(self.call("DELETE", "/members/1", ann)[0], 200)
        self.assertEqual((freed, demoted), ([1], [1]))
        self.assertEqual(self.call("DELETE", "/members/99", ann)[0], 404)


class HeaderLifecycle(Lifecycle):
    mode = "header"

    def test_no_links_are_sent_or_accepted(self):
        self.assertEqual(self.ask(ORGANISER), (200, {}))
        self.assertEqual(self.links(ORGANISER), [])
        self.assertEqual(self.call("POST", "/login", body={"token": "x"})[0], 401)
        self.assertEqual(self.call("POST", "/logout", ORGANISER), (200, {}))


class LinkTests(MemberCase):
    def test_same_reply_and_throttle(self):
        for _ in range(5):
            self.assertEqual(self.ask(ORGANISER), (200, {}))
            self.assertEqual(self.ask("who@x.org"), (200, {}))
        self.assertEqual(len(self.links(ORGANISER)), 3)
        self.assertEqual(self.links("who@x.org"), [])
        # Asking while not a member still counts.
        boss = self.call("POST", "/login", body={"token": self.links(ORGANISER)[0]})[1]
        self.add(boss["session"], "who@x.org")
        self.ask("WHO@x.org")
        self.assertEqual(self.links("who@x.org"), [])
        self.later(hours=1)
        self.ask("who@x.org")
        self.assertEqual(len(self.links("who@x.org")), 1)

    def test_links_are_multi_use_and_expire(self):
        self.ask(ORGANISER)
        self.ask(ORGANISER)
        first, second = self.links(ORGANISER)
        self.later(days=6, hours=23)
        for token in (first, second, first):
            status, reply = self.call("POST", "/login", body={"token": token})
            self.assertEqual((status, reply["member_id"], reply["organiser"]),
                             (200, 1, True))
        self.later(days=7)
        status, reply = self.call("POST", "/login", body={"token": first})
        self.assertEqual((status, reply["error"]), (401, "invalid_token"))

    def test_logout_and_session_lifetime(self):
        a, b, c = (self.login(ORGANISER) for _ in range(3))
        me = lambda s: self.call("GET", "/members/me", s)[0]
        self.assertEqual(self.call("POST", "/logout", a), (200, {}))
        self.assertEqual((me(a), me(b)), (401, 200))
        self.later(days=89)
        self.assertEqual(me(b), 200)
        self.assertEqual(self.call("POST", "/logout/all", b), (200, {}))
        self.assertEqual((me(b), me(c)), (401, 401))
        self.later(hours=2)
        d = self.login(ORGANISER)
        self.later(days=91)
        self.assertEqual(me(d), 401)

    def test_old_links_die_on_switch_off_and_email_change(self):
        boss = self.login(ORGANISER)
        self.add(boss)
        self.ask("ann@x.org")
        [old] = self.links("ann@x.org")
        use = lambda t: self.call("POST", "/login", body={"token": t})[0]
        self.call("DELETE", "/members/2", boss)
        self.add(boss)
        self.assertEqual(use(old), 401)
        self.ask("ann@x.org")
        new = next(t for t in self.links("ann@x.org") if t != old)
        self.assertEqual(use(new), 200)
        self.call("PATCH", "/members/2", boss, {"email": "new@x.org"})
        self.assertEqual(use(new), 401)


if __name__ == "__main__":
    unittest.main()
