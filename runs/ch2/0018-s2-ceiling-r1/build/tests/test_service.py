"""Logging in, privacy, organisers, export, mail failures and start-up."""

import io
import json
import os
import socket
import sys
import types

from club import api, mail
from club.errors import StartupError
from tests.helpers import BOSS, ClubTest


class ServiceTest(ClubTest):
    def test_login_link_lifetime_limit_and_privacy(self):
        _, _, address = self.member("Ann Ash")
        token = self.mail("login", address)[0]["body"].split("token=")[1].split()[0]
        self.clock("2027-04-07T12:00:00Z")
        self.call("POST", "/login", {"token": token})
        self.clock("2027-04-09T12:00:00Z")
        self.call("POST", "/login", {"token": token}, expect=401)

        before = len(self.mail())
        replies = [self.call("POST", "/login/request", {"email": e})
                   for e in ["nobody@example.org"] + [" ANN@example.org"] * 4]
        self.assertTrue(all(r == replies[0] for r in replies))
        self.assertEqual(len(self.mail()) - before, 3)

    def test_who_sees_what(self):
        trip = self.trip(3)
        ann, bea, cat = (self.member(n) for n in ("Ann Ash", "Mary Jane Oak", "Cat Cole"))
        self.signup(trip, ann)
        self.signup(trip, bea)
        self.assertEqual(self.view(trip, ann[1])["going"], [{"name": "Mary O."}])
        outsider = self.view(trip, cat[1])
        self.assertNotIn("going", outsider)
        self.assertNotIn("waiting", outsider)
        self.assertEqual(self.view(trip)["going"][0]["phone"], "0700")

    def test_organiser_acts_for_a_member_and_it_is_recorded(self):
        trip = self.trip(3)
        ann, bea = self.member("Ann Ash"), self.member("Bea Birch")
        path = f"/trips/{trip}/signup"
        self.call("POST", path, {"member_id": bea[0]}, ann[1], expect=403)
        self.call("POST", path, {"member_id": bea[0]}, self.boss)
        self.assertEqual(len(self.mail("signed_up", bea[2])), 1)
        entry = self.call("GET", "/log", who=self.boss)["log"][-1]
        self.assertEqual((entry["by"], entry["member"], entry["action"]),
                         (BOSS, bea[2], "signed up"))

    def test_removed_member(self):
        trip = self.trip(1)
        ann, bea = self.member("Ann Ash"), self.member("Bea Birch")
        self.signup(trip, ann)
        self.signup(trip, bea)
        self.call("DELETE", f"/members/{ann[0]}", who=self.boss)
        self.call("GET", "/trips", who=ann[1], expect=401)
        self.assertEqual(self.view(trip, bea[1])["me"], {"status": "going"})
        self.call("POST", "/members", {"email": "BEA@example.org", "name": "B"},
                  self.boss, expect=409)

    def test_export_and_import(self):
        trip = self.trip(1)
        for name in ("Ann Ash", "Bea Birch", "Cat Cole"):
            self.signup(trip, self.member(name))
        before = self.view(trip)
        self.write("export.json", json.dumps(self.call("GET", "/export", who=self.boss)))
        self.app.stop()
        source = os.path.join(self.dir, "export.json")
        self.dir = os.path.join(self.dir, "copy")
        os.mkdir(self.dir)
        self.clock("2027-04-01T12:00:00Z")
        self.boot(IMPORT_FILE=source)
        self.boss = self.login(BOSS)
        self.assertEqual(self.view(trip), before)

    def test_failed_mail_is_kept_without_the_login_link(self):
        def send(message):
            raise OSError("mail service is down: " + message["body"])

        sys.modules["broken_sender"] = types.SimpleNamespace(send=send)
        self.addCleanup(sys.modules.pop, "broken_sender")
        ann = self.member("Ann Ash")
        trip = self.trip(1)
        self.app.stop()
        self.boot(MAIL_SENDER="broken_sender")
        self.call("POST", "/login/request", {"email": ann[2]})
        self.call("POST", f"/trips/{trip}/signup", {"member_id": ann[0]}, self.boss)
        failures = self.call("GET", "/mail/failures", who=self.boss)["failures"]
        self.assertEqual([f["kind"] for f in failures], ["login", "signed_up"])
        self.assertNotIn("token=", json.dumps(failures))

    def test_refusals_are_readable(self):
        trip = self.trip(1)
        for method, path, body in [("POST", "/trips", {}), ("POST", "/members", {"email": "x"}),
                                   ("GET", "/nothing", None), ("GET", "/trips/99", None),
                                   ("POST", f"/trips/{trip}/signup", {"member_id": "x"}),
                                   ("PATCH", f"/trips/{trip}", {"starts_at": "soon"})]:
            try:
                api.handle(self.app, method, path, {"authorization": "Bearer " + self.boss},
                           json.dumps(body).encode() if body is not None else b"")
                self.fail(f"{method} {path} was accepted")
            except api.Refusal as refusal:
                words = refusal.message
                self.assertGreaterEqual(len(words.split()), 4, words)
                self.assertTrue(words.endswith("."), words)
                self.assertNotIn("_", words)

    def test_bad_settings_stop_the_server(self):
        for config in ('{"timezone": "Mars/Base"}', '{"guest_limt": 1}', "{"):
            self.write("config.json", config)
            with self.assertRaises(StartupError):
                self.boot()

    def test_header_login(self):
        self.app.stop()
        self.boot(AUTH="header")
        self.call("GET", "/trips", headers={"x-member-email": BOSS.upper()})
        self.call("GET", "/trips", who=self.boss, expect=401)
        self.call("POST", "/login/request", {"email": BOSS}, expect=403)

    def test_over_a_real_connection(self):
        ours, theirs = socket.socketpair()
        with ours, theirs:
            ours.sendall(b"GET /health HTTP/1.1\r\nHost: x\r\n\r\n")
            api.Handler(theirs, ("", 0), types.SimpleNamespace(app=self.app))
            reply = io.BytesIO(ours.recv(4096)).read()
        self.assertIn(b"200 OK", reply)
        self.assertIn(b'{"status": "ok"}', reply)

    def test_every_template_renders(self):
        templates = mail.Templates(os.path.join(os.path.dirname(__file__), "..", "templates"))
        for kind, fields in mail.KINDS.items():
            templates.render(kind, {f: "x" for f in fields | mail.COMMON_FIELDS})
