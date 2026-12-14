"""End-to-end tests: start the real server and talk to it over HTTP."""
import glob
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

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TREASURER = "treasurer@example.org"


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class ServiceTest(unittest.TestCase):
    def setUp(self):
        self.data = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.data, True)
        self.clock("2027-01-10T12:00:00Z")
        self.env = {}
        self.start()
        self.addCleanup(self.stop)
        self.boss = self.login(TREASURER)

    # ---- helpers ----
    def start(self):
        self.port = free_port()
        env = dict(os.environ, PORT=str(self.port), DATA_DIR=self.data,
                   TREASURER_EMAIL=TREASURER, **self.env)
        self.process = subprocess.Popen(
            [sys.executable, os.path.join(ROOT, "server.py")], env=env,
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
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

    def clock(self, now):
        with open(os.path.join(self.data, "now.txt"), "w") as handle:
            handle.write(now)

    def call(self, method, path, body=None, session=None):
        request = urllib.request.Request(
            f"http://127.0.0.1:{self.port}{path}", method=method,
            data=None if body is None else json.dumps(body).encode())
        if session:
            request.add_header("Authorization", "Bearer " + session)
        try:
            with urllib.request.urlopen(request, timeout=10) as reply:
                status, raw, kind = reply.status, reply.read(), reply.headers["Content-Type"]
        except urllib.error.HTTPError as error:
            status, raw, kind = error.code, error.read(), error.headers["Content-Type"]
        return status, raw.decode() if "csv" in kind else json.loads(raw)

    def mails(self, kind=None):
        found = []
        for path in sorted(glob.glob(os.path.join(self.data, "outbox", "*.json"))):
            with open(path) as handle:
                found.append(json.load(handle))
        return [m for m in found if kind in (None, m["kind"])]

    def token(self, email):
        self.assertEqual(self.call("POST", "/login/request", {"email": email})[0], 200)
        body = [m for m in self.mails("login") if m["to"] == email][-1]["body"]
        return body.split("login?token=")[1].split()[0]

    def login(self, email):
        status, reply = self.call("POST", "/login", {"token": self.token(email)})
        self.assertEqual(status, 200, reply)
        return reply["session"]

    def member(self, email, **roles):
        status, reply = self.call("POST", "/members", {"email": email, "name": email.split("@")[0],
                                                       **roles}, self.boss)
        self.assertEqual(status, 201, reply)
        return self.login(email)

    def claim(self, session, expect=201, **fields):
        body = {"amount": "5.00", "description": "twine", "spent_on": "2027-01-09", **fields}
        status, reply = self.call("POST", "/claims", body, session)
        self.assertEqual(status, expect, reply)
        return reply.get("id", reply)

    def act(self, session, claim_id, action, expect=200, **body):
        status, reply = self.call("POST", f"/claims/{claim_id}/{action}", body, session)
        self.assertEqual(status, expect, reply)
        return reply

    def show(self, claim_id, session=None):
        return self.call("GET", f"/claims/{claim_id}", session=session or self.boss)[1]

    # ---- tests ----
    def test_login_links(self):
        first, second = self.token(TREASURER), self.token(TREASURER)
        self.assertEqual(self.call("POST", "/login", {"token": first})[1]["field"], "token")
        self.assertEqual(self.call("POST", "/login", {"token": second})[0], 200)
        self.assertEqual(self.call("POST", "/login", {"token": second})[0], 401)
        late = self.token(TREASURER)
        self.clock("2027-01-10T12:31:00Z")
        self.assertEqual(self.call("POST", "/login", {"token": late})[0], 401)
        self.assertEqual(self.call("POST", "/login/request", {"email": "no@x.org"})[0], 404)

    def test_sessions(self):
        member = self.member("ann@example.org")
        self.clock("2027-01-10T20:05:00Z")
        self.assertEqual(self.call("GET", "/claims", session=self.boss)[0], 401)
        self.assertEqual(self.call("GET", "/claims", session=member)[0], 200)
        self.call("POST", "/logout", session=member)
        self.assertEqual(self.call("GET", "/claims", session=member)[0], 401)

    def test_validation(self):
        ann = self.member("ann@example.org")
        for field, value in [("amount", "3.999"), ("amount", "12,50"), ("amount", "0"),
                             ("amount", "-5.00"), ("amount", "500.01"), ("amount", 5),
                             ("description", " "), ("description", "x" * 141),
                             ("spent_on", "9 Jan"), ("spent_on", "2027-01-12"),
                             ("spent_on", "2026-11-09"), ("category", "boats")]:
            reply = self.claim(ann, 400, **{"receipt": "tin", field: value})
            self.assertEqual(reply["field"], field, reply)
        self.assertEqual(self.claim(ann, 400, amount="10.00")["field"], "receipt")
        self.assertEqual(self.claim(ann, 400, miles=3)["field"], "miles")
        self.assertEqual(self.claim(ann, 400, amount=None, miles=2.5)["field"], "miles")
        first = self.claim(ann, amount=" £12.5 ", receipt="tin", spent_on="2026-11-11")
        self.assertEqual(first, "2027-001")
        self.assertEqual(self.show(first)["amount"], "12.50")
        trip = self.show(self.claim(ann, amount=None, miles=24))
        self.assertEqual((trip["amount"], trip["category"]), ("10.80", "travel"))
        again = self.claim(ann, 409, amount="12.50", receipt="x", spent_on="2026-11-11",
                           description=" TWINE")
        self.assertEqual(again["duplicate_of"], first)

    def test_privacy_and_roles(self):
        ann, bob = self.member("ann@example.org"), self.member("bob@example.org")
        eve = self.member("eve@example.org", examiner=True)
        number = self.claim(ann)
        missing = self.call("GET", "/claims/2027-999", session=bob)
        self.assertEqual(self.call("GET", f"/claims/{number}", session=bob), missing)
        self.assertEqual(missing[0], 404)
        self.act(bob, number, "withdraw", 404)
        self.act(ann, number, "approve", 403)
        self.act(eve, number, "approve", 403)
        self.claim(eve, 403)
        self.assertEqual(len(self.call("GET", "/claims", session=eve)[1]["claims"]), 1)
        self.assertEqual(self.call("GET", "/claims", session=bob)[1]["claims"], [])
        self.assertEqual(self.call("GET", "/summary", session=ann)[0], 403)
        self.assertEqual(self.call("GET", "/export/claims.csv", session=eve)[0], 200)
        self.assertEqual(self.call("DELETE", "/members/1", session=self.boss)[0], 409)

    def test_two_approvals_reject_resubmit_and_pay(self):
        second = self.member("sam@example.org", treasurer=True)
        ann = self.member("ann@example.org")
        number = self.claim(ann, amount="150", receipt="tin")
        self.act(self.boss, number, "approve")
        self.act(self.boss, number, "approve", 409)
        self.assertEqual((self.show(number)["status"], self.mails("approved")), ("submitted", []))
        self.act(second, number, "approve")
        self.assertIn(f"{number} (£150.00)", self.mails("approved")[0]["subject"])
        self.act(second, number, "reject", 400, reason="  ")
        self.act(second, number, "reject", reason="Wrong total")
        self.assertIn("Wrong total", self.mails("rejected")[0]["body"])
        self.clock("2027-06-01T12:00:00Z")
        ann, self.boss = self.login("ann@example.org"), self.login(TREASURER)
        self.act(ann, number, "resubmit", amount="90.00")
        self.act(self.boss, number, "approve")
        self.act(self.boss, number, "paid", 400)
        self.act(self.boss, number, "paid", reference="BR1", paid_on="2027-05-30")
        self.act(self.boss, number, "reject", 409, reason="late")
        self.assertIn("BR1", self.mails("paid")[0]["body"])
        self.assertEqual([h["what"] for h in self.show(number)["history"]],
                         ["submitted", "first approval", "approved", "rejected",
                          "resubmitted", "approved", "paid"])
        summary = self.call("GET", "/summary", session=self.boss)[1]
        self.assertEqual(summary, {"waiting": "0.00", "owed": "0.00", "paid": "90.00"})
        csv = self.call("GET", "/export/claims.csv", session=self.boss)[1].splitlines()
        self.assertEqual(csv[1], f"{number},ann,other,2027-01-09,90.00,paid,2027-05-30,BR1")

    def test_digest_and_overdue(self):
        number = self.claim(self.member("ann@example.org"))
        self.clock("2027-01-10T17:59:00Z")
        time.sleep(1.2)
        self.assertEqual(self.mails("digest"), [])
        self.clock("2027-01-10T18:00:00Z")
        time.sleep(1.5)
        self.assertEqual(len(self.mails("digest")), 1)
        self.assertIn(number, self.mails("digest")[0]["body"])
        self.boss = self.login(TREASURER)
        self.act(self.boss, number, "approve")
        self.clock("2027-01-20T17:59:00Z")
        time.sleep(1.2)
        self.assertEqual(self.mails("overdue"), [])
        self.clock("2027-01-20T18:00:00Z")
        time.sleep(1.5)
        self.clock("2027-01-22T19:00:00Z")
        time.sleep(1.2)
        self.assertEqual([m["to"] for m in self.mails("overdue")], [TREASURER])
        self.assertEqual(len(self.mails("digest")), 1)

    def test_paying_once_and_surviving_a_kill(self):
        second = self.member("sam@example.org", treasurer=True)
        number = self.claim(self.member("ann@example.org"))
        other = self.claim(second, description="hose")
        self.act(second, other, "approve", 403)
        self.act(self.boss, number, "approve")
        with ThreadPoolExecutor(12) as pool:
            replies = list(pool.map(lambda s: self.call(
                "POST", f"/claims/{number}/paid", {"reference": "R"}, s)[0],
                [self.boss, second] * 6))
        self.assertEqual(sorted(replies), [200] + [409] * 11)
        self.assertEqual(len(self.mails("paid")), 1)
        self.stop()
        self.start()
        self.assertEqual(self.show(number)["status"], "paid")
        self.assertEqual(self.show(other)["status"], "submitted")
        with open(os.path.join(self.data, "claims", number + ".json")) as handle:
            self.assertEqual(json.load(handle)["status"], "paid")

    def test_failed_mail_waits_and_goes_once(self):
        number = self.claim(self.member("ann@example.org"))
        outbox = os.path.join(self.data, "outbox")
        os.rename(outbox, outbox + ".away")
        open(outbox, "w").close()
        self.act(self.boss, number, "approve")
        self.stop()
        self.start()
        os.remove(outbox)
        self.clock("2027-01-10T12:05:00Z")
        time.sleep(1.5)
        self.assertEqual(len(self.mails("approved")), 1)

    def test_settings_and_mail_command(self):
        self.assertEqual(self.call("PUT", "/settings", {"receipt_from": "50", "largest_claim": "x"},
                                   self.boss)[0], 400)
        self.call("PUT", "/settings", {"receipt_from": "50.00"}, self.boss)
        log = os.path.join(self.data, "sent.log")
        self.stop()
        self.env = {"MAIL_COMMAND": f"cat >> '{log}'"}
        self.start()
        self.assertEqual(self.call("GET", "/settings", session=self.boss)[1]["receipt_from"],
                         "50.00")
        before = len(self.mails())
        self.claim(self.boss, amount="25")
        self.call("POST", "/login/request", {"email": TREASURER})
        with open(log) as handle:
            self.assertEqual(json.loads(handle.read())["kind"], "login")
        self.assertEqual(len(self.mails()), before)


if __name__ == "__main__":
    unittest.main()
