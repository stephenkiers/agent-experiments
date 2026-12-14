"""End-to-end tests: python3 -m unittest"""

import json
import os
import re
import socket
import subprocess
import sys
import tempfile
import time
import unittest
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BOSS = "treasurer@example.org"


class ServiceTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.data = Path(folder.name) / "data"
        with socket.socket() as probe:
            probe.bind(("127.0.0.1", 0))
            self.port = probe.getsockname()[1]
        self.start()
        self.set_time("2027-01-10T12:00:00Z")
        self.boss = self.log_in(BOSS)
        self.member_id = self.add("ann@example.org")
        self.ann = self.log_in("ann@example.org")

    def start(self):
        env = {**os.environ, "PORT": str(self.port), "DATA_DIR": str(self.data), "TREASURER_EMAIL": BOSS}
        self.process = subprocess.Popen(
            [sys.executable, "server.py"], cwd=ROOT, env=env, stderr=subprocess.DEVNULL
        )
        self.addCleanup(self.stop, self.process)
        for _ in range(100):
            try:
                if self.call("GET", "/health")[0] == 200:
                    return
            except OSError:
                time.sleep(0.05)
        self.fail("server did not start")

    @staticmethod
    def stop(process):
        process.terminate()
        process.wait(timeout=5)

    def set_time(self, moment):
        (self.data / "now.txt").write_text(moment)

    def call(self, method, path, session=None, body=None, raw=None):
        data = raw if raw is not None else None if body is None else json.dumps(body).encode()
        request = urllib.request.Request(f"http://127.0.0.1:{self.port}{path}", data=data, method=method)
        if session:
            request.add_header("Authorization", f"Bearer {session}")
        try:
            with urllib.request.urlopen(request, timeout=5) as reply:
                return reply.status, json.load(reply)
        except urllib.error.HTTPError as error:
            with error:
                return error.code, json.load(error)

    def mail(self, to=None):
        files = sorted((self.data / "outbox").glob("*.json"))
        messages = [json.loads(f.read_text()) for f in files]
        return [m for m in messages if to in (None, m["to"])]

    def token(self, email):
        self.assertEqual(self.call("POST", "/login/request", body={"email": email})[0], 200)
        return re.search(r"token=(\S+)", self.mail(email)[-1]["body"]).group(1)

    def log_in(self, email):
        status, reply = self.call("POST", "/login", body={"token": self.token(email)})
        self.assertEqual(status, 200)
        return reply["session"]

    def add(self, email, treasurer=False):
        body = {"email": email, "name": "Someone", "treasurer": treasurer}
        status, reply = self.call("POST", "/members", self.boss, body)
        self.assertEqual(status, 201)
        return reply["id"]

    def claim(self, session, **changes):
        body = {"amount": "12.5", "description": "Compost", "spent_on": "2027-01-09", **changes}
        return self.call("POST", "/claims", session, body)

    def act(self, claim_id, action, session=None, body=None):
        return self.call("POST", f"/claims/{claim_id}/{action}", session or self.boss, body or {})[0]

    def test_claim_is_approved_then_paid(self):
        claim_id = self.claim(self.ann)[1]["id"]
        self.assertEqual(self.act(claim_id, "paid"), 409)
        self.assertEqual(self.act(claim_id, "approve"), 200)
        self.assertEqual(self.act(claim_id, "approve"), 409)
        self.assertEqual(self.act(claim_id, "reject", body={"reason": "x"}), 409)
        self.assertEqual(self.act(claim_id, "paid"), 200)
        self.assertEqual(self.act(claim_id, "paid"), 409)
        claim = self.call("GET", f"/claims/{claim_id}", self.ann)[1]
        self.assertEqual(
            (claim["status"], claim["amount"], claim["member_id"]), ("paid", "12.50", self.member_id)
        )
        self.assertEqual([m["kind"] for m in self.mail("ann@example.org")], ["login", "approved", "paid"])

    def test_rejection_needs_a_reason_and_sends_it(self):
        claim_id = self.claim(self.ann)[1]["id"]
        self.assertEqual(self.act(claim_id, "reject"), 400)
        self.assertEqual(self.act(claim_id, "reject", body={"reason": "No receipt"}), 200)
        self.assertIn("No receipt", self.mail("ann@example.org")[-1]["body"])

    def test_who_may_do_what(self):
        own = self.claim(self.boss)[1]["id"]
        self.assertEqual(self.act(own, "approve"), 403)
        self.assertEqual(self.act(own, "reject", body={"reason": "x"}), 403)
        self.assertEqual(self.call("GET", f"/claims/{own}", self.ann)[0], 404)
        self.assertEqual(self.call("GET", "/claims", self.ann)[1], {"claims": []})
        anns = self.claim(self.ann)[1]["id"]
        self.assertEqual(self.act(anns, "approve", session=self.ann), 403)
        self.assertEqual(self.call("GET", "/claims")[0], 401)
        self.add("bo@example.org", treasurer=True)
        self.assertEqual(self.act(own, "approve", session=self.log_in("bo@example.org")), 200)

    def test_bad_input_is_refused(self):
        for changes in (
            {"amount": 12.5}, {"amount": "0"}, {"amount": "-1"}, {"amount": "1.234"},
            {"amount": "NaN"}, {"description": "  "}, {"description": "\ud800"},
            {"spent_on": "20270109"}, {"spent_on": "2027-02-30"}, {"spent_on": "2027-01-11"},
        ):
            with self.subTest(changes):
                self.assertEqual(self.claim(self.ann, **changes)[0], 400)
        for raw in (b"{", b"[]", b"[" * 50000):
            self.assertEqual(self.call("POST", "/claims", self.ann, raw=raw)[0], 400)
        self.assertEqual(self.call("GET", "/claims/999999999999999999999", self.ann)[0], 404)
        self.assertEqual(self.call("PUT", "/claims", self.ann)[0], 404)

    def test_login_links_and_sessions_expire(self):
        token = self.token("ann@example.org")
        self.assertEqual(self.call("POST", "/login", body={"token": token})[0], 200)
        self.assertEqual(self.call("POST", "/login", body={"token": token})[0], 401)
        late = self.token("ann@example.org")
        self.set_time("2027-01-10T12:30:00Z")
        self.assertEqual(self.call("POST", "/login", body={"token": late})[0], 401)
        self.set_time("2027-02-10T12:00:00Z")
        self.assertEqual(self.call("GET", "/claims", self.ann)[0], 401)

    def test_unknown_address_gets_no_mail(self):
        before = len(self.mail())
        self.assertEqual(self.call("POST", "/login/request", body={"email": "no@example.org"})[0], 200)
        self.assertEqual(len(self.mail()), before)

    def test_logout(self):
        self.assertEqual(self.call("POST", "/logout", self.ann)[0], 200)
        self.assertEqual(self.call("GET", "/claims", self.ann)[0], 401)

    def test_removing_and_restoring_a_member(self):
        claim_id = self.claim(self.ann)[1]["id"]
        pending = self.token("ann@example.org")
        self.assertEqual(self.call("DELETE", f"/members/{self.member_id}", self.boss)[0], 200)
        self.assertEqual(self.call("GET", "/claims", self.ann)[0], 401)
        self.assertEqual(self.call("POST", "/login", body={"token": pending})[0], 401)
        self.assertEqual(self.act(claim_id, "approve"), 200)
        self.assertEqual(self.add("ANN@example.org"), self.member_id)
        self.assertEqual(self.call("DELETE", "/members/1", self.boss)[0], 409)

    def test_data_survives_a_restart(self):
        claim_id = self.claim(self.ann)[1]["id"]
        self.stop(self.process)
        self.start()
        self.assertEqual(self.call("GET", f"/claims/{claim_id}", self.ann)[0], 200)
        self.assertEqual(len(self.call("GET", "/members", self.boss)[1]["members"]), 2)


if __name__ == "__main__":
    unittest.main()
