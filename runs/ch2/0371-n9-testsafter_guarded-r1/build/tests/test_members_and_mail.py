import json
import os
import socket
import subprocess
import sys
import tempfile
import time
import unittest
import urllib.request
from pathlib import Path
from unittest import mock

from helpers import BOSS, ClubTest

from club import mail, web
from import_members import import_file

ROOT = Path(__file__).resolve().parent.parent


class Privacy(ClubTest):
    def test_what_each_viewer_sees(self):
        a, b, c = self.member("Ann Smith"), self.member("Mary Jane Oak"), self.member("Cat C")
        trip = self.trip(places=3)
        self.signup(trip, a)
        self.signup(trip, b, guest_name="Gus")
        self.signup(trip, c)
        seen = self.call("GET", f"/trips/{trip}", a[2])
        self.assertEqual(seen["going"], [{"name": "Mary O. + guest"}])
        self.assertNotIn("waiting_count", seen)
        outside = self.call("GET", f"/trips/{trip}", c[2])
        self.assertNotIn("going", outside)
        self.assertNotIn("07700", json.dumps([seen, outside]))
        full = self.call("GET", f"/trips/{trip}", self.boss)
        self.assertEqual(full["going"][1]["phone"], "07700")
        self.assertEqual(full["waiting_count"], 1)

    def test_ordinary_members_cannot_act_as_organisers(self):
        a, b = self.member("Ann A"), self.member("Bob B")
        trip = self.trip()
        self.call("GET", "/log", a[2], expect=403)
        self.call("POST", f"/trips/{trip}/signup", a[2], {"member_id": b[0]}, expect=403)
        self.call("GET", "/trips", expect=401)


class Accounts(ClubTest):
    def test_strangers_get_the_same_reply_and_links_are_limited(self):
        self.assertEqual(self.call("POST", "/login/request", body={"email": "no@x.org"}), {})
        for _ in range(5):
            self.call("POST", "/login/request", body={"email": " BOSS@example.org "})
        self.assertEqual(len(self.outbox("login")), 3)     # one was used by setUp

    def test_same_address_is_refused_and_removed_member_comes_back(self):
        a = self.member("Ann A")
        self.call("POST", "/members", self.boss,
                  {"email": "ANN @example.org", "name": "Other"}, expect=409)
        self.call("DELETE", f"/members/{a[0]}", self.boss)
        self.call("GET", "/trips", a[2], expect=401)
        again = self.call("POST", "/members", self.boss, {"email": a[1], "name": "Ann A"})
        self.assertEqual(again["id"], a[0])

    def test_removal_passes_the_place_on(self):
        a, b = self.member("Ann A"), self.member("Bob B")
        trip = self.trip()
        self.signup(trip, a)
        self.signup(trip, b)
        before = len(self.outbox(to=a[1]))
        self.call("DELETE", f"/members/{a[0]}", self.boss)
        self.assertEqual(self.me(trip, b)["status"], "going")
        self.assertEqual(len(self.outbox(to=a[1])), before)

    def test_last_organiser_is_protected(self):
        self.call("DELETE", "/members/1", self.boss, expect=409)
        self.call("PATCH", "/members/1", self.boss, {"organiser": False}, expect=409)

    def test_erase_and_history(self):
        a = self.member("Ann A")
        trip = self.trip()
        self.signup(trip, a)
        entries = self.call("GET", "/log", self.boss)["log"]
        self.assertEqual((entries[-1]["action"], entries[-1]["by"]), ("signup", a[1]))
        self.call("POST", f"/members/{a[0]}/erase", self.boss)
        everything = json.dumps([self.call("GET", p, self.boss)
                                 for p in ("/log", "/members", f"/trips/{trip}")])
        self.assertNotIn("ann@", everything)
        self.assertNotIn("Ann A", everything)

    def test_import(self):
        path = self.data / "members.csv"
        path.write_text(f"name,email,phone\nNew One,new@x.org,1\nBoss,{BOSS},\nBad,nope,\n")
        added, skipped, problems = import_file(self.app, path)
        self.assertEqual((added, skipped, len(problems)), (1, 1, 1))
        self.assertEqual(self.outbox("welcome"), [])


class Mail(ClubTest):
    def test_failure_keeps_the_action_and_retries(self):
        a = self.member("Ann A")
        trip = self.trip()
        with mock.patch.object(self.app.mailer.outbox, "write", side_effect=OSError("down")):
            self.assertEqual(self.signup(trip, a), {"status": "going"})
        failed = self.call("GET", "/mail/failures", self.boss)["failures"]
        self.assertEqual((failed[0]["kind"], failed[0]["retrying"]), ("signed_up", True))
        self.forward(minutes=2)
        self.assertEqual(len(self.outbox("signed_up")), 1)
        self.assertEqual(self.call("GET", "/mail/failures", self.boss)["failures"], [])

    def test_every_template_renders(self):
        values = {name: "x" for fields in mail.FIELDS.values() for name in fields}
        for kind in mail.FIELDS:
            for folder in (mail.TEMPLATES, mail.ORIGINALS):
                mail.fill((folder / f"{kind}.txt").read_text(), kind, values)

    def test_broken_template_falls_back(self):
        folder = self.data / "templates"
        folder.mkdir()
        (folder / "welcome.txt").write_text("Subject: Hi\n\n{nonsense}\n")
        with mock.patch.object(mail, "TEMPLATES", folder):
            self.member("Ann A")
        self.assertEqual(self.outbox("welcome")[0]["subject"], "Welcome to the walking club")
        self.assertIn("welcome.txt is broken", (self.data / "errors.log").read_text())


class Http(ClubTest):
    def send(self, request):
        """Push raw bytes through the real handler, without needing a port."""
        ours, theirs = socket.socketpair()
        with ours, theirs:
            ours.sendall(request)
            server = mock.Mock(app=self.app)
            web.Handler(theirs, ("127.0.0.1", 0), server)
            theirs.close()
            raw = b"".join(iter(lambda: ours.recv(4096), b""))
        head, _, body = raw.partition(b"\r\n\r\n")
        return int(head.split()[1]), json.loads(body)

    def test_replies_are_json_with_the_right_status(self):
        auth = f"Authorization: Bearer {self.boss}\r\n".encode()
        body = b'{"title": "Hill", "starts_at": "2027-05-01T08:00:00Z", "places": 2}'
        post = (b"POST /trips HTTP/1.1\r\n" + auth +
                b"Content-Length: %d\r\n\r\n" % len(body) + body)
        self.assertEqual(self.send(post), (201, {"id": 1}))
        self.assertEqual(self.send(b"GET /health HTTP/1.1\r\n\r\n")[0], 200)
        for request, status in ((b"GET /trips HTTP/1.1\r\n\r\n", 401),
                                (b"GET /nowhere HTTP/1.1\r\n\r\n", 404),
                                (b"PUT /trips HTTP/1.1\r\n\r\n", 405),
                                (b"BREW /trips HTTP/1.1\r\n\r\n", 501),
                                (b"POST /login HTTP/1.1\r\nContent-Length: 3\r\n\r\nno!", 400)):
            got, reply = self.send(request)
            self.assertEqual(got, status, request)
            self.assertIn("message", reply)


class Startup(unittest.TestCase):
    def start(self, data, port):
        env = dict(os.environ, PORT=str(port), DATA_DIR=str(data), ORGANISER_EMAIL=BOSS)
        env.pop("MAIL_SENDER", None)
        process = subprocess.Popen([sys.executable, "server.py"], cwd=ROOT, env=env,
                                   stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
        self.addCleanup(process.stderr.close)
        self.addCleanup(process.wait)
        self.addCleanup(process.kill)
        return process

    def test_server_starts_and_answers(self):
        with socket.socket() as probe:
            try:
                probe.bind(("127.0.0.1", 0))
            except PermissionError:
                self.skipTest("this machine doesn't allow listening on a port")
            port = probe.getsockname()[1]
        with tempfile.TemporaryDirectory() as folder:
            process = self.start(Path(folder) / "new", port)
            for _ in range(100):
                try:
                    with urllib.request.urlopen(f"http://127.0.0.1:{port}/health") as reply:
                        self.assertEqual(reply.status, 200)
                        break
                except OSError:
                    self.assertIsNone(process.poll(), "server stopped")
                    time.sleep(0.1)
            else:
                self.fail("server did not answer")
            process.kill()
            process.wait()

    def test_bad_settings_stop_the_start(self):
        with tempfile.TemporaryDirectory() as folder:
            (Path(folder) / "config.json").write_text('{"claim_hour": 3}')
            process = self.start(folder, 0)
            _, errors = process.communicate(timeout=20)
            self.assertNotEqual(process.returncode, 0)
            self.assertIn(b"claim_hour", errors)


if __name__ == "__main__":
    unittest.main()
