"""End-to-end tests: start the real server and talk to it.

    python3 -m unittest discover -s tests
"""

import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import unittest
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BOSS = "boss@example.org"


class ServiceTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.data = self.tmp / "data"
        self.data.mkdir()
        self.clock("2027-01-10T12:00:00Z")
        self.start()
        self.addCleanup(self.stop)
        self.boss = self.login(BOSS)

    # --- helpers -----------------------------------------------------------

    def start(self, **env):
        with socket.socket() as probe:
            probe.bind(("127.0.0.1", 0))
            self.port = probe.getsockname()[1]
        self.process = subprocess.Popen(
            [sys.executable, "server.py"], cwd=ROOT,
            env={**os.environ, "PORT": str(self.port), "DATA_DIR": str(self.data),
                 "TREASURER_EMAIL": BOSS, **env},
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        for _ in range(100):
            try:
                if self.call("GET", "/health")[0] == 200:
                    return
            except OSError:
                time.sleep(0.05)
        self.fail("server did not start")

    def stop(self):
        self.process.kill()
        self.process.wait()

    def clock(self, when):
        (self.data / "now.txt").write_text(when)

    def call(self, method, path, body=None, session=None):
        request = urllib.request.Request(
            f"http://127.0.0.1:{self.port}{path}", method=method,
            data=None if body is None else json.dumps(body).encode(),
            headers={"Authorization": f"Bearer {session}"} if session else {},
        )
        try:
            response = urllib.request.urlopen(request, timeout=10)
        except urllib.error.HTTPError as error:
            response = error
        with response:
            raw = response.read().decode()
            is_json = response.headers["Content-Type"] == "application/json"
            return response.status, json.loads(raw) if is_json else raw

    def mails(self, kind=None):
        found = [json.loads(p.read_text()) for p in sorted((self.data / "outbox").glob("*.json"))]
        return [m for m in found if kind in (None, m["kind"])]

    def login(self, email):
        self.assertEqual(self.call("POST", "/login/request", {"email": email})[0], 200)
        token = self.mails("login")[-1]["body"].split("token=")[1].split()[0]
        return self.call("POST", "/login", {"token": token})[1]["session"]

    def member(self, email, **roles):
        status, body = self.call(
            "POST", "/members", {"email": email, "name": email.split("@")[0], **roles}, self.boss)
        self.assertEqual(status, 201, body)
        return self.login(email)

    def claim(self, session, **fields):
        body = {"amount": "5.00", "description": "twine", "spent_on": "2027-01-09", **fields}
        return self.call("POST", "/claims", body, session)

    def act(self, claim_id, action, session, **body):
        return self.call("POST", f"/claims/{claim_id}/{action}", body, session)

    # --- tests -------------------------------------------------------------

    def test_amounts_receipts_mileage_and_duplicates(self):
        member = self.member("ann@example.org")
        for bad in ("3.999", "12,50", "lots", "0", "-5.00", "500.01", 5):
            status, body = self.claim(member, amount=bad)
            self.assertEqual((status, body["field"]), (400, "amount"), bad)
        self.assertEqual(self.claim(member, amount="10.00")[1]["field"], "receipt")
        first = self.claim(member, amount=" £9.5 ")[1]["id"]
        self.assertEqual(first, "2027-001")
        status, body = self.claim(member, amount="9.50", description=" TWINE ")
        self.assertEqual((status, body["duplicate_of"]), (409, first))
        number = self.claim(member, amount=None, miles=24)[1]["id"]
        shown = self.call("GET", f"/claims/{number}", session=member)[1]
        self.assertEqual((shown["amount"], shown["category"]), ("10.80", "travel"))

    def test_two_approvals_then_paid_once(self):
        member = self.member("ann@example.org")
        second = self.member("sec@example.org", treasurer=True)
        number = self.claim(member, amount="150.00", receipt="green tin")[1]["id"]
        self.assertEqual(self.act(number, "approve", self.boss)[0], 200)
        self.assertEqual(self.act(number, "approve", self.boss)[0], 409)
        self.assertEqual(self.mails("approved"), [])
        self.assertEqual(self.act(number, "approve", second)[0], 200)
        self.assertEqual(len(self.mails("approved")), 1)
        with ThreadPoolExecutor(12) as pool:
            results = list(pool.map(
                lambda s: self.act(number, "paid", s, reference="BR1")[0],
                [self.boss, second] * 6))
        self.assertEqual(sorted(results), [200] + [409] * 11)
        self.stop()
        self.start()
        self.assertEqual(len(self.mails("paid")), 1)
        stored = json.loads((self.data / "claims" / f"{number}.json").read_text())
        self.assertEqual(stored["status"], "paid")

    def test_privacy_and_roles(self):
        ann = self.member("ann@example.org")
        bob = self.member("bob@example.org")
        examiner = self.member("eve@example.org", examiner=True)
        number = self.claim(ann)[1]["id"]
        self.assertEqual(self.call("GET", f"/claims/{number}", session=bob),
                         self.call("GET", "/claims/2027-999", session=bob))
        self.assertEqual(self.call("GET", "/claims", session=bob)[1], {"claims": []})
        self.assertEqual(self.act(number, "approve", examiner)[0], 403)
        self.assertEqual(self.claim(examiner)[0], 403)
        self.assertIn("ann,other,2027-01-09,5.00,submitted,,",
                      self.call("GET", "/export/claims.csv", session=examiner)[1])
        self.assertEqual(self.call("DELETE", "/members/1", session=self.boss)[0], 409)

    def test_digest_and_overdue(self):
        member = self.member("ann@example.org")
        number = self.claim(member)[1]["id"]
        self.clock("2027-01-10T17:59:00Z")
        time.sleep(0.6)
        self.assertEqual(self.mails("digest"), [])
        self.clock("2027-01-10T18:00:00Z")
        time.sleep(1)
        self.assertEqual(len(self.mails("digest")), 1)
        self.boss = self.login(BOSS)
        self.act(number, "approve", self.boss)
        self.clock("2027-01-20T18:00:00Z")
        time.sleep(1)
        self.assertEqual(len(self.mails("overdue")), 1)

    def test_failed_mail_is_retried(self):
        member = self.member("ann@example.org")
        number = self.claim(member)[1]["id"]
        outbox = self.data / "outbox"
        outbox.rename(self.tmp / "kept")
        outbox.write_text("in the way")
        self.assertEqual(self.act(number, "approve", self.boss)[0], 200)
        outbox.unlink()
        self.clock("2027-01-10T12:05:00Z")
        time.sleep(1)
        self.assertEqual(len(self.mails("approved")), 1)


if __name__ == "__main__":
    unittest.main()
