"""End-to-end tests: start the real server and talk to it over HTTP.

    python3 -m unittest discover tests
"""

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
    mail_command = None

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.temp = Path(temp.name)
        self.data = self.temp / "data"
        self.data.mkdir()
        self.clock("2027-01-10T12:00:00Z")
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            self.port = sock.getsockname()[1]
        self.start()
        self.addCleanup(self.stop)
        self.boss = self.login(BOSS)

    # --- helpers -----------------------------------------------------------

    def start(self):
        env = {**os.environ, "PORT": str(self.port), "DATA_DIR": str(self.data),
               "TREASURER_EMAIL": BOSS}
        env.pop("MAIL_COMMAND", None)
        if self.mail_command:
            env["MAIL_COMMAND"] = self.mail_command.format(temp=self.temp)
        self.process = subprocess.Popen(
            [sys.executable, "server.py"], cwd=ROOT, env=env,
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        for _ in range(100):
            try:
                if self.call("GET", "/health")[0] == 200:
                    return
            except OSError:
                time.sleep(0.05)
        self.fail("server did not start")

    def stop(self):
        self.process.terminate()
        self.process.wait()

    def clock(self, text):
        temp = self.data / "now.tmp"
        temp.write_text(text)
        temp.replace(self.data / "now.txt")

    def call(self, method, path, body=None, session=None):
        request = urllib.request.Request(
            f"http://127.0.0.1:{self.port}{path}", method=method,
            data=None if body is None else json.dumps(body).encode())
        if session:
            request.add_header("Authorization", f"Bearer {session}")
        try:
            with urllib.request.urlopen(request, timeout=5) as response:
                status, raw, kind = response.status, response.read(), response.headers["Content-Type"]
        except urllib.error.HTTPError as error:
            with error:
                status, raw, kind = error.code, error.read(), error.headers["Content-Type"]
        text = raw.decode()
        return status, json.loads(text) if "json" in kind else text

    def ok(self, method, path, body=None, session=None):
        status, reply = self.call(method, path, body, session)
        self.assertIn(status, (200, 201), reply)
        return reply

    def mails(self, kind=None, to=None):
        found = [json.loads(p.read_text()) for p in sorted((self.data / "outbox").glob("*.json"))]
        return [m for m in found if kind in (None, m["kind"]) and to in (None, m["to"])]

    def token(self, email):
        self.ok("POST", "/login/request", {"email": email})
        return re.search(r"token=(\S+)", self.mails("login", email)[-1]["body"]).group(1)

    def login(self, email):
        return self.ok("POST", "/login", {"token": self.token(email)})["session"]

    def member(self, name, **roles):
        email = f"{name}@example.org"
        member_id = self.ok("POST", "/members", {"email": email, "name": name, **roles}, self.boss)["id"]
        return member_id, self.login(email)

    def claim(self, session, **fields):
        body = {"amount": "5.00", "description": "twine", "spent_on": "2027-01-09", **fields}
        return self.call("POST", "/claims", body, session)

    def new_claim(self, session, **fields):
        status, reply = self.claim(session, **fields)
        self.assertEqual(status, 201, reply)
        return reply["id"]

    def act(self, claim_id, action, session, body=None):
        return self.call("POST", f"/claims/{claim_id}/{action}", body or {}, session)

    def get(self, claim_id, session=None):
        return self.ok("GET", f"/claims/{claim_id}", session=session or self.boss)


class LoginTests(ServiceTest):
    def test_unknown_address_is_told(self):
        status, reply = self.call("POST", "/login/request", {"email": "no@example.org"})
        self.assertEqual(status, 404)
        self.assertIn("treasurer", reply["error"])

    def test_only_newest_link_works_once_for_thirty_minutes(self):
        old, new = self.token(BOSS), self.token(BOSS)
        self.assertEqual(self.call("POST", "/login", {"token": old})[0], 401)
        self.ok("POST", "/login", {"token": new})
        self.assertEqual(self.call("POST", "/login", {"token": new})[0], 401)
        late = self.token(BOSS)
        self.clock("2027-01-10T12:30:00Z")
        self.assertEqual(self.call("POST", "/login", {"token": late})[0], 401)

    def test_five_links_an_hour(self):
        for _ in range(4):  # setUp used one
            self.token(BOSS)
        self.assertEqual(self.call("POST", "/login/request", {"email": BOSS})[0], 429)
        self.assertEqual(len(self.mails("login")), 5)

    def test_session_lengths_and_logout(self):
        _, ann = self.member("ann")
        self.clock("2027-01-10T20:00:00Z")
        self.assertEqual(self.call("GET", "/claims", session=self.boss)[0], 401)
        self.ok("GET", "/claims", session=ann)
        self.ok("POST", "/logout", {}, ann)
        self.assertEqual(self.call("GET", "/claims", session=ann)[0], 401)


class ClaimTests(ServiceTest):
    def test_amounts_receipts_and_limits(self):
        _, ann = self.member("ann")
        claim_id = self.new_claim(ann, amount=" £12.5 ", receipt="green tin")
        self.assertEqual(self.get(claim_id)["amount"], "12.50")
        for bad in ({"amount": "1,00"}, {"amount": "1.005"}, {"amount": 5}, {"amount": "0"},
                    {"amount": "10.00"}, {"amount": "10.00", "receipt": "  "},
                    {"amount": "500.01", "receipt": "tin"}, {"description": "x" * 141},
                    {"spent_on": "2027-01-11"}, {"spent_on": "2026-11-10"},
                    {"category": "boats"}, {"miles": 3}):
            self.assertEqual(self.claim(ann, **bad)[0], 400, bad)
        self.new_claim(ann, spent_on="2026-11-11")  # the 60th day
        self.assertEqual(self.get(self.new_claim(ann, category="TOOLS"))["category"], "tools")

    def test_mileage(self):
        _, ann = self.member("ann")
        body = {"miles": 30, "description": "trip", "spent_on": "2027-01-09"}
        claim_id = self.ok("POST", "/claims", body, ann)["id"]
        self.assertEqual(self.get(claim_id)["amount"], "13.50")
        self.assertEqual(self.call("POST", "/claims", {**body, "miles": 1.5}, ann)[0], 400)

    def test_duplicates(self):
        _, ann = self.member("ann")
        first = self.new_claim(ann)
        status, reply = self.claim(ann, description="  TWINE ")
        self.assertEqual((status, reply["duplicate_of"]), (409, first))
        self.act(first, "withdraw", ann)
        self.new_claim(ann)

    def test_two_approvals_and_payment(self):
        _, ann = self.member("ann")
        _, sam = self.member("sam", treasurer=True)
        claim_id = self.new_claim(ann, amount="100.01", receipt="tin")
        self.assertEqual(self.act(claim_id, "approve", self.boss)[0], 200)
        self.assertEqual(self.act(claim_id, "approve", self.boss)[0], 409)
        self.assertEqual(self.get(claim_id)["status"], "submitted")
        self.assertEqual(self.mails("approved"), [])
        self.act(claim_id, "approve", sam)
        self.assertEqual(self.get(claim_id)["status"], "approved")
        self.assertEqual(len(self.mails("approved", "ann@example.org")), 1)
        self.assertEqual(self.act(claim_id, "paid", self.boss)[0], 400)
        self.assertEqual(self.act(claim_id, "paid", self.boss, {"reference": "BR1"})[0], 200)
        self.assertEqual(self.get(claim_id)["paid_on"], "2027-01-10")
        self.assertEqual(self.act(claim_id, "reject", sam, {"reason": "no"})[0], 409)
        self.assertEqual([h["what"] for h in self.get(claim_id)["history"]],
                         ["submitted", "approved", "approved", "paid"])
        self.assertIn("BR1", self.mails("paid")[0]["body"])

    def test_own_claims(self):
        own = self.new_claim(self.boss)
        self.assertEqual(self.act(own, "approve", self.boss)[0], 403)
        self.assertEqual(self.act(own, "reject", self.boss, {"reason": "x"})[0], 403)

    def test_reject_and_resubmit_keeps_number(self):
        _, ann = self.member("ann")
        claim_id = self.new_claim(ann, spent_on="2026-11-11")
        self.assertEqual(self.act(claim_id, "reject", self.boss)[0], 400)
        self.act(claim_id, "reject", self.boss, {"reason": "wrong"})
        self.assertIn("wrong", self.mails("rejected")[0]["body"])
        self.clock("2027-03-10T12:00:00Z")
        ann = self.login("ann@example.org")
        self.assertEqual(self.act(claim_id, "resubmit", ann, {"amount": "6"})[0], 200)
        claim = self.get(claim_id, ann)
        self.assertEqual((claim["id"], claim["amount"], claim["description"], claim["status"]),
                         (claim_id, "6.00", "twine", "submitted"))

    def test_privacy_and_examiner(self):
        _, ann = self.member("ann")
        _, bob = self.member("bob")
        _, eve = self.member("eve", examiner=True)
        claim_id = self.new_claim(ann)
        self.assertEqual(self.call("GET", f"/claims/{claim_id}", session=bob)[0], 404)
        self.assertEqual(self.ok("GET", "/claims", session=bob)["claims"], [])
        self.get(claim_id, eve)
        self.assertEqual(self.claim(eve)[0], 403)
        self.assertEqual(self.act(claim_id, "approve", eve)[0], 403)
        self.assertEqual(self.call("GET", "/members", session=eve)[0], 403)
        self.ok("GET", "/export/claims.csv", session=eve)
        self.assertEqual(self.call("GET", "/export/claims.csv", session=ann)[0], 403)

    def test_export(self):
        member_id, ann = self.member("ann")
        self.ok("PATCH", f"/members/{member_id}", {"name": "=cmd"}, self.boss)
        self.new_claim(ann)
        self.assertEqual(self.ok("GET", "/export/claims.csv", session=self.boss).splitlines(), [
            "number,member,category,spent_on,amount,status,paid_on,reference",
            "1,'=cmd,other,2027-01-09,5.00,submitted,,"])


class MemberTests(ServiceTest):
    def test_removal_and_return(self):
        member_id, ann = self.member("ann")
        claim_id = self.new_claim(ann)
        self.ok("DELETE", f"/members/{member_id}", session=self.boss)
        self.assertEqual(self.call("GET", "/claims", session=ann)[0], 401)
        self.act(claim_id, "approve", self.boss)
        self.assertEqual(len(self.mails("approved", "ann@example.org")), 1)
        self.assertEqual(self.member("ann")[0], member_id)

    def test_last_treasurer_stays_and_first_does_not_return(self):
        boss_id = self.ok("GET", "/members", session=self.boss)["members"][0]["id"]
        self.assertEqual(self.call("DELETE", f"/members/{boss_id}", session=self.boss)[0], 409)
        _, sam = self.member("sam", treasurer=True)
        self.ok("DELETE", f"/members/{boss_id}", session=sam)
        self.stop()
        self.start()
        self.assertEqual(self.call("POST", "/login/request", {"email": BOSS})[0], 404)

    def test_settings(self):
        _, ann = self.member("ann")
        self.assertEqual(self.call("PUT", "/settings", {"largest_claim": "9"}, ann)[0], 403)
        self.ok("PUT", "/settings", {"largest_claim": "4.00"}, self.boss)
        self.assertEqual(self.claim(ann)[0], 400)
        self.assertIn("500.00 -> 4.00", self.mails("settings", BOSS)[0]["body"])


class TimedTests(ServiceTest):
    def wait_for(self, kind, count):
        for _ in range(40):
            if len(self.mails(kind)) >= count:
                break
            time.sleep(0.05)
        time.sleep(0.6)
        self.assertEqual(len(self.mails(kind)), count)

    def test_digest_once_at_six_uk_time(self):
        _, ann = self.member("ann")
        self.new_claim(ann)
        self.clock("2027-07-10T16:59:00Z")  # 17:59 in summer
        self.wait_for("digest", 0)
        self.clock("2027-07-10T17:00:00Z")
        self.wait_for("digest", 1)

    def test_overdue_once_after_ten_days(self):
        _, ann = self.member("ann")
        claim_id = self.new_claim(ann)
        self.act(claim_id, "approve", self.boss)
        self.clock("2027-01-20T11:59:59Z")
        self.wait_for("overdue", 0)
        self.clock("2027-01-20T12:00:00Z")
        self.wait_for("overdue", 1)
        self.clock("2027-02-20T12:00:00Z")
        self.wait_for("overdue", 1)


class MailCommandTests(ServiceTest):
    # Fails the first time it is run, then appends each mail to a file.
    mail_command = ("if [ -e {temp}/tried ]; then cat >> {temp}/sent; echo >> {temp}/sent; "
                    "else touch {temp}/tried; exit 1; fi")

    def setUp(self):
        self._sent = []
        super().setUp()

    def mails(self, kind=None, to=None):
        path = self.temp / "sent"
        for _ in range(80):
            lines = path.read_text().splitlines() if path.exists() else []
            if len(lines) > len(self._sent):
                break
            time.sleep(0.05)
        self._sent = [json.loads(line) for line in lines]
        return [m for m in self._sent if kind in (None, m["kind"]) and to in (None, m["to"])]

    def test_retries_and_leaves_outbox_alone(self):
        self.assertEqual(len(self.mails("login")), 1)
        self.assertFalse((self.data / "outbox").exists())


if __name__ == "__main__":
    unittest.main()
