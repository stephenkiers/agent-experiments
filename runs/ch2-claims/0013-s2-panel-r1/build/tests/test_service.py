"""Runs the real server and talks to it over HTTP. python3 -m unittest discover tests"""

import json
import os
import shlex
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
    extra_env = {}

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.data = Path(temp.name)
        self.clock("2027-01-09T10:00:00Z")
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            self.port = sock.getsockname()[1]
        env = {**os.environ, "PORT": str(self.port), "DATA_DIR": str(self.data),
               "TREASURER_EMAIL": BOSS, **self.environment()}
        server = subprocess.Popen([sys.executable, "server.py"], cwd=ROOT, env=env,
                                  stderr=subprocess.DEVNULL)
        self.addCleanup(server.wait)
        self.addCleanup(server.terminate)
        for _ in range(200):
            try:
                self.call("GET", "/health")
                break
            except OSError:
                time.sleep(0.05)

    def environment(self):
        return {}

    def clock(self, text):
        partial = self.data / "now.tmp"
        partial.write_text(text)
        partial.replace(self.data / "now.txt")

    def call(self, method, path, body=None, who=None, expect=None):
        headers = {"Authorization": f"Bearer {who}"} if who else {}
        data = None if body is None else json.dumps(body).encode()
        request = urllib.request.Request(f"http://127.0.0.1:{self.port}{path}", data,
                                         headers, method=method)
        try:
            with urllib.request.urlopen(request, timeout=10) as reply:
                status, raw = reply.status, reply.read().decode()
        except urllib.error.HTTPError as error:
            status, raw = error.code, error.read().decode()
        if expect is not None:
            self.assertEqual(status, expect, f"{method} {path}: {raw}")
        return json.loads(raw) if raw.startswith("{") else raw

    def mails(self, kind, to=None):
        found = [json.loads(path.read_text())
                 for path in sorted((self.data / "outbox").glob("*.json"))]
        return [m for m in found if m["kind"] == kind and to in (None, m["to"])]

    def token(self, email):
        self.call("POST", "/login/request", {"email": email}, expect=200)
        return self.mails("login", email)[-1]["body"].split("token=")[1].split()[0]

    def login(self, email):
        return self.call("POST", "/login", {"token": self.token(email)}, expect=200)["session"]

    def add(self, boss, name, **roles):
        email = f"{name}@example.org"
        self.call("POST", "/members", {"email": email, "name": name, **roles}, boss, 201)
        return self.login(email)

    def claim(self, who, expect=201, **fields):
        body = {"amount": "5.00", "description": "twine", "spent_on": "2027-01-08", **fields}
        return self.call("POST", "/claims", body, who, expect)

    def status(self, who, claim_id):
        return self.call("GET", f"/claims/{claim_id}", who=who, expect=200)["status"]


class Claims(ServiceTest):
    def setUp(self):
        super().setUp()
        self.boss = self.login(BOSS)
        self.second = self.add(self.boss, "second", treasurer=True)
        self.ann = self.add(self.boss, "ann")

    def act(self, claim_id, action, who, expect=200, **body):
        return self.call("POST", f"/claims/{claim_id}/{action}", body, who, expect)

    def test_approve_and_pay(self):
        claim_id = self.claim(self.ann)["id"]
        self.act(claim_id, "approve", self.ann, 403)
        self.act(claim_id, "paid", self.boss, 409, reference="x")
        self.act(claim_id, "approve", self.boss)
        self.act(claim_id, "paid", self.boss, 400)
        self.act(claim_id, "paid", self.boss, reference="BACS 1")
        self.act(claim_id, "reject", self.boss, 409, reason="late")
        claim = self.call("GET", f"/claims/{claim_id}", who=self.ann)
        self.assertEqual((claim["status"], claim["paid_on"]), ("paid", "2027-01-09"))
        self.assertEqual([s["what"] for s in claim["history"]],
                         ["submitted", "approved", "paid"])
        self.assertEqual(len(self.mails("approved", "ann@example.org")), 1)
        self.assertEqual(len(self.mails("paid", "ann@example.org")), 1)

    def test_two_approvals_and_own_claims(self):
        big = self.claim(self.ann, amount="100.01", receipt="tin")["id"]
        self.act(big, "approve", self.boss)
        self.act(big, "approve", self.boss, 409)
        self.assertEqual(self.status(self.ann, big), "submitted")
        self.assertEqual(self.mails("approved"), [])
        self.act(big, "approve", self.second)
        self.assertEqual(self.status(self.ann, big), "approved")

        exact = self.claim(self.boss, amount="100.00", receipt="tin")["id"]
        self.act(exact, "approve", self.boss, 403)
        self.act(exact, "approve", self.second)
        self.act(exact, "paid", self.boss, 403, reference="x")
        self.act(exact, "paid", self.second, reference="x")

    def test_limits(self):
        self.claim(self.ann, 400, amount="10.00")
        self.claim(self.ann, amount="9.99")
        self.claim(self.ann, 400, amount="500.01", receipt="tin")
        self.claim(self.ann, 400, amount=5)
        self.claim(self.ann, 400, amount="0.00")
        self.claim(self.ann, 400, spent_on="2027-01-10")
        self.claim(self.ann, description="old enough", spent_on="2026-11-10")
        self.claim(self.ann, 400, description="too old", spent_on="2026-11-09")
        self.claim(self.ann, 400, category="yachts")
        self.call("PUT", "/settings", {"largest_claim": "600.00"}, self.ann, 403)
        self.call("PUT", "/settings", {"largest_claim": "600.00"}, self.boss, 200)
        self.claim(self.ann, amount="500.01", receipt="tin")
        self.assertEqual(len(self.mails("notice", "second@example.org")), 2)

    def test_duplicates_rejection_and_resubmitting(self):
        first = self.claim(self.ann)["id"]
        self.assertEqual(self.claim(self.ann, 409)["duplicate_of"], first)
        self.act(first, "reject", self.boss, 400)
        self.act(first, "reject", self.boss, reason="wrong amount")
        self.clock("2027-04-09T10:00:00Z")  # long past the 60 days
        self.ann = self.login("ann@example.org")
        self.act(first, "resubmit", self.ann, amount="6.00")
        self.act(first, "withdraw", self.ann)
        self.act(first, "resubmit", self.ann, 409)

    def test_privacy_examiner_export_and_removal(self):
        claim_id = self.claim(self.ann)["id"]
        bob = self.add(self.boss, "bob")
        examiner = self.add(self.boss, "eve", examiner=True)
        self.call("GET", f"/claims/{claim_id}", who=bob, expect=404)
        self.assertEqual(self.call("GET", "/claims", who=bob)["claims"], [])
        self.assertEqual(len(self.call("GET", "/claims", who=examiner)["claims"]), 1)
        self.claim(examiner, 403)
        self.act(claim_id, "approve", examiner, 403)
        self.call("GET", "/export/claims.csv", who=bob, expect=403)

        ann_id = self.call("GET", f"/claims/{claim_id}", who=self.boss)["member_id"]
        self.call("DELETE", f"/members/{ann_id}", who=self.boss, expect=200)
        self.call("GET", "/claims", who=self.ann, expect=401)
        self.call("POST", "/login/request", {"email": "ann@example.org"}, expect=404)
        self.act(claim_id, "approve", self.boss)
        self.assertEqual(len(self.mails("approved", "ann@example.org")), 1)
        rows = self.call("GET", "/export/claims.csv", who=examiner).splitlines()
        self.assertEqual(rows, [
            "number,member,category,spent_on,amount,status,paid_on,reference",
            f"{claim_id},ann,other,2027-01-08,5.00,approved,,"])

    def test_last_treasurer_stays(self):
        ids = {m["email"]: m["id"]
               for m in self.call("GET", "/members", who=self.boss)["members"]}
        self.call("DELETE", f"/members/{ids['second@example.org']}", who=self.boss, expect=200)
        self.call("DELETE", f"/members/{ids[BOSS]}", who=self.boss, expect=409)
        self.call("PATCH", f"/members/{ids[BOSS]}", {"treasurer": False}, self.boss, 409)

    def test_links_and_sessions(self):
        old = self.token("ann@example.org")
        new = self.token("ann@example.org")
        self.call("POST", "/login", {"token": old}, expect=401)
        self.call("POST", "/login", {"token": new}, expect=200)
        self.call("POST", "/login", {"token": new}, expect=401)
        stale = self.token("ann@example.org")
        self.clock("2027-01-09T18:00:01Z")
        self.call("POST", "/login", {"token": stale}, expect=401)
        self.call("GET", "/claims", who=self.boss, expect=401)
        self.call("GET", "/claims", who=self.ann, expect=200)
        self.call("POST", "/logout", {}, self.ann, 200)
        self.call("GET", "/claims", who=self.ann, expect=401)

    def test_timed_mail(self):
        paid_late = self.claim(self.ann)["id"]
        self.claim(self.ann, description="still waiting")
        self.act(paid_late, "approve", self.boss)
        self.clock("2027-01-09T18:00:00Z")
        time.sleep(1)
        self.assertEqual(len(self.mails("digest", BOSS)), 1)
        self.assertIn("still waiting", self.mails("digest", BOSS)[0]["body"])
        self.clock("2027-01-19T10:00:00Z")
        time.sleep(1)
        self.assertEqual(len(self.mails("overdue", BOSS)), 1)
        self.assertEqual(len(self.mails("overdue", "second@example.org")), 1)
        self.assertEqual(self.mails("overdue", "ann@example.org"), [])
        self.clock("2027-01-20T18:00:00Z")
        time.sleep(1)
        self.assertEqual(len(self.mails("overdue", BOSS)), 1)
        self.assertEqual(len(self.mails("digest", BOSS)), 3)


class MailCommand(ServiceTest):
    def environment(self):
        script = "import sys; open(sys.argv[1], 'a').write(sys.stdin.read() + '\\n')"
        return {"MAIL_COMMAND": shlex.join(
            [sys.executable, "-c", script, str(self.data / "sent")])}

    def test_mail_goes_to_the_command_only(self):
        self.call("POST", "/login/request", {"email": BOSS}, expect=200)
        for _ in range(100):
            if (self.data / "sent").exists() and (self.data / "sent").read_text().strip():
                break
            time.sleep(0.05)
        self.assertEqual(json.loads((self.data / "sent").read_text())["kind"], "login")
        self.assertFalse((self.data / "outbox").exists())


if __name__ == "__main__":
    unittest.main()
