"""End-to-end tests: each starts a real server. Run: python3 -m unittest discover tests"""

import csv
import io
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

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BOSS = "boss@example.org"


class ServiceTest(unittest.TestCase):
    extra_env = {}

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.data = os.path.join(folder.name, "data")
        os.makedirs(self.data)
        self.set_time("2027-03-01T09:00:00Z")
        self.start()
        self.boss = self.login(BOSS)

    def start(self):
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            self.port = sock.getsockname()[1]
        env = {**os.environ, "PORT": str(self.port), "DATA_DIR": self.data,
               "TREASURER_EMAIL": BOSS, **self.extra_env}
        self.server = subprocess.Popen(
            [sys.executable, "server.py"], cwd=ROOT, env=env, stderr=subprocess.DEVNULL)
        self.addCleanup(self.stop, self.server)
        for _ in range(100):
            try:
                if self.call("GET", "/health")[0] == 200:
                    return
            except OSError:
                time.sleep(0.05)
        self.fail("server did not start")

    def stop(self, server):
        server.terminate()
        server.wait()

    def set_time(self, moment):
        with open(os.path.join(self.data, "now.txt"), "w") as file:
            file.write(moment)

    def call(self, method, path, body=None, session=None):
        headers = {"Authorization": f"Bearer {session}"} if session else {}
        data = None if body is None else json.dumps(body).encode()
        request = urllib.request.Request(
            f"http://127.0.0.1:{self.port}{path}", data=data, method=method, headers=headers)
        try:
            response = urllib.request.urlopen(request, timeout=10)
        except urllib.error.HTTPError as error:
            response = error
        with response:
            text = response.read().decode()
            if response.headers["Content-Type"].startswith("text/csv"):
                return response.status, text
            return response.status, json.loads(text)

    def mails(self, kind=None, to=None):
        folder = os.path.join(self.data, "outbox")
        found = []
        for name in sorted(os.listdir(folder)) if os.path.isdir(folder) else []:
            if name.endswith(".json"):
                with open(os.path.join(folder, name)) as file:
                    found.append(json.load(file))
        return [m for m in found
                if kind in (None, m["kind"]) and to in (None, m["to"])]

    def login(self, email):
        self.assertEqual(self.call("POST", "/login/request", {"email": email})[0], 200)
        token = re.search(r"token=(\S+)", self.mails("login", email)[-1]["body"])[1]
        status, reply = self.call("POST", "/login", {"token": token})
        self.assertEqual(status, 200)
        return reply["session"]

    def add(self, email, **roles):
        status, reply = self.call(
            "POST", "/members", {"email": email, "name": email.split("@")[0], **roles}, self.boss)
        self.assertEqual(status, 201, reply)
        return self.login(email)

    def claim(self, session, **changes):
        body = {"amount": "5.00", "description": "Twine", "spent_on": "2027-02-20", **changes}
        return self.call("POST", "/claims", body, session)

    def act(self, claim_id, action, session, **body):
        return self.call("POST", f"/claims/{claim_id}/{action}", body, session)


class ClaimTests(ServiceTest):
    def test_approve_and_pay(self):
        ann = self.add("ann@example.org")
        self.assertEqual(self.claim(ann), (201, {"id": "2027-001"}))
        self.assertEqual(self.act("2027-001", "paid", self.boss, reference="X")[0], 409)
        self.assertEqual(self.act("2027-001", "approve", ann)[0], 403)
        self.assertEqual(self.act("2027-001", "approve", self.boss)[1]["status"], "approved")
        self.assertEqual(self.act("2027-001", "paid", self.boss)[1]["field"], "reference")
        status, paid = self.act("2027-001", "paid", self.boss, reference="BACS 1")
        self.assertEqual((status, paid["paid_on"]), (200, "2027-03-01"))
        self.assertEqual([h["what"] for h in paid["history"]], ["submitted", "approved", "paid"])
        self.assertEqual(self.act("2027-001", "reject", self.boss, reason="no")[0], 409)
        self.assertEqual(len(self.mails("approved")), 1)
        self.assertEqual(len(self.mails("paid", "ann@example.org")), 1)

    def test_own_claims_and_two_approvals(self):
        two = self.add("two@example.org", treasurer=True)
        three = self.add("three@example.org", treasurer=True)
        _, made = self.claim(self.boss, amount="100.01", receipt="green tin")
        self.assertEqual(self.act(made["id"], "approve", self.boss)[0], 403)
        first = self.act(made["id"], "approve", two)[1]
        self.assertEqual(first["status"], "submitted")
        self.assertEqual(first["history"][-1]["what"], "first approval")
        self.assertEqual(self.mails("approved"), [])
        self.assertEqual(self.act(made["id"], "approve", two)[0], 409)
        self.assertEqual(self.act(made["id"], "approve", three)[1]["status"], "approved")

    def test_rules_and_mileage(self):
        ann = self.add("ann@example.org")
        refused = [
            ({"amount": "10.00"}, "receipt"), ({"amount": "500.01"}, "amount"),
            ({"amount": "0.00"}, "amount"), ({"amount": "1.001"}, "amount"),
            ({"amount": 5}, "amount"), ({"spent_on": "2027-03-02"}, "spent_on"),
            ({"spent_on": "2026-12-30"}, "spent_on"), ({"category": "yachts"}, "category"),
            ({"miles": 3}, "miles"), ({"amount": None, "miles": 1.5}, "miles"),
        ]
        for changes, field in refused:
            status, reply = self.claim(ann, **changes)
            self.assertEqual((status, reply.get("field")), (400, field), changes)
        self.assertEqual(self.claim(ann, spent_on="2026-12-31")[0], 201)  # 60th day
        _, made = self.claim(ann, amount=None, miles=40)
        claim = self.call("GET", f"/claims/{made['id']}", session=ann)[1]
        self.assertEqual((claim["amount"], claim["category"]), ("18.00", "other"))

    def test_duplicates_resubmit_and_privacy(self):
        ann = self.add("ann@example.org")
        bob = self.add("bob@example.org")
        _, made = self.claim(ann)
        status, reply = self.claim(ann, description="  TWINE ")
        self.assertEqual((status, reply["duplicate_of"]), (409, made["id"]))
        self.assertEqual(self.call("GET", f"/claims/{made['id']}", session=bob)[0], 404)
        self.assertEqual(self.call("GET", "/claims", session=bob)[1], {"claims": []})
        self.act(made["id"], "reject", self.boss, reason="Wrong amount")
        self.set_time("2027-06-01T09:00:00Z")  # well past the 60 days
        ann = self.login("ann@example.org")
        status, claim = self.act(made["id"], "resubmit", ann, amount="6.00")
        self.assertEqual((status, claim["status"], claim["amount"]), (200, "submitted", "6.00"))
        self.assertEqual(claim["history"][-1]["details"],
                         {"amount": {"old": "5.00", "new": "6.00"}})
        self.assertEqual(self.act(made["id"], "withdraw", ann)[1]["status"], "withdrawn")

    def test_examiner_export_and_numbering(self):
        ann = self.add("ann@example.org")
        exam = self.add("exam@example.org", examiner=True)
        self.claim(ann, category="Tools")
        self.assertEqual(self.claim(exam)[0], 403)
        self.assertEqual(self.call("GET", "/export/claims.csv", session=ann)[0], 403)
        status, text = self.call("GET", "/export/claims.csv", session=exam)
        rows = list(csv.reader(io.StringIO(text)))
        self.assertEqual(rows[0], "number,member,category,spent_on,amount,status,paid_on,reference"
                         .split(","))
        self.assertEqual(rows[1][:3], ["2027-001", "ann", "tools"])
        self.set_time("2028-01-01T00:00:00Z")
        ann = self.login("ann@example.org")
        self.assertEqual(self.claim(ann, spent_on="2027-12-31")[1], {"id": "2028-001"})


class AccountTests(ServiceTest):
    def test_links_sessions_and_removal(self):
        ann = self.add("ann@example.org")
        status, reply = self.call("POST", "/login/request", {"email": "no@example.org"})
        self.assertEqual((status, reply["field"]), (404, "email"))
        for _ in range(4):
            self.assertEqual(
                self.call("POST", "/login/request", {"email": "ann@example.org"})[0], 200)
        self.assertEqual(self.call("POST", "/login/request", {"email": "ann@example.org"})[0], 429)
        older, newest = [re.search(r"token=(\S+)", m["body"])[1]
                         for m in self.mails("login", "ann@example.org")[-2:]]
        self.assertEqual(self.call("POST", "/login", {"token": older})[0], 401)
        self.assertEqual(self.call("POST", "/login", {"token": newest})[0], 200)
        self.assertEqual(self.call("POST", "/login", {"token": newest})[0], 401)
        self.set_time("2027-03-01T17:00:00Z")  # 8 hours on
        self.assertEqual(self.call("GET", "/claims", session=self.boss)[0], 401)
        self.assertEqual(self.call("GET", "/claims", session=ann)[0], 200)
        self.boss = self.login(BOSS)
        self.assertEqual(self.call("DELETE", "/members/2", session=self.boss)[0], 200)
        self.assertEqual(self.call("GET", "/claims", session=ann)[0], 401)
        self.assertEqual(self.call("DELETE", "/members/1", session=self.boss)[0], 409)
        again = self.call("POST", "/members", {"email": "ANN@example.org", "name": "Ann"},
                          self.boss)
        self.assertEqual(again, (201, {"id": 2}))

    def test_settings(self):
        status, _ = self.call("PUT", "/settings",
                              {"receipt_from": "1.00", "claim_window_days": 0}, self.boss)
        self.assertEqual(status, 400)
        self.assertEqual(self.call("GET", "/settings", session=self.boss)[1]["receipt_from"],
                         "10.00")
        self.call("PUT", "/settings", {"receipt_from": "1.00"}, self.boss)
        self.assertEqual(len(self.mails("settings_changed")), 1)


class TimedTests(ServiceTest):
    def test_digest_and_overdue(self):
        ann = self.add("ann@example.org")
        _, made = self.claim(ann)
        self.set_time("2027-03-01T18:00:00Z")
        time.sleep(1.5)
        self.assertEqual(len(self.mails("digest", BOSS)), 1)
        self.boss = self.login(BOSS)
        self.act(made["id"], "approve", self.boss)
        self.set_time("2027-03-11T18:00:00Z")
        time.sleep(1.5)
        self.assertEqual(len(self.mails("overdue", BOSS)), 1)
        self.assertEqual(len(self.mails("digest")), 1)  # nothing waiting since


class MailCommandTests(ServiceTest):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.sent = os.path.join(folder.name, "sent")
        flag = os.path.join(folder.name, "tried")
        # Fails the first time, then appends each message to a file.
        script = (f"import os,sys\nif not os.path.exists({flag!r}): open({flag!r},'w'); "
                  f"sys.exit(1)\nopen({self.sent!r},'a').write(sys.stdin.read()+'\\n')")
        self.extra_env = {"MAIL_COMMAND": f"{sys.executable} -c {__import__('shlex').quote(script)}"}
        data = tempfile.TemporaryDirectory()
        self.addCleanup(data.cleanup)
        self.data = data.name
        self.start()

    def test_retries_and_writes_no_outbox(self):
        self.assertEqual(self.call("POST", "/login/request", {"email": BOSS})[0], 200)
        for _ in range(100):
            if os.path.exists(self.sent):
                break
            time.sleep(0.1)
        with open(self.sent) as file:
            self.assertEqual(json.loads(file.readline())["to"], BOSS)
        self.assertEqual(self.mails(), [])


if __name__ == "__main__":
    unittest.main()
