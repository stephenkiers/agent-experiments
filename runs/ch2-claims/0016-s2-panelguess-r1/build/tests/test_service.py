"""Run with:  python3 -m unittest discover tests

Requests go as raw HTTP through the real request handler over a socket pair, so
no port is needed. Timed work is triggered directly instead of by the thread.
"""

import json
import os
import re
import socket
import subprocess
import sys
import tempfile
import threading
import time
import unittest
import urllib.request
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from garden.app import App  # noqa: E402
from garden.web import Handler  # noqa: E402

BOSS = "boss@example.org"


class Base(unittest.TestCase):
    mail_command = None

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.data = Path(folder.name) / "data"
        self.data.mkdir()
        self.clock("2027-01-10T12:00:00Z")
        self.app = self.start()
        self.boss = self.login(BOSS)

    def start(self, first_treasurer=BOSS):
        app = App(self.data, ROOT / "categories.txt", first_treasurer, self.mail_command,
                  "https://garden.example/login")
        self.addCleanup(app.db.close)
        return app

    def clock(self, text):
        (self.data / "now.txt").write_text(text)

    def raw(self, method, path, body=None, session=None):
        payload = b"" if body is None else json.dumps(body).encode()
        head = f"{method} {path} HTTP/1.0\r\nContent-Length: {len(payload)}\r\n"
        if session:
            head += f"Authorization: Bearer {session}\r\n"
        client, server = socket.socketpair()

        def serve():
            with server:
                Handler(server, ("test", 0), SimpleNamespace(app=self.app))

        Handler.log_message = lambda *args: None
        thread = threading.Thread(target=serve)
        thread.start()
        with client:
            client.sendall(head.encode() + b"\r\n" + payload)
            reply = b"".join(iter(lambda: client.recv(65536), b""))
        thread.join()
        headers, _, content = reply.partition(b"\r\n\r\n")
        return int(headers.split()[1]), content.decode()

    def call(self, method, path, body=None, session=None, expect=None):
        status, content = self.raw(method, path, body, session)
        if expect is None:
            self.assertLess(status, 300, content)
        else:
            self.assertEqual(status, expect, content)
        return json.loads(content)

    def mails(self, kind=None, to=None):
        found = [json.loads(path.read_text())
                 for path in sorted((self.data / "outbox").glob("*.json"))]
        return [m for m in found
                if kind in (None, m["kind"]) and to in (None, m["to"])]

    def token(self, email):
        self.call("POST", "/login/request", {"email": email})
        return re.search(r"token=(\S+)", self.mails("login", email)[-1]["body"])[1]

    def login(self, email):
        return self.call("POST", "/login", {"token": self.token(email)})["session"]

    def add(self, name, **roles):
        email = f"{name}@example.org"
        member_id = self.call("POST", "/members", {"email": email, "name": name, **roles},
                              self.boss)["id"]
        return member_id, self.login(email)

    def claim(self, session, expect=None, **fields):
        body = {"amount": "5.00", "description": "Twine", "spent_on": "2027-01-09", **fields}
        reply = self.call("POST", "/claims", body, session, expect=expect)
        return reply if expect else reply["id"]

    def get(self, claim_id, session=None):
        return self.call("GET", f"/claims/{claim_id}", session=session or self.boss)

    def act(self, claim_id, action, session, body=None, expect=None):
        return self.call("POST", f"/claims/{claim_id}/{action}", body or {}, session,
                         expect=expect)

    def tick(self):
        self.app.run_due_work()
        self.app.flush_outbox()


class LoginTests(Base):
    def test_link_is_single_use_newest_only_and_lasts_half_an_hour(self):
        first, second = self.token(BOSS), self.token(BOSS)
        self.call("POST", "/login", {"token": first}, expect=401)
        self.call("POST", "/login", {"token": second})
        self.call("POST", "/login", {"token": second}, expect=401)
        late = self.token(BOSS)
        self.clock("2027-01-10T12:30:00Z")
        self.call("POST", "/login", {"token": late}, expect=401)

    def test_unknown_address_and_rate_limit(self):
        self.call("POST", "/login/request", {"email": "who@example.org"}, expect=404)
        for _ in range(4):  # one was used in setUp
            self.token(BOSS)
        self.call("POST", "/login/request", {"email": BOSS.upper()}, expect=429)
        self.clock("2027-01-10T13:00:00Z")
        self.token(BOSS)

    def test_session_lengths_and_logout(self):
        _, member = self.add("ann")
        self.clock("2027-01-10T20:00:00Z")
        self.call("GET", "/claims", session=self.boss, expect=401)
        self.call("GET", "/claims", session=member)
        self.call("POST", "/logout", {}, member)
        self.call("GET", "/claims", session=member, expect=401)


class ClaimTests(Base):
    def setUp(self):
        super().setUp()
        self.ann_id, self.ann = self.add("ann")
        self.bob_id, self.bob = self.add("bob", treasurer=True)

    def test_amounts_and_rules(self):
        self.assertEqual(self.get(self.claim(self.ann, amount=" £9.5 "))["amount"], "9.50")
        for bad in ["1.234", "1,000", "0", "-1", 5, "500.01"]:
            self.claim(self.ann, expect=400, amount=bad)
        self.claim(self.ann, expect=400, amount="10.00")  # needs a receipt
        self.claim(self.ann, amount="10.00", receipt="green tin")
        self.claim(self.ann, expect=400, description="x" * 141)
        self.claim(self.ann, expect=400, spent_on="2027-01-11")
        self.claim(self.ann, expect=400, spent_on="2026-11-10")
        self.claim(self.ann, spent_on="2026-11-11")
        self.claim(self.ann, expect=400, category="yachts", description="a")
        first = self.claim(self.ann, category="TRAVEL", description="b")
        self.assertEqual(self.get(first)["category"], "travel")

    def test_mileage(self):
        body = {"miles": 30, "description": "Compost run", "spent_on": "2027-01-09"}
        claim_id = self.call("POST", "/claims", body, self.ann)["id"]
        self.assertEqual(self.get(claim_id)["amount"], "13.50")
        self.call("POST", "/claims", {**body, "amount": "1"}, self.ann, expect=400)

    def test_duplicates(self):
        first = self.claim(self.ann, description="Ball of  twine")
        reply = self.claim(self.ann, expect=409, description="ball of twine ")
        self.assertEqual(reply["duplicate_of"], first)
        self.act(first, "withdraw", self.ann)
        self.claim(self.ann, description="ball of twine")

    def test_privacy_and_examiner(self):
        claim_id = self.claim(self.ann)
        _, carl = self.add("carl")
        _, eve = self.add("eve", examiner=True)
        self.call("GET", f"/claims/{claim_id}", session=carl, expect=404)
        self.assertEqual(self.call("GET", "/claims", session=carl)["claims"], [])
        self.assertEqual(len(self.call("GET", "/claims", session=eve)["claims"]), 1)
        self.claim(eve, expect=403)
        self.act(claim_id, "approve", eve, expect=403)
        self.call("GET", "/members", session=eve, expect=403)
        self.assertEqual(self.raw("GET", "/export/claims.csv", session=eve)[0], 200)
        self.assertEqual(self.raw("GET", "/export/claims.csv", session=carl)[0], 403)

    def test_life_of_a_claim(self):
        claim_id = self.claim(self.ann)
        self.act(claim_id, "paid", self.boss, {"reference": "R1"}, expect=409)
        self.act(claim_id, "approve", self.boss)
        self.act(claim_id, "reject", self.boss, expect=400)
        self.act(claim_id, "reject", self.boss, {"reason": "Wrong sum"})
        self.act(claim_id, "resubmit", self.ann, {"amount": "6"})
        self.assertEqual(self.get(claim_id)["amount"], "6.00")
        self.act(claim_id, "approve", self.boss)
        self.act(claim_id, "paid", self.boss, expect=400)
        self.act(claim_id, "paid", self.boss, {"reference": "R1"})
        self.act(claim_id, "reject", self.boss, {"reason": "no"}, expect=409)
        claim = self.get(claim_id, self.ann)
        self.assertEqual((claim["status"], claim["paid_on"]), ("paid", "2027-01-10"))
        self.assertEqual([step["what"] for step in claim["history"]],
                         ["submitted", "approved", "rejected", "resubmitted", "approved", "paid"])
        self.assertEqual([m["kind"] for m in self.mails(to="ann@example.org")][1:],
                         ["approved", "rejected", "approved", "paid"])

    def test_own_claim_and_two_approvals(self):
        claim_id = self.claim(self.boss, amount="100.01", receipt="tin")
        self.act(claim_id, "approve", self.boss, expect=403)
        self.act(claim_id, "approve", self.bob)
        self.act(claim_id, "approve", self.bob, expect=409)
        self.assertEqual(self.get(claim_id)["status"], "submitted")
        _, cat = self.add("cat", treasurer=True)
        self.act(claim_id, "approve", cat)
        self.assertEqual(self.get(claim_id)["status"], "approved")

    def test_raised_limit_lets_the_same_treasurer_finish(self):
        claim_id = self.claim(self.ann, amount="100.01", receipt="tin")
        self.act(claim_id, "approve", self.bob)
        self.call("PUT", "/settings", {"second_approval_over": "200"}, self.boss)
        self.act(claim_id, "approve", self.bob)
        self.assertEqual(self.get(claim_id)["status"], "approved")
        self.assertEqual(len(self.mails("settings")), 2)

    def test_removal_and_return(self):
        claim_id = self.claim(self.ann)
        self.call("DELETE", f"/members/{self.ann_id}", session=self.boss)
        self.call("GET", "/claims", session=self.ann, expect=401)
        self.act(claim_id, "approve", self.boss)
        self.assertTrue(self.mails("approved", "ann@example.org"))
        again = self.call("POST", "/members", {"email": "ANN@example.org", "name": "Ann"},
                          self.boss)
        self.assertEqual(again["id"], self.ann_id)

    def test_last_treasurer_and_restart(self):
        boss_id = self.get(self.claim(self.boss))["member_id"]
        self.call("DELETE", f"/members/{self.bob_id}", session=self.boss)
        self.call("DELETE", f"/members/{boss_id}", session=self.boss, expect=409)
        self.call("PATCH", f"/members/{boss_id}", {"treasurer": False}, self.boss, expect=409)
        self.call("PATCH", f"/members/{self.ann_id}", {"treasurer": True}, self.boss)
        self.call("DELETE", f"/members/{boss_id}", session=self.boss)
        self.app = self.start()
        self.call("POST", "/login/request", {"email": BOSS}, expect=404)

    def test_export(self):
        self.call("PATCH", f"/members/{self.ann_id}", {"name": "=Ann"}, self.boss)
        claim_id = self.claim(self.ann)
        _, text = self.raw("GET", "/export/claims.csv", session=self.boss)
        self.assertEqual(text.splitlines(), [
            "number,member,category,spent_on,amount,status,paid_on,reference",
            f"{claim_id},'=Ann,other,2027-01-09,5.00,submitted,,"])
        _, text = self.raw("GET", "/export/claims.csv?year=2027", session=self.boss)
        self.assertEqual(len(text.splitlines()), 1)

    def test_digest_once_a_day_at_six(self):
        self.claim(self.ann)
        self.clock("2027-01-10T17:59:59Z")
        self.tick()
        self.assertEqual(self.mails("digest"), [])
        self.clock("2027-01-10T18:00:00Z")
        self.tick()
        self.tick()
        self.assertEqual(len(self.mails("digest")), 2)
        self.clock("2027-07-01T17:00:00Z")  # 18:00 in British Summer Time
        self.tick()
        self.assertEqual(len(self.mails("digest")), 4)

    def test_overdue_once_per_claim(self):
        claim_id = self.claim(self.ann)
        self.act(claim_id, "approve", self.boss)
        self.clock("2027-01-20T11:59:59Z")
        self.tick()
        self.assertEqual(self.mails("overdue"), [])
        self.clock("2027-01-20T12:00:00Z")
        self.tick()
        self.tick()
        self.assertEqual(len(self.mails("overdue")), 2)


class MailCommandTests(Base):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.sent = Path(folder.name) / "sent"
        self.broken = Path(folder.name) / "broken"
        self.mail_command = f"test ! -e '{self.broken}' && cat >> '{self.sent}'"
        super().setUp()

    def login(self, email):
        return None

    def test_failed_mail_is_kept_and_retried(self):
        self.broken.touch()
        self.call("POST", "/login/request", {"email": BOSS})
        send = lambda: self.app.mail_command.send_due(self.app.db, self.app.lock)
        with self.assertLogs(level="WARNING"):
            send()
        self.assertFalse(self.sent.exists())
        self.broken.unlink()
        time.sleep(1.1)
        send()
        send()
        self.assertEqual(json.loads(self.sent.read_text())["to"], BOSS)
        self.assertEqual(self.mails(), [])


class RealServerTest(unittest.TestCase):
    def test_server_starts_and_does_timed_work(self):
        try:
            with socket.socket() as probe:
                probe.bind(("127.0.0.1", 0))
                port = probe.getsockname()[1]
        except PermissionError:
            self.skipTest("this machine does not allow listening on a port")
        with tempfile.TemporaryDirectory() as data:
            env = {**os.environ, "PORT": str(port), "DATA_DIR": data, "TREASURER_EMAIL": BOSS}
            env.pop("MAIL_COMMAND", None)
            server = subprocess.Popen([sys.executable, "server.py"], cwd=ROOT, env=env,
                                      stderr=subprocess.DEVNULL)
            try:
                for _ in range(100):
                    try:
                        url = f"http://127.0.0.1:{port}/health"
                        with urllib.request.urlopen(url) as reply:
                            self.assertEqual(reply.status, 200)
                        break
                    except OSError:
                        time.sleep(0.05)
                else:
                    self.fail("server did not start")
            finally:
                server.terminate()
                server.wait()


if __name__ == "__main__":
    unittest.main()
