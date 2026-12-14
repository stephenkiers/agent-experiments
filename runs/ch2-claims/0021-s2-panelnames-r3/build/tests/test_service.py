"""End-to-end tests against a real server. Run: python3 -m unittest"""

import csv
import io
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
    mail_command = None

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        self.data = self.folder / "data"
        self.data.mkdir()
        self.clock("2027-01-10T09:00:00Z")
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            self.port = s.getsockname()[1]
        self.start()
        self.boss = self.login(BOSS)

    # ---- helpers ----

    def start(self):
        env = dict(os.environ, PORT=str(self.port), DATA_DIR=str(self.data), TREASURER_EMAIL=BOSS)
        env.pop("MAIL_COMMAND", None)
        env.pop("SITE_URL", None)
        if self.mail_command:
            env["MAIL_COMMAND"] = self.mail_command.format(folder=shlex.quote(str(self.folder)))
        self.server = subprocess.Popen(
            [sys.executable, "server.py"], cwd=ROOT, env=env,
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        self.addCleanup(self.stop, self.server)
        for _ in range(100):
            try:
                self.call("GET", "/health")
                return
            except OSError:
                time.sleep(0.05)
        self.fail("the server did not start")

    def stop(self, server):
        server.terminate()
        server.wait()

    def clock(self, moment):
        (self.data / "now.txt").write_text(moment)

    def call(self, method, path, body=None, who=None):
        request = urllib.request.Request(
            f"http://127.0.0.1:{self.port}{path}", method=method,
            data=None if body is None else json.dumps(body).encode())
        if who:
            request.add_header("Authorization", f"Bearer {who}")
        try:
            response = urllib.request.urlopen(request, timeout=10)
        except urllib.error.HTTPError as error:
            response = error
        with response:
            text = response.read().decode()
            if response.headers["Content-Type"].startswith("text/csv"):
                return response.status, text
            return response.status, json.loads(text)

    def ok(self, method, path, body=None, who=None):
        status, reply = self.call(method, path, body, who)
        self.assertIn(status, (200, 201), reply)
        return reply

    def mails(self, kind, to=None):
        found = [json.loads(p.read_text()) for p in sorted((self.data / "outbox").glob("*.json"))]
        return [m for m in found if m["kind"] == kind and to in (None, m["to"])]

    def token(self, email):
        self.ok("POST", "/login/request", {"email": email})
        return self.mails("login", email)[-1]["body"].split("token=")[1].split()[0]

    def login(self, email):
        return self.ok("POST", "/login", {"token": self.token(email)})["session"]

    def member(self, email, **extra):
        who = {"email": email, "name": email.split("@")[0], **extra}
        member_id = self.ok("POST", "/members", who, self.boss)["id"]
        return member_id, self.login(email)

    def claim(self, who, **changes):
        body = {"amount": "8.00", "description": "Twine", "spent_on": "2027-01-09", **changes}
        return self.call("POST", "/claims", body, who)

    def show(self, claim_id, who=None):
        return self.ok("GET", f"/claims/{claim_id}", who=who or self.boss)

    def act(self, claim_id, action, who, body=None):
        return self.call("POST", f"/claims/{claim_id}/{action}", body or {}, who)

    def wait_for(self, condition):
        deadline = time.time() + 8
        while not condition():
            self.assertLess(time.time(), deadline, "timed out")
            time.sleep(0.1)


class Claims(ServiceTest):
    def test_whole_life_of_a_claim(self):
        ann_id, ann = self.member("ann@example.org")
        status, reply = self.claim(ann, amount="12.5", receipt="green tin")
        self.assertEqual((201, "2027-001"), (status, reply["id"]))
        self.assertEqual(200, self.act("2027-001", "approve", self.boss)[0])
        self.assertEqual(409, self.act("2027-001", "withdraw", ann)[0])
        self.assertEqual(400, self.act("2027-001", "paid", self.boss)[0])
        status, paid = self.act("2027-001", "paid", self.boss, {"reference": "FP123"})
        self.assertEqual(200, status, paid)
        self.assertEqual(("12.50", "paid", "2027-01-10", "FP123"),
                         (paid["amount"], paid["status"], paid["paid_on"], paid["reference"]))
        self.assertEqual(["submitted", "approved", "paid"], [h["what"] for h in paid["history"]])
        self.assertEqual({"at", "by", "what"}, set(paid["history"][0]))
        self.assertEqual(ann_id, paid["history"][0]["by"])
        self.assertEqual(409, self.act("2027-001", "reject", self.boss, {"reason": "x"})[0])
        self.assertEqual(1, len(self.mails("approved", "ann@example.org")))
        self.assertIn("FP123", self.mails("paid")[0]["body"])
        self.assertEqual({"waiting": "0.00", "owed": "0.00", "paid": "12.50"},
                         self.ok("GET", "/summary", who=self.boss))
        rows = list(csv.reader(io.StringIO(self.ok("GET", "/export/claims.csv?year=2026", who=self.boss))))
        self.assertEqual("number,member,category,spent_on,amount,status,paid_on,reference",
                         ",".join(rows[0]))
        self.assertEqual(["2027-001", "ann", "other", "2027-01-09", "12.50", "paid",
                          "2027-01-10", "FP123"], rows[1])

    def test_submission_rules(self):
        _, ann = self.member("ann@example.org")
        for changes, field in [
            ({"amount": "0"}, "amount"), ({"amount": "1.005"}, "amount"),
            ({"amount": "-1"}, "amount"), ({"amount": "500.01", "receipt": "tin"}, "amount"),
            ({"amount": "10.00"}, "receipt"), ({"miles": 3}, "miles"),
            ({"description": " "}, "description"), ({"spent_on": "2027-01-11"}, "spent_on"),
            ({"spent_on": "2026-11-10"}, "spent_on"), ({"category": "yachts"}, "category"),
        ]:
            status, reply = self.claim(ann, **changes)
            self.assertEqual((400, field), (status, reply.get("field")), changes)
        self.assertEqual(201, self.claim(ann, spent_on="2026-11-11")[0])  # the 60th day
        first = self.claim(ann, description="Big  bag")[1]["id"]
        status, reply = self.claim(ann, description=" big  BAG ")
        self.assertEqual((409, first), (status, reply["duplicate_of"]))
        self.assertEqual(201, self.claim(ann, description="big bag")[0])
        mileage = self.claim(ann, amount=None, miles=100, description="Compost run")[1]["id"]
        self.assertEqual("45.00", self.show(mileage)["amount"])

    def test_two_approvals_and_own_claims(self):
        _, ann = self.member("ann@example.org")
        _, tom = self.member("tom@example.org", treasurer=True)
        claim_id = self.claim(self.boss, amount="100.01", receipt="tin")[1]["id"]
        self.assertEqual(403, self.act(claim_id, "approve", self.boss)[0])
        self.assertEqual("submitted", self.act(claim_id, "approve", tom)[1]["status"])
        self.assertEqual(409, self.act(claim_id, "approve", tom)[0])
        self.assertEqual(404, self.call("GET", f"/claims/{claim_id}", who=ann)[0])
        _, sue = self.member("sue@example.org", treasurer=True)
        done = self.act(claim_id, "approve", sue)[1]
        self.assertEqual("approved", done["status"])
        self.assertEqual(["submitted", "first approval", "approved"],
                         [h["what"] for h in done["history"]])

    def test_reject_and_resubmit(self):
        _, ann = self.member("ann@example.org")
        claim_id = self.claim(ann)[1]["id"]
        self.act(claim_id, "reject", self.boss, {"reason": "wrong amount"})
        self.clock("2027-06-01T09:00:00Z")  # well past the 60 days
        ann = self.login("ann@example.org")
        self.assertEqual("spent_on", self.act(claim_id, "resubmit", ann, {"spent_on": "2026-01-01"})[1]["field"])
        status, claim = self.act(claim_id, "resubmit", ann, {"amount": "9.00"})
        self.assertEqual(200, status, claim)
        self.assertEqual(("submitted", "9.00", "Twine", None),
                         (claim["status"], claim["amount"], claim["description"], claim["rejection_reason"]))


class TimedAndAccounts(ServiceTest):
    def test_digest_and_overdue(self):
        _, ann = self.member("ann@example.org")
        claim_id = self.claim(ann)[1]["id"]
        self.clock("2027-01-10T18:00:00Z")
        self.wait_for(lambda: self.mails("digest", BOSS))
        self.act_as_boss_after("2027-01-11T09:00:00Z", claim_id)
        self.clock("2027-01-21T09:00:00Z")
        self.wait_for(lambda: self.mails("overdue", BOSS))
        time.sleep(1.2)
        self.assertEqual(1, len(self.mails("overdue")))
        self.assertEqual(1, len(self.mails("digest")))

    def act_as_boss_after(self, moment, claim_id):
        self.clock(moment)
        self.boss = self.login(BOSS)
        self.assertEqual(200, self.act(claim_id, "approve", self.boss)[0])

    def test_logging_in(self):
        self.assertEqual(404, self.call("POST", "/login/request", {"email": "no@example.org"})[0])
        self.member("ann@example.org")
        old, new = self.token("ann@example.org"), self.token("ann@example.org")
        self.assertEqual(401, self.call("POST", "/login", {"token": old})[0])
        self.ok("POST", "/login", {"token": new})
        self.assertEqual(401, self.call("POST", "/login", {"token": new})[0])
        late = self.token("ann@example.org")
        self.clock("2027-01-10T09:30:00Z")
        self.assertEqual(401, self.call("POST", "/login", {"token": late})[0])
        self.token("ann@example.org")
        self.assertEqual(429, self.call("POST", "/login/request", {"email": "ann@example.org"})[0])
        self.clock("2027-01-10T17:00:00Z")  # a treasurer's 8 hours are up
        self.assertEqual(401, self.call("GET", "/claims", who=self.boss)[0])

    def test_roles_settings_and_removal(self):
        ann_id, ann = self.member("ann@example.org")
        _, eve = self.member("eve@example.org", examiner=True)
        self.assertEqual(403, self.claim(eve)[0])
        self.ok("GET", "/settings", who=eve)
        self.assertEqual(403, self.call("PUT", "/settings", {"largest_claim": "9.00"}, eve)[0])
        self.assertEqual(403, self.call("GET", "/members", who=eve)[0])
        self.ok("PUT", "/settings", {"largest_claim": "600.00"}, self.boss)
        self.assertIn("500.00", self.mails("settings_change")[0]["body"])
        claim_id = self.claim(ann)[1]["id"]
        self.ok("DELETE", f"/members/{ann_id}", who=self.boss)
        self.assertEqual(401, self.call("GET", "/claims", who=ann)[0])
        self.assertEqual(200, self.act(claim_id, "approve", self.boss)[0])
        self.assertEqual(1, len(self.mails("approved", "ann@example.org")))
        self.assertEqual(ann_id, self.member("ann@example.org")[0])
        boss_id = self.ok("GET", "/members", who=self.boss)["members"][0]["id"]
        self.assertEqual(409, self.call("DELETE", f"/members/{boss_id}", who=self.boss)[0])


class MailCommand(ServiceTest):
    # Fails until the file "up" exists, then appends each message to "sent".
    mail_command = "test -e {folder}/up && cat >> {folder}/sent && echo >> {folder}/sent"

    def login(self, email):
        self.ok("POST", "/login/request", {"email": email})
        (self.folder / "up").touch()
        sent = self.folder / "sent"
        self.wait_for(lambda: sent.exists() and "token=" in sent.read_text())
        message = json.loads(sent.read_text().splitlines()[-1])
        return self.ok("POST", "/login", {"token": message["body"].split("token=")[1].split()[0]})["session"]

    def test_retries_and_leaves_the_outbox_empty(self):
        self.assertTrue(self.boss)
        self.assertFalse(list((self.data / "outbox").glob("*.json")))


if __name__ == "__main__":
    unittest.main()
