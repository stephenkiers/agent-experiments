"""Runs the real server on a spare port. `python3 -m unittest discover tests`"""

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
BOSS = "boss@example.org"


class ServiceTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.data = Path(temp.name) / "not-yet-there"
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            self.port = sock.getsockname()[1]
        self.start()
        self.set_time("2027-01-10T12:00:00Z")
        self.boss = self.login(BOSS)

    def start(self):
        env = dict(os.environ, PORT=str(self.port), DATA_DIR=str(self.data), TREASURER_EMAIL=BOSS)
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

    def stop(self, process):
        process.terminate()
        process.wait()

    def set_time(self, value):
        (self.data / "now.txt").write_text(value)

    def call(self, method, path, body=None, session=None, raw=None):
        data = raw if raw is not None else None if body is None else json.dumps(body).encode()
        request = urllib.request.Request(f"http://127.0.0.1:{self.port}{path}", data, method=method)
        if session:
            request.add_header("Authorization", f"Bearer {session}")
        try:
            with urllib.request.urlopen(request, timeout=5) as reply:
                return reply.status, json.load(reply)
        except urllib.error.HTTPError as error:
            with error:
                return error.code, json.load(error)

    def mails(self, kind=None, to=None):
        found = [json.loads(p.read_text()) for p in sorted((self.data / "outbox").glob("*.json"))]
        return [m for m in found if kind in (None, m["kind"]) and to in (None, m["to"])]

    def link_token(self, address):
        self.assertEqual(self.call("POST", "/login/request", {"email": address})[0], 200)
        body = self.mails("login", address)[-1]["body"]
        return re.search(r"https://garden\.example/login\?token=(\S+)", body).group(1)

    def login(self, address):
        status, reply = self.call("POST", "/login", {"token": self.link_token(address)})
        self.assertEqual(status, 200)
        return reply["session"]

    def add_member(self, address, treasurer=False):
        body = {"email": address, "name": address.split("@")[0], "treasurer": treasurer}
        status, reply = self.call("POST", "/members", body, self.boss)
        self.assertEqual(status, 201)
        return reply["id"]

    def claim(self, session, **changes):
        body = {"amount": "12.5", "description": "Compost", "spent_on": "2027-01-09", **changes}
        return self.call("POST", "/claims", body, session)

    def act(self, claim_id, action, session, body=None):
        return self.call("POST", f"/claims/{claim_id}/{action}", body or {}, session)[0]

    def test_claim_from_submission_to_payment(self):
        self.add_member("ann@example.org")
        ann = self.login("ann@example.org")
        claim_id = self.claim(ann)[1]["id"]
        self.assertEqual(len(self.mails("new_claim", BOSS)), 1)
        self.assertEqual(self.act(claim_id, "paid", self.boss), 409)
        self.assertEqual(self.act(claim_id, "approve", self.boss), 200)
        self.assertEqual(self.act(claim_id, "approve", self.boss), 409)
        self.assertEqual(self.act(claim_id, "paid", self.boss), 200)
        self.assertEqual(self.act(claim_id, "paid", self.boss), 409)
        claim = self.call("GET", f"/claims/{claim_id}", session=ann)[1]
        self.assertEqual((claim["status"], claim["amount"]), ("paid", "12.50"))
        for kind in ("approved", "paid"):
            self.assertEqual(len(self.mails(kind, "ann@example.org")), 1)

    def test_rejection_needs_a_reason_and_passes_it_on(self):
        self.add_member("ann@example.org")
        claim_id = self.claim(self.login("ann@example.org"))[1]["id"]
        self.assertEqual(self.act(claim_id, "reject", self.boss, {"reason": " "}), 400)
        self.assertEqual(self.act(claim_id, "reject", self.boss, {"reason": "No receipt"}), 200)
        self.assertIn("No receipt", self.mails("rejected")[0]["body"])
        self.assertEqual(self.act(claim_id, "paid", self.boss), 409)

    def test_members_only_see_and_do_what_they_may(self):
        self.add_member("ann@example.org")
        self.add_member("bob@example.org")
        ann, bob = self.login("ann@example.org"), self.login("bob@example.org")
        claim_id = self.claim(ann)[1]["id"]
        self.assertEqual(self.call("GET", "/claims", session=bob)[1], {"claims": []})
        self.assertEqual(self.call("GET", f"/claims/{claim_id}", session=bob)[0], 404)
        self.assertEqual(self.act(claim_id, "approve", ann), 403)
        self.assertEqual(self.call("POST", "/members", {}, ann)[0], 403)
        self.assertEqual(self.call("GET", "/claims")[0], 401)

    def test_nobody_decides_their_own_claim(self):
        claim_id = self.claim(self.boss)[1]["id"]
        self.assertEqual(self.act(claim_id, "approve", self.boss), 403)
        self.add_member("second@example.org", treasurer=True)
        self.assertEqual(self.act(claim_id, "approve", self.login("second@example.org")), 200)

    def test_bad_input_is_refused(self):
        for changes in (
            {"amount": 12.5}, {"amount": "0"}, {"amount": "-1"}, {"amount": "1.234"},
            {"amount": "NaN"}, {"amount": "99999.00"}, {"description": ""},
            {"description": "\ud800"}, {"spent_on": "2027-02-30"}, {"spent_on": "2027-01-12"},
        ):
            with self.subTest(changes=changes):
                self.assertEqual(self.claim(self.boss, **changes)[0], 400)
        for raw in (b"{", b"[]", b"\xff", b"[" * 50000):
            with self.subTest(raw=raw[:5]):
                self.assertEqual(self.call("POST", "/claims", session=self.boss, raw=raw)[0], 400)
        self.assertEqual(self.call("PUT", "/claims", session=self.boss)[0], 405)
        self.assertEqual(self.call("OPTIONS", "/claims")[0], 501)
        self.assertEqual(self.claim(self.boss, extra="ignored")[0], 201)

    def test_links_work_once_and_everything_expires(self):
        token = self.link_token(BOSS)
        self.assertEqual(self.call("POST", "/login", {"token": token})[0], 200)
        self.assertEqual(self.call("POST", "/login", {"token": token})[0], 401)
        token = self.link_token(BOSS)
        self.set_time("2027-01-10T12:30:00Z")
        self.assertEqual(self.call("POST", "/login", {"token": token})[0], 401)
        self.set_time("2027-02-09T12:00:00Z")
        self.assertEqual(self.call("GET", "/claims", session=self.boss)[0], 401)

    def test_login_requests_do_not_reveal_or_flood(self):
        before = len(self.mails())
        self.assertEqual(
            self.call("POST", "/login/request", {"email": "who@example.org"}), (200, {})
        )
        self.assertEqual(len(self.mails()), before)
        for _ in range(8):
            self.call("POST", "/login/request", {"email": BOSS.upper()})
        self.assertEqual(len(self.mails()), before + 5)

    def test_removing_and_restoring_a_member(self):
        ann_id = self.add_member("ann@example.org")
        ann = self.login("ann@example.org")
        claim_id = self.claim(ann)[1]["id"]
        self.assertEqual(self.call("DELETE", f"/members/{ann_id}", session=self.boss)[0], 200)
        self.assertEqual(self.call("GET", "/claims", session=ann)[0], 401)
        self.assertEqual(self.act(claim_id, "approve", self.boss), 200)
        self.assertEqual(self.add_member("Ann@example.org"), ann_id)

    def test_the_last_treasurer_stays(self):
        self.assertEqual(self.call("DELETE", "/members/1", session=self.boss)[0], 409)

    def test_data_survives_a_restart(self):
        claim_id = self.claim(self.boss)[1]["id"]
        self.stop(self.process)
        self.start()
        self.assertEqual(self.call("GET", f"/claims/{claim_id}", session=self.boss)[0], 200)


if __name__ == "__main__":
    unittest.main()
