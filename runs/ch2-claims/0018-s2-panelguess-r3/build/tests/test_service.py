"""End-to-end tests: a real server, driven over HTTP, with the clock in now.txt."""
import json
import os
import re
import shutil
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


class Service(unittest.TestCase):
    mail_command = None

    def setUp(self):
        self.data = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.data, True)
        self.clock("2027-01-10T12:00:00Z")
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            self.port = s.getsockname()[1]
        env = dict(os.environ, PORT=str(self.port), DATA_DIR=self.data, TREASURER_EMAIL=BOSS)
        env.pop("MAIL_COMMAND", None)
        env.pop("BASE_URL", None)
        if self.mail_command:
            env["MAIL_COMMAND"] = self.mail_command.format(data=self.data)
        server = subprocess.Popen([sys.executable, "server.py"], cwd=ROOT, env=env,
                                  stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        self.addCleanup(server.wait)
        self.addCleanup(server.terminate)
        self.wait_for(lambda: self.up())

    def up(self):
        try:
            return self.call("GET", "/health")[0] == 200
        except OSError:
            return False

    def wait_for(self, check, seconds=5):
        end = time.time() + seconds
        while not check():
            self.assertLess(time.time(), end, "timed out")
            time.sleep(0.05)

    def clock(self, value):
        with open(os.path.join(self.data, "now.txt"), "w") as f:
            f.write(value)

    def call(self, method, path, body=None, session=None):
        request = urllib.request.Request(
            f"http://127.0.0.1:{self.port}{path}", method=method,
            data=None if body is None else json.dumps(body).encode())
        if session:
            request.add_header("Authorization", "Bearer " + session)
        try:
            reply = urllib.request.urlopen(request, timeout=5)
        except urllib.error.HTTPError as error:
            reply = error
        with reply:
            content = reply.read().decode()
            if reply.headers["Content-Type"].startswith("text/csv"):
                return reply.status, content
            return reply.status, json.loads(content)

    def mails(self, kind, to=None):
        outbox = os.path.join(self.data, "outbox")
        found = []
        for name in sorted(os.listdir(outbox)):
            if name.endswith(".json"):
                with open(os.path.join(outbox, name)) as f:
                    message = json.load(f)
                if message["kind"] == kind and to in (None, message["to"]):
                    found.append(message)
        return found

    def login(self, email):
        self.assertEqual(self.call("POST", "/login/request", {"email": email})[0], 200)
        link = self.mails("login", email)[-1]["body"]
        token = re.search(r"https://garden\.example/login\?token=([\w-]+)", link).group(1)
        status, reply = self.call("POST", "/login", {"token": token})
        self.assertEqual(status, 200)
        return reply["session"]

    def add(self, boss, email, **extra):
        status, reply = self.call(
            "POST", "/members", dict(email=email, name=email.split("@")[0], **extra), boss)
        self.assertEqual(status, 201, reply)
        return reply["id"]

    def claim(self, session, expect=201, **fields):
        body = dict(amount="5.00", description="twine", spent_on="2027-01-09")
        body.update(fields)
        body = {k: v for k, v in body.items() if v is not None}
        status, reply = self.call("POST", "/claims", body, session)
        self.assertEqual(status, expect, reply)
        return reply.get("id", reply)

    def act(self, session, claim, action, expect=200, **body):
        status, reply = self.call("POST", f"/claims/{claim}/{action}", body, session)
        self.assertEqual(status, expect, reply)
        return reply


class ClaimTests(Service):
    def setUp(self):
        super().setUp()
        self.boss = self.login(BOSS)
        self.add(self.boss, "two@example.org", treasurer=True)
        self.add(self.boss, "mo@example.org")
        self.two = self.login("two@example.org")
        self.mo = self.login("mo@example.org")

    def test_large_claim_needs_two_treasurers_then_payment(self):
        claim = self.claim(self.mo, amount="£100.01", receipt="green tin")
        self.assertEqual(self.act(self.boss, claim, "approve")["status"], "submitted")
        self.act(self.boss, claim, "approve", 409)
        self.act(self.boss, claim, "paid", 409, reference="x")
        self.assertEqual(self.mails("approved"), [])
        self.assertEqual(self.act(self.two, claim, "approve")["status"], "approved")
        self.assertEqual(len(self.mails("approved", "mo@example.org")), 1)
        self.act(self.boss, claim, "paid", 400)
        paid = self.act(self.boss, claim, "paid", reference="BACS 7")
        self.assertEqual((paid["status"], paid["paid_on"]), ("paid", "2027-01-10"))
        self.assertEqual([h["what"] for h in paid["history"]],
                         ["submitted", "approved", "approved", "paid"])
        self.act(self.boss, claim, "reject", 409, reason="late")
        csv = self.call("GET", "/export/claims.csv", session=self.boss)[1]
        self.assertEqual(csv.splitlines(), [
            "number,member,category,spent_on,amount,status,paid_on,reference",
            f"{claim},mo,other,2027-01-09,100.01,paid,2027-01-10,BACS 7"])

    def test_nobody_decides_their_own_claim(self):
        claim = self.claim(self.boss)
        for action in ("approve", "reject"):
            self.act(self.boss, claim, action, 403, reason="no")
        self.act(self.two, claim, "approve")
        self.act(self.boss, claim, "paid", 403, reference="x")

    def test_what_is_refused(self):
        for fields in ({"amount": "1,00"}, {"amount": "1.005"}, {"amount": "0"},
                       {"amount": 5}, {"amount": "500.01", "receipt": "tin"},
                       {"amount": "10.00"}, {"miles": 3}, {"description": "x" * 141},
                       {"description": "  "}, {"spent_on": "2027-01-11"},
                       {"spent_on": "2026-11-10"}, {"category": "yachts"}):
            with self.subTest(fields):
                self.claim(self.mo, 400, **fields)
        self.claim(self.mo, spent_on="2026-11-11", description="x" * 140)

    def test_mileage_and_category(self):
        claim = self.claim(self.mo, amount=None, miles=24, category="TRAVEL")
        got = self.call("GET", f"/claims/{claim}", session=self.mo)[1]
        self.assertEqual((got["amount"], got["category"]), ("10.80", "travel"))

    def test_duplicates_withdrawal_and_resubmission(self):
        first = self.claim(self.mo, description="Garden  Twine")
        refusal = self.claim(self.mo, 409, description="garden twine ")
        self.assertEqual(refusal["duplicate_of"], first)
        self.act(self.boss, first, "reject", reason="wrong amount")
        self.assertIn("wrong amount", self.mails("rejected")[0]["body"])
        self.clock("2027-06-01T12:00:00Z")
        mo = self.login("mo@example.org")
        again = self.act(mo, first, "resubmit", amount="6")
        self.assertEqual((again["id"], again["amount"], again["status"]),
                         (first, "6.00", "submitted"))
        self.assertEqual(self.act(mo, first, "withdraw")["status"], "withdrawn")
        self.act(mo, first, "resubmit", 409)

    def test_privacy_and_examiner(self):
        claim = self.claim(self.mo)
        self.add(self.boss, "ann@example.org")
        self.add(self.boss, "ex@example.org", examiner=True)
        ann, ex = self.login("ann@example.org"), self.login("ex@example.org")
        self.assertEqual(self.call("GET", f"/claims/{claim}", session=ann)[0], 404)
        self.assertEqual(self.call("GET", "/claims", session=ann)[1], {"claims": []})
        self.assertEqual(self.call("GET", "/export/claims.csv", session=ann)[0], 403)
        self.assertEqual(len(self.call("GET", "/claims", session=ex)[1]["claims"]), 1)
        self.claim(ex, 403)
        self.act(ex, claim, "approve", 403)

    def test_removal_and_return(self):
        claim = self.claim(self.mo)
        mo_id = self.call("GET", f"/claims/{claim}", session=self.mo)[1]["member_id"]
        self.assertEqual(self.call("DELETE", f"/members/{mo_id}", session=self.boss)[0], 200)
        self.assertEqual(self.call("GET", "/claims", session=self.mo)[0], 401)
        self.assertEqual(
            self.call("POST", "/login/request", {"email": "mo@example.org"})[0], 404)
        self.act(self.boss, claim, "approve")
        self.assertEqual(len(self.mails("approved", "mo@example.org")), 1)
        self.assertEqual(self.add(self.boss, "MO@example.org"), mo_id)

    def test_last_treasurer_stays(self):
        members = self.call("GET", "/members", session=self.boss)[1]["members"]
        self.assertEqual(self.call("DELETE", "/members/2", session=self.boss)[0], 200)
        self.assertEqual(self.call("DELETE", f"/members/{members[0]['id']}",
                                   session=self.boss)[0], 409)

    def test_settings(self):
        status, reply = self.call("PUT", "/settings", {"receipt_from": "3"}, self.boss)
        self.assertEqual((status, reply["receipt_from"]), (200, "3.00"))
        self.assertEqual(len(self.mails("settings", "two@example.org")), 1)
        self.claim(self.mo, 400)
        self.assertEqual(self.call("PUT", "/settings", {}, self.mo)[0], 403)

    def test_digest_and_overdue(self):
        claim = self.claim(self.mo)
        self.clock("2027-01-10T18:00:00Z")
        self.wait_for(lambda: len(self.mails("digest")) == 2, 2)
        boss = self.login(BOSS)
        self.act(boss, claim, "approve")
        self.clock("2027-01-20T18:00:00Z")
        self.wait_for(lambda: len(self.mails("overdue")) == 2, 2)
        time.sleep(0.6)
        self.assertEqual((len(self.mails("overdue")), len(self.mails("digest"))), (2, 2))


class LoginTests(Service):
    def test_link_and_session_lifetimes(self):
        ask = lambda: self.call("POST", "/login/request", {"email": BOSS})[0]
        token = lambda: self.mails("login")[-1]["body"].split("token=")[1].split()[0]
        ask()
        old = token()
        ask()
        self.assertEqual(self.call("POST", "/login", {"token": old})[0], 401)
        new = token()
        self.clock("2027-01-10T12:30:00Z")
        self.assertEqual(self.call("POST", "/login", {"token": new})[0], 401)
        self.assertEqual([ask(), ask(), ask(), ask()], [200, 200, 200, 429])
        session = self.call("POST", "/login", {"token": token()})[1]["session"]
        self.clock("2027-01-10T20:30:00Z")
        self.assertEqual(self.call("GET", "/claims", session=session)[0], 401)


class MailCommandTests(Service):
    # Fails the first time, then accepts.
    mail_command = ("if [ -e '{data}/tried' ]; then cat > '{data}/sent'; "
                    "else touch '{data}/tried'; exit 1; fi")

    def test_retries_and_writes_no_outbox(self):
        self.assertEqual(self.call("POST", "/login/request", {"email": BOSS})[0], 200)
        sent = os.path.join(self.data, "sent")
        self.wait_for(lambda: os.path.exists(sent) and os.path.getsize(sent) > 0)
        with open(sent) as f:
            self.assertEqual(json.load(f)["kind"], "login")
        self.assertFalse(os.path.exists(os.path.join(self.data, "outbox")))


if __name__ == "__main__":
    unittest.main()
