"""End-to-end tests against a real server: python3 -m unittest discover tests"""
import json
import os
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
        self.data = Path(temp.name) / "data"
        self.data.mkdir()
        self.clock("2027-01-10T12:00:00Z")
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            self.port = s.getsockname()[1]
        self.start()
        self.boss = self.login(BOSS)

    def start(self, **env):
        self.server = subprocess.Popen(
            [sys.executable, "server.py"], cwd=ROOT, stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            env={**os.environ, "PORT": str(self.port), "DATA_DIR": str(self.data),
                 "TREASURER_EMAIL": BOSS, **env})
        self.addCleanup(self.stop, self.server)
        for _ in range(100):
            try:
                return self.call("GET", "/health")
            except OSError:
                time.sleep(0.05)
        self.fail("server did not start")

    def stop(self, server):
        server.terminate()
        server.wait()

    def clock(self, value):
        (self.data / "now.txt").write_text(value)

    def call(self, method, path, body=None, session=None):
        request = urllib.request.Request(
            f"http://127.0.0.1:{self.port}{path}", method=method,
            data=None if body is None else json.dumps(body).encode(),
            headers={"Authorization": f"Bearer {session}"} if session else {})
        try:
            with urllib.request.urlopen(request, timeout=5) as reply:
                status, raw, kind = reply.status, reply.read(), reply.headers["Content-Type"]
        except urllib.error.HTTPError as error:
            status, raw, kind = error.code, error.read(), error.headers["Content-Type"]
        return status, json.loads(raw) if kind == "application/json" else raw.decode()

    def mails(self, kind, to=None):
        found = [json.loads(p.read_text()) for p in sorted((self.data / "outbox").glob("*.json"))]
        return [m for m in found if m["kind"] == kind and to in (None, m["to"])]

    def token(self, email):
        self.assertEqual(self.call("POST", "/login/request", {"email": email})[0], 200)
        return self.mails("login", email)[-1]["body"].split("token=")[1].split()[0]

    def login(self, email):
        return self.call("POST", "/login", {"token": self.token(email)})[1]["session"]

    def add(self, email, **roles):
        status, body = self.call("POST", "/members", {"email": email, "name": email[:3], **roles},
                                 self.boss)
        self.assertEqual(status, 201, body)
        return body["id"], self.login(email)

    def claim(self, session, amount="5.00", **extra):
        body = {"amount": amount, "description": "compost", "spent_on": "2027-01-09",
                "receipt": "green tin", **extra}
        return self.call("POST", "/claims", body, session)

    def act(self, session, claim_id, action, body=None):
        return self.call("POST", f"/claims/{claim_id}/{action}", body or {}, session)[0]

    def show(self, claim_id):
        return self.call("GET", f"/claims/{claim_id}", session=self.boss)[1]

    def wait_for(self, kind, count):
        deadline = time.time() + 2
        while len(self.mails(kind)) < count and time.time() < deadline:
            time.sleep(0.05)
        self.assertEqual(len(self.mails(kind)), count)

    def test_login_links(self):
        first, second = self.token(BOSS), self.token(BOSS)
        self.assertEqual(self.call("POST", "/login", {"token": first})[0], 401)
        self.assertEqual(self.call("POST", "/login", {"token": second})[0], 200)
        self.assertEqual(self.call("POST", "/login", {"token": second})[0], 401)
        late = self.token(BOSS)
        self.clock("2027-01-10T12:30:00Z")
        self.assertEqual(self.call("POST", "/login", {"token": late})[0], 401)
        self.assertEqual(self.call("POST", "/login/request", {"email": "who@example.org"})[0], 404)

    def test_session_lifetimes_and_logout(self):
        _, ann = self.add("ann@example.org")
        self.clock("2027-01-10T20:00:00Z")
        self.assertEqual(self.call("GET", "/claims", session=self.boss)[0], 401)
        self.assertEqual(self.call("GET", "/claims", session=ann)[0], 200)
        self.assertEqual(self.call("POST", "/logout", {}, ann)[0], 200)
        self.assertEqual(self.call("GET", "/claims", session=ann)[0], 401)

    def test_two_approvals_then_paid(self):
        _, ann = self.add("ann@example.org")
        _, other = self.add("two@example.org", treasurer=True)
        claim_id = self.claim(ann, "100.01")[1]["id"]
        self.assertEqual(self.act(self.boss, claim_id, "approve"), 200)
        self.assertEqual(self.act(self.boss, claim_id, "approve"), 409)
        self.assertEqual(self.show(claim_id)["status"], "submitted")
        self.assertEqual(self.mails("approved"), [])
        self.assertEqual(self.act(other, claim_id, "approve"), 200)
        self.assertEqual(len(self.mails("approved", "ann@example.org")), 1)
        self.assertEqual(self.act(self.boss, claim_id, "paid"), 400)
        self.assertEqual(self.act(self.boss, claim_id, "paid", {"reference": "BR1"}), 200)
        self.assertEqual(self.show(claim_id)["paid_on"], "2027-01-10")
        self.assertEqual(self.act(self.boss, claim_id, "reject", {"reason": "no"}), 409)
        self.assertEqual([s["what"] for s in self.show(claim_id)["history"]],
                         ["submitted", "approved", "approved", "paid"])

    def test_own_claim_and_privacy(self):
        _, ann = self.add("ann@example.org")
        mine = self.claim(self.boss)[1]["id"]
        self.assertEqual(self.act(self.boss, mine, "approve"), 403)
        self.assertEqual(self.call("GET", f"/claims/{mine}", session=ann)[0], 404)
        self.assertEqual(self.call("GET", "/claims", session=ann)[1], {"claims": []})
        self.assertEqual(self.call("GET", "/export/claims.csv", session=ann)[0], 403)

    def test_claim_rules(self):
        self.assertEqual(self.claim(self.boss, "500.01")[0], 400)
        self.assertEqual(self.claim(self.boss, "10.00", receipt="")[0], 400)
        self.assertEqual(self.claim(self.boss, "9.99", receipt="")[0], 201)
        self.assertEqual(self.claim(self.boss, spent_on="2027-01-11")[0], 400)
        self.assertEqual(self.claim(self.boss, spent_on="2026-11-10")[0], 400)
        self.assertEqual(self.claim(self.boss, spent_on="2026-11-11")[0], 201)
        self.assertEqual(self.claim(self.boss, category="yachts")[0], 400)
        status, body = self.claim(self.boss, "9.99")
        self.assertEqual((status, body["duplicate_of"]), (409, 1))
        by_distance = self.call("POST", "/claims", {"miles": "10", "description": "tip run",
                                "spent_on": "2027-01-09"}, self.boss)[1]["id"]
        self.assertEqual(self.show(by_distance)["amount"], "4.50")

    def test_reject_resubmit_withdraw(self):
        _, ann = self.add("ann@example.org")
        claim_id = self.claim(ann)[1]["id"]
        self.assertEqual(self.act(self.boss, claim_id, "reject", {"reason": "wrong sum"}), 200)
        self.clock("2027-06-01T12:00:00Z")
        ann = self.login("ann@example.org")  # months later, the old session has run out
        self.assertEqual(self.act(ann, claim_id, "resubmit", {"amount": "6.00"}), 200)
        self.assertEqual(self.act(ann, claim_id, "withdraw"), 200)
        self.assertEqual(self.act(ann, claim_id, "resubmit"), 409)

    def test_examiner_reads_only(self):
        _, exam = self.add("exa@example.org", examiner=True)
        claim_id = self.claim(self.boss)[1]["id"]
        self.assertEqual(self.claim(exam)[0], 403)
        self.assertEqual(self.act(exam, claim_id, "reject", {"reason": "no"}), 403)
        status, text = self.call("GET", "/export/claims.csv", session=exam)
        self.assertEqual(text.splitlines(), [
            "number,member,category,spent_on,amount,status,paid_on,reference",
            "1,boss,other,2027-01-09,5.00,submitted,,"])

    def test_removal(self):
        ann_id, ann = self.add("ann@example.org")
        claim_id = self.claim(ann)[1]["id"]
        self.assertEqual(self.call("DELETE", "/members/1", session=self.boss)[0], 409)
        self.assertEqual(self.call("DELETE", f"/members/{ann_id}", session=self.boss)[0], 200)
        self.assertEqual(self.call("GET", "/claims", session=ann)[0], 401)
        self.assertEqual(self.act(self.boss, claim_id, "approve"), 200)
        self.assertEqual(len(self.mails("approved", "ann@example.org")), 1)

    def test_settings(self):
        status, body = self.call("PUT", "/settings", {"largest_claim": "600.00"}, self.boss)
        self.assertEqual((status, body["largest_claim"]), (200, "600.00"))
        self.assertEqual(self.claim(self.boss, "550.00")[0], 201)

    def test_digest_and_overdue(self):
        _, ann = self.add("ann@example.org")
        claim_id = self.claim(ann)[1]["id"]
        self.clock("2027-01-10T18:00:00Z")
        self.wait_for("digest", 1)
        self.act(self.login(BOSS), claim_id, "approve")
        self.clock("2027-01-20T17:59:59Z")
        time.sleep(0.6)
        self.assertEqual(self.mails("overdue"), [])
        self.clock("2027-01-20T18:00:00Z")
        self.wait_for("overdue", 1)
        self.clock("2027-02-20T18:00:00Z")
        time.sleep(0.6)
        self.assertEqual((len(self.mails("overdue")), len(self.mails("digest"))), (1, 1))

    def test_mail_command_and_restart(self):
        self.stop(self.server)
        sink = self.data / "sent.jsonl"
        self.start(MAIL_COMMAND=f"(cat; echo) >> '{sink}'")
        before = len(self.mails("login"))
        self.assertEqual(self.call("GET", "/claims", session=self.boss)[0], 200)
        self.call("POST", "/login/request", {"email": BOSS})
        self.assertEqual(json.loads(sink.read_text())["kind"], "login")
        self.assertEqual(len(self.mails("login")), before)


if __name__ == "__main__":
    unittest.main()
