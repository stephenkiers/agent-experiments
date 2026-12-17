import json
import re
import unittest
import urllib.error
import urllib.request

import test_foundation
from test_foundation import BOSS, Base

NEW = "walker@example.org"


class MembersBase(Base):
    """A running server with the clock under our control."""
    start = test_foundation.ServerTest.start

    def setUp(self):
        super().setUp()
        self.clock("2027-05-01T08:00:00Z")

    def clock(self, moment):
        self.write("now.txt", moment)

    def call(self, method, path, token=None, body=None, email=None):
        data = None if body is None else json.dumps(body).encode()
        request = urllib.request.Request(f"http://127.0.0.1:{self.port}{path}", data=data, method=method)
        if token:
            request.add_header("Authorization", "Bearer " + token)
        if email:
            request.add_header("X-Member-Email", email)
        try:
            with urllib.request.urlopen(request, timeout=5) as reply:
                return reply.status, json.load(reply)
        except urllib.error.HTTPError as e:
            return e.code, json.load(e)

    def links(self, address):
        return [re.search(r"https://club\.example/login\?token=(\S+)", m["body"]).group(1)
                for m in self.outbox() if m["kind"] == "login" and m["to"] == address]

    def link(self, address):
        before = set(self.links(address))
        self.assertEqual(self.call("POST", "/login/request", body={"email": address}), (200, {}))
        [token] = set(self.links(address)) - before
        return token

    def login(self, token):
        status, reply = self.call("POST", "/login", body={"token": token})
        self.assertEqual(status, 200, reply)
        return reply["session"]


class LoginTest(MembersBase):
    def test_links_are_reusable_coexist_and_expire(self):
        self.start()
        first = self.link(BOSS)
        second = self.link(BOSS)
        for token in (first, first, second):
            self.login(token)
        self.clock("2027-05-08T07:59:59Z")
        self.login(first)
        self.clock("2027-05-08T08:00:00Z")
        self.assertEqual(self.call("POST", "/login", body={"token": first})[1]["error"], "invalid_token")

    def test_same_reply_for_strangers_and_throttle(self):
        self.start()
        for address in ("who@example.org", "nonsense"):
            self.assertEqual(self.call("POST", "/login/request", body={"email": address}), (200, {}))
        for _ in range(5):
            self.assertEqual(self.call("POST", "/login/request", body={"email": "BOSS@example.org"}), (200, {}))
        self.assertEqual(len(self.links(BOSS)), 3)
        self.assertEqual(len(self.outbox()), 3)
        self.clock("2027-05-01T09:00:00Z")
        self.link(BOSS)

    def test_sessions_logout_and_expiry(self):
        self.start()
        token = self.link(BOSS)
        a, b, c = (self.login(token) for _ in range(3))
        self.assertEqual(self.call("POST", "/logout", a), (200, {}))
        self.assertEqual(self.call("GET", "/members/me", a)[0], 401)
        self.assertEqual(self.call("GET", "/members/me", b)[0], 200)
        self.assertEqual(self.call("POST", "/logout/all", b), (200, {}))
        self.assertEqual(self.call("GET", "/members/me", c)[0], 401)
        d = self.login(token)
        self.clock("2027-07-30T08:00:00Z")  # 90 days on
        self.assertEqual(self.call("GET", "/members/me", d)[0], 401)


class LifecycleTest(MembersBase):
    def lifecycle(self, as_boss, as_new):
        """The whole life of a member; as_* give the credentials for call()."""
        boss = as_boss()
        boss_id = self.call("GET", "/members/me", **boss)[1]["id"]
        details = {"email": NEW, "name": "Mary Oak", "phone": "0123"}
        status, reply = self.call("POST", "/members", body=details, **boss)
        self.assertEqual(status, 201)
        member = f"/members/{reply['id']}"
        self.assertEqual(self.call("POST", "/members", body=dict(details, email=" WALKER@example.org"), **boss)[1]["error"],
                         "email_taken")
        for bad in ({"email": "x@y.z"}, {"name": "A"}, dict(details, email="x"), dict(details, organiser="yes")):
            self.assertEqual(self.call("POST", "/members", body=bad, **boss)[0], 400, bad)

        walker = as_new()
        self.assertEqual(self.call("GET", "/members", **walker)[0], 403)
        self.assertEqual(self.call("GET", "/log", **walker)[0], 403)
        self.assertEqual(self.call("PATCH", "/members/me", body={"email": "a@b.c"}, **walker)[0], 403)
        self.assertEqual(self.call("PATCH", "/members/me", body={"phone": "999"}, **walker), (200, {}))

        for method, path, body in (("DELETE", f"/members/{boss_id}", None),
                                   ("PATCH", f"/members/{boss_id}", {"organiser": False}),
                                   ("POST", f"/members/{boss_id}/erase", None)):
            self.assertEqual(self.call(method, path, body=body, **boss)[1]["error"], "last_organiser")
        self.assertEqual(self.call("PATCH", member, body={"organiser": True}, **boss), (200, {}))
        self.assertEqual(self.call("GET", "/members", **walker)[0], 200)
        self.assertEqual(self.call("PATCH", member, body={"organiser": False}, **boss), (200, {}))

        self.assertEqual(self.call("DELETE", member, **boss), (200, {}))
        self.assertEqual(self.call("GET", "/members/me", **walker)[0], 401)
        self.assertEqual(self.call("DELETE", member, **boss), (200, {}))
        self.assertEqual(self.call("POST", "/members", body=details, **boss), (201, {"id": reply["id"]}))
        return boss, member

    def check_erase_and_log(self, boss, member):
        self.assertEqual(self.call("POST", member + "/erase", **boss), (200, {}))
        erased = self.call("GET", "/members", **boss)[1]["members"][1]
        self.assertEqual((erased["name"], erased["email"], erased["phone"], erased["active"]),
                         ("Former member", None, "", False))
        log = self.call("GET", "/log", **boss)[1]["log"]
        self.assertEqual([e["action"] for e in log],
                         ["member_added", "member_changed", "member_changed", "member_changed",
                          "member_switched_off", "member_added", "member_erased"])
        self.assertEqual(log[0], {"at": "2027-05-01T08:00:00Z", "by": BOSS, "action": "member_added",
                                  "member": "Former member", "trip_id": None})
        self.assertEqual(log[1]["by"], "Former member")
        status, again = self.call("POST", "/members", body={"email": NEW, "name": "M"}, **boss)
        self.assertNotEqual(f"/members/{again['id']}", member)

    def test_link_mode(self):
        self.start()
        tokens = []

        def as_new():
            tokens.append(self.link(NEW))
            return {"token": self.login(tokens[-1])}

        boss, member = self.lifecycle(lambda: {"token": self.login(self.link(BOSS))}, as_new)
        self.assertEqual(self.call("POST", "/login", body={"token": tokens[0]})[0], 401)  # stays dead
        self.check_erase_and_log(boss, member)

    def test_header_mode(self):
        self.env["AUTH"] = "header"
        self.start()
        boss, member = self.lifecycle(lambda: {"email": "BOSS@example.org"}, lambda: {"email": NEW})
        self.assertEqual(self.call("POST", "/login/request", body={"email": BOSS}), (200, {}))
        self.assertEqual(self.call("POST", "/logout", **boss), (200, {}))
        self.assertEqual(self.outbox(), [])
        self.assertEqual(self.call("GET", "/members/me", email="who@example.org")[0], 401)
        self.check_erase_and_log(boss, member)


if __name__ == "__main__":
    unittest.main()
