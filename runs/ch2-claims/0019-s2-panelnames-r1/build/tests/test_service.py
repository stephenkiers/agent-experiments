"""Starts the real server and drives it over HTTP: python3 -m unittest discover tests"""
import glob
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

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TREASURER = "treasurer@example.org"


class ServiceTest(unittest.TestCase):
    mail_command = ""

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.data = os.path.join(folder.name, "data")
        os.makedirs(self.data)
        self.clock("2027-03-01T10:00:00Z")
        with socket.socket() as probe:
            probe.bind(("127.0.0.1", 0))
            self.port = probe.getsockname()[1]
        self.start()
        self.addCleanup(self.stop)

    def start(self):
        env = dict(os.environ, PORT=str(self.port), DATA_DIR=self.data,
                   TREASURER_EMAIL=TREASURER, MAIL_COMMAND=self.mail_command)
        self.process = subprocess.Popen([sys.executable, "server.py"], cwd=ROOT, env=env)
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

    def clock(self, moment):
        scratch = os.path.join(self.data, "now.tmp")
        with open(scratch, "w") as handle:
            handle.write(moment)
        os.replace(scratch, os.path.join(self.data, "now.txt"))

    def call(self, method, path, body=None, session=None):
        request = urllib.request.Request(
            f"http://127.0.0.1:{self.port}{path}", method=method,
            data=None if body is None else json.dumps(body).encode())
        if session:
            request.add_header("Authorization", "Bearer " + session)
        try:
            response = urllib.request.urlopen(request, timeout=5)
        except urllib.error.HTTPError as error:
            response = error
        with response:
            raw = response.read().decode()
            if response.headers["Content-Type"].startswith("text/csv"):
                return response.status, raw
            return response.status, json.loads(raw)

    def mail(self, kind):
        found = []
        for path in sorted(glob.glob(os.path.join(self.data, "outbox", "*.json"))):
            with open(path) as handle:
                message = json.load(handle)
            if message["kind"] == kind:
                found.append(message)
        return found

    def login(self, address):
        self.assertEqual(self.call("POST", "/login/request", {"email": address})[0], 200)
        token = self.mail("login")[-1]["body"].split("token=")[1].split()[0]
        status, body = self.call("POST", "/login", {"token": token})
        self.assertEqual(status, 200)
        return body["session"]

    def add(self, session, address, **roles):
        status, body = self.call("POST", "/members",
                                 {"email": address, "name": address.split("@")[0], **roles},
                                 session)
        self.assertEqual(status, 201, body)
        return body["id"]

    def people(self):
        boss = self.login(TREASURER)
        self.add(boss, "second@example.org", treasurer=True)
        self.add(boss, "sam@example.org")
        return boss, self.login("second@example.org"), self.login("sam@example.org")

    def claim(self, session, **changes):
        body = {"amount": "8.00", "description": "Twine", "spent_on": "2027-02-20", **changes}
        return self.call("POST", "/claims", body, session)


class Claims(ServiceTest):
    def test_two_approvals_payment_and_records(self):
        boss, second, sam = self.people()
        status, body = self.claim(sam, amount=" £150.5 ", receipt="green tin")
        self.assertEqual((status, body["id"]), (201, "2027-001"))
        path = "/claims/2027-001"
        self.assertEqual(self.call("POST", path + "/approve", {}, boss)[1]["status"], "submitted")
        self.assertEqual(self.mail("approved"), [])
        self.assertEqual(self.call("POST", path + "/approve", {}, boss)[0], 409)
        self.assertEqual(self.call("POST", path + "/approve", {}, second)[1]["status"], "approved")
        self.assertEqual(self.call("POST", path + "/paid", {}, boss)[1]["field"], "reference")
        status, paid = self.call("POST", path + "/paid", {"reference": "BACS1"}, boss)
        self.assertEqual((paid["status"], paid["paid_on"], paid["amount"]),
                         ("paid", "2027-03-01", "150.50"))
        self.assertEqual([h["what"] for h in paid["history"]],
                         ["submitted", "first approval", "approved", "paid"])
        self.assertEqual(self.call("POST", path + "/reject", {"reason": "no"}, boss)[0], 409)
        status, fixed = self.call("POST", path + "/correct-payment", {"reference": "BACS2"}, second)
        self.assertEqual(fixed["history"][-1]["details"]["changes"]["reference"],
                         {"old": "BACS1", "new": "BACS2"})
        with open(os.path.join(self.data, "claims", "2027-001.json")) as handle:
            self.assertEqual(json.load(handle), fixed)
        status, text = self.call("GET", "/export/claims.csv?financial_year=2026", session=boss)
        self.assertEqual(text.splitlines()[1],
                         "2027-001,sam,other,2027-02-20,150.50,paid,2027-03-01,BACS2")

    def test_rules_for_sending(self):
        boss, _, sam = self.people()
        for changes, field in [
                ({"amount": "1,000"}, "amount"), ({"amount": "0"}, "amount"),
                ({"amount": "500.01", "receipt": "tin"}, "amount"),
                ({"amount": "10.00", "receipt": "  "}, "receipt"),
                ({"spent_on": "2027-03-02"}, "spent_on"),
                ({"spent_on": "2026-12-30"}, "spent_on"),
                ({"category": "beer"}, "category"), ({"miles": 3}, "miles")]:
            status, body = self.claim(sam, **changes)
            self.assertEqual((status, body.get("field")), (400, field), changes)
        self.assertEqual(self.claim(sam, spent_on="2026-12-31", category="TOOLS")[0], 201)
        status, body = self.claim(sam, spent_on="2026-12-31", description="  TWINE ")
        self.assertEqual((status, body["duplicate_of"]), (409, "2027-001"))
        status, body = self.claim(sam, amount=None, miles=100)
        claim = self.call("GET", "/claims/" + body["id"], session=sam)[1]
        self.assertEqual((claim["amount"], claim["rate"], claim["receipt"]), ("45.00", "0.45", None))

    def test_privacy_own_claims_and_resubmitting(self):
        boss, second, sam = self.people()
        self.add(boss, "alex@example.org")
        alex = self.login("alex@example.org")
        self.claim(boss)
        self.assertEqual(self.call("GET", "/claims/2027-001", session=alex)[0], 404)
        for action in ("approve", "reject", "paid"):
            self.assertEqual(self.call("POST", f"/claims/2027-001/{action}", {}, boss)[0], 403)
        self.call("POST", "/claims/2027-001/reject", {"reason": "which twine?"}, second)
        status, again = self.call("POST", "/claims/2027-001/resubmit",
                                  {"description": "Green twine"}, boss)
        self.assertEqual((status, again["status"], again["amount"], again["rejection_reason"]),
                         (200, "submitted", "8.00", None))
        self.assertEqual(self.call("POST", "/claims/2027-001/withdraw", {}, boss)[1]["status"],
                         "withdrawn")


class MembersAndLogin(ServiceTest):
    def test_login_limits_and_removal(self):
        boss, _, sam = self.people()
        status, body = self.call("POST", "/login/request", {"email": "who@example.org"})
        self.assertEqual((status, body["field"]), (404, "email"))
        for _ in range(4):
            self.login("sam@example.org")
        self.assertEqual(self.call("POST", "/login/request", {"email": "SAM@example.org"})[0], 429)
        self.assertEqual(self.call("DELETE", "/members/3", session=boss)[0], 200)
        self.assertEqual(self.call("GET", "/claims", session=sam)[0], 401)
        self.assertEqual(self.add(boss, "sam@example.org"), 3)
        self.call("DELETE", "/members/2", session=boss)
        self.assertEqual(self.call("DELETE", "/members/1", session=boss)[0], 409)

    def test_session_length(self):
        boss, _, sam = self.people()
        self.clock("2027-03-01T18:00:00Z")
        self.assertEqual(self.call("GET", "/claims", session=boss)[0], 401)
        self.assertEqual(self.call("GET", "/claims", session=sam)[0], 200)


class TimedWork(ServiceTest):
    def test_digest_and_overdue(self):
        boss, _, sam = self.people()
        self.claim(sam)
        self.claim(sam, description="Gloves")
        self.call("POST", "/claims/2027-002/approve", {}, boss)
        self.clock("2027-03-01T18:00:00Z")
        time.sleep(1)
        self.assertEqual(len(self.mail("digest")), 2)
        self.assertNotIn("Gloves", self.mail("digest")[0]["body"])
        self.clock("2027-03-11T10:00:00Z")
        time.sleep(1)
        self.assertEqual(len(self.mail("overdue")), 2)
        self.stop()
        self.start()
        self.assertEqual(len(self.mail("overdue")), 2)


class MailCommand(ServiceTest):
    """The command fails until a file exists, then saves what it was given."""

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.ready = os.path.join(folder.name, "ready")
        self.sent = os.path.join(folder.name, "sent.json")
        script = os.path.join(folder.name, "send.py")
        with open(script, "w") as handle:
            handle.write("import os, sys\n"
                         "if not os.path.exists(sys.argv[1]): sys.exit(1)\n"
                         "open(sys.argv[2], 'w').write(sys.stdin.read())\n")
        self.mail_command = f"{sys.executable} {script} {self.ready} {self.sent}"
        super().setUp()

    def test_failed_mail_is_retried(self):
        self.assertEqual(self.call("POST", "/login/request", {"email": TREASURER})[0], 200)
        time.sleep(1)
        open(self.ready, "w").close()
        self.clock("2027-03-01T10:01:00Z")
        time.sleep(2)
        with open(self.sent) as handle:
            self.assertEqual(json.load(handle)["kind"], "login")
        self.assertEqual(glob.glob(os.path.join(self.data, "outbox", "*")), [])


if __name__ == "__main__":
    unittest.main()
