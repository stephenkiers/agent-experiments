"""End-to-end tests: each starts the real server on a spare port.

    python3 -m unittest discover -s tests
"""

import json
import os
import shutil
import socket
import stat
import subprocess
import sys
import tempfile
import time
import unittest
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BOSS = "boss@example.org"


class Service(unittest.TestCase):
    mail_command = None

    def setUp(self):
        self.folder = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.folder, True)
        self.data = os.path.join(self.folder, "data")
        os.makedirs(self.data)
        with socket.socket() as probe:
            probe.bind(("127.0.0.1", 0))
            self.port = probe.getsockname()[1]
        self.process = None
        self.clock("2027-01-10T12:00:00Z")
        self.start()
        self.addCleanup(self.stop)

    # Helpers

    def clock(self, when):
        with open(os.path.join(self.data, "now.txt"), "w") as handle:
            handle.write(when)

    def start(self):
        env = dict(os.environ, PORT=str(self.port), DATA_DIR=self.data, TREASURER_EMAIL=BOSS)
        env.pop("MAIL_COMMAND", None)
        if self.mail_command:
            env["MAIL_COMMAND"] = self.mail_command.format(folder=self.folder)
        self.process = subprocess.Popen(
            [sys.executable, "server.py"], cwd=ROOT, env=env, stderr=subprocess.DEVNULL)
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

    def call(self, method, path, body=None, session=None):
        request = urllib.request.Request(
            f"http://127.0.0.1:{self.port}{path}", method=method,
            data=None if body is None else json.dumps(body).encode())
        if session:
            request.add_header("Authorization", "Bearer " + session)
        try:
            with urllib.request.urlopen(request, timeout=10) as reply:
                raw, status, kind = reply.read(), reply.status, reply.headers["Content-Type"]
        except urllib.error.HTTPError as error:
            raw, status, kind = error.read(), error.code, error.headers["Content-Type"]
        return status, raw.decode() if "csv" in kind else json.loads(raw)

    def mail(self, kind=None, to=None):
        folder = os.path.join(self.data, "outbox")
        found = []
        for name in sorted(os.listdir(folder)):
            if name.endswith(".json"):
                with open(os.path.join(folder, name)) as handle:
                    found.append(json.load(handle))
        return [m for m in found if kind in (None, m["kind"]) and to in (None, m["to"])]

    def token(self, email):
        self.assertEqual(self.call("POST", "/login/request", {"email": email})[0], 200)
        return self.mail("login", email)[-1]["body"].split("token=")[1].split()[0]

    def login(self, email):
        return self.call("POST", "/login", {"token": self.token(email)})[1]["session"]

    def member(self, boss, email, **roles):
        status, body = self.call("POST", "/members",
                                 {"email": email, "name": email.split("@")[0], **roles}, boss)
        self.assertEqual(status, 201, body)
        return self.login(email)

    def claim(self, session, amount="5.00", **more):
        body = {"amount": amount, "description": "twine", "spent_on": "2027-01-09", **more}
        return self.call("POST", "/claims", {k: v for k, v in body.items() if v is not None},
                         session)

    def act(self, session, claim_id, action, **body):
        return self.call("POST", f"/claims/{claim_id}/{action}", body, session)[0]

    def status(self, session, claim_id):
        return self.call("GET", f"/claims/{claim_id}", session=session)[1]["status"]


class Claims(Service):
    def test_life_of_a_claim(self):
        boss = self.login(BOSS)
        ann = self.member(boss, "ann@example.org")
        status, body = self.claim(ann, " £7.5 ")
        self.assertEqual((status, body["id"]), (201, "2027-001"))
        self.assertEqual(self.act(ann, "2027-001", "approve"), 403)
        self.assertEqual(self.act(boss, "2027-001", "approve"), 200)
        self.assertEqual(self.act(boss, "2027-001", "paid"), 400)
        self.assertEqual(self.act(boss, "2027-001", "paid", reference="BACS 1"), 200)
        self.assertEqual(self.act(boss, "2027-001", "reject", reason="no"), 409)
        shown = self.call("GET", "/claims/2027-001", session=ann)[1]
        self.assertEqual((shown["amount"], shown["status"], shown["paid_on"]),
                         ("7.50", "paid", "2027-01-10"))
        self.assertEqual([step["what"] for step in shown["history"]],
                         ["submitted", "approved", "paid"])
        self.assertIn("£7.50", self.mail("paid")[0]["subject"])
        with open(os.path.join(self.data, "claims", "2027-001.json")) as handle:
            self.assertEqual(json.load(handle), shown)
        csv = self.call("GET", "/export/claims.csv", session=boss)[1]
        self.assertIn("2027-001,ann,other,2027-01-09,7.50,paid,2027-01-10,BACS 1", csv)

    def test_what_is_refused(self):
        boss = self.login(BOSS)
        for amount in ("0", "-5.00", "3.999", "12,50", "lots", "500.01"):
            status, body = self.claim(boss, amount, receipt="tin")
            self.assertEqual((status, body["field"]), (400, "amount"), amount)
        self.assertEqual(self.claim(boss, "10.00")[1]["field"], "receipt")
        self.assertEqual(self.claim(boss, spent_on="2027-01-12")[1]["field"], "spent_on")
        self.assertEqual(self.claim(boss, spent_on="2026-11-09")[1]["field"], "spent_on")
        self.assertEqual(self.claim(boss, spent_on="2026-11-11")[0], 201)
        self.assertEqual(self.claim(boss, description="x" * 141)[1]["field"], "description")
        self.assertEqual(self.claim(boss, miles=3)[1]["field"], "miles")
        first = self.claim(boss)[1]["id"]
        status, body = self.claim(boss, description=" TWINE ")
        self.assertEqual((status, body["duplicate_of"]), (409, first))
        mileage = self.claim(boss, None, miles=24)[1]["id"]
        shown = self.call("GET", f"/claims/{mileage}", session=boss)[1]
        self.assertEqual((shown["amount"], shown["category"]), ("10.80", "travel"))

    def test_two_signatures_and_privacy(self):
        boss = self.login(BOSS)
        second = self.member(boss, "two@example.org", treasurer=True)
        third = self.member(boss, "three@example.org", treasurer=True)
        ann = self.member(boss, "ann@example.org")
        claim_id = self.claim(boss, "150", receipt="tin")[1]["id"]
        self.assertEqual(self.act(boss, claim_id, "approve"), 403)
        self.assertEqual(self.act(second, claim_id, "approve"), 200)
        self.assertEqual(self.act(second, claim_id, "approve"), 409)
        self.assertEqual((self.status(boss, claim_id), self.mail("approved")), ("submitted", []))
        self.assertEqual(self.act(third, claim_id, "approve"), 200)
        self.assertEqual(self.status(boss, claim_id), "approved")
        hidden = self.call("GET", f"/claims/{claim_id}", session=ann)
        missing = self.call("GET", "/claims/2027-999", session=ann)
        self.assertEqual(hidden, missing)
        self.assertEqual(self.call("GET", "/claims", session=ann)[1], {"claims": []})

    def test_correcting_and_withdrawing(self):
        boss = self.login(BOSS)
        ann = self.member(boss, "ann@example.org")
        claim_id = self.claim(ann)[1]["id"]
        self.assertEqual(self.act(ann, claim_id, "resubmit"), 409)
        self.assertEqual(self.act(boss, claim_id, "reject", reason=" "), 400)
        self.assertEqual(self.act(boss, claim_id, "reject", reason="Wrong sum"), 200)
        self.assertIn("Wrong sum", self.mail("rejected")[0]["body"])
        self.assertEqual(self.act(ann, claim_id, "resubmit", amount="4"), 200)
        self.assertEqual(self.act(boss, claim_id, "withdraw"), 403)
        self.assertEqual(self.act(ann, claim_id, "withdraw"), 200)
        self.assertEqual(self.act(boss, claim_id, "approve"), 409)

    def test_logins_roles_and_members(self):
        old, new = self.token(BOSS), self.token(BOSS)
        self.assertEqual(self.call("POST", "/login", {"token": old})[1]["field"], "token")
        boss = self.call("POST", "/login", {"token": new})[1]["session"]
        self.assertEqual(self.call("POST", "/login", {"token": new})[0], 400)
        self.assertEqual(self.call("POST", "/login/request", {"email": "no@example.org"})[0], 404)
        examiner = self.member(boss, "eve@example.org", examiner=True)
        self.assertEqual(self.claim(examiner)[0], 403)
        self.assertEqual(self.call("GET", "/summary", session=examiner)[0], 200)
        self.assertEqual(self.call("DELETE", "/members/1", session=boss)[0], 409)
        self.clock("2027-01-10T20:05:00Z")
        self.assertEqual(self.call("GET", "/claims", session=boss)[0], 401)
        self.assertEqual(self.call("GET", "/claims", session=examiner)[0], 200)
        self.assertEqual(self.call("POST", "/logout", {}, examiner)[0], 200)
        self.assertEqual(self.call("GET", "/claims", session=examiner)[0], 401)

    def test_settings_and_summary_survive_a_restart(self):
        boss = self.login(BOSS)
        bad = {"receipt_from": "50.00", "claim_window_days": 0}
        self.assertEqual(self.call("PUT", "/settings", bad, boss)[0], 400)
        self.assertEqual(self.call("GET", "/settings", session=boss)[1]["receipt_from"], "10.00")
        self.call("PUT", "/settings", {"receipt_from": "50.00"}, boss)
        claim_id = self.claim(boss, "25")[1]["id"]
        self.stop()
        self.start()
        self.assertEqual(self.call("GET", "/settings", session=boss)[1]["receipt_from"], "50.00")
        self.assertEqual(self.status(boss, claim_id), "submitted")
        self.assertEqual(self.call("GET", "/summary", session=boss)[1],
                         {"waiting": "25.00", "owed": "0.00", "paid": "0.00"})

    def test_paid_once_however_many_ask(self):
        boss = self.login(BOSS)
        other = self.member(boss, "two@example.org", treasurer=True)
        claim_id = self.claim(other)[1]["id"]
        self.act(boss, claim_id, "approve")
        with ThreadPoolExecutor(12) as pool:
            results = list(pool.map(
                lambda s: self.act(s, claim_id, "paid", reference="r"), [boss, other] * 6))
        self.assertEqual(sorted(results), [200] + [409] * 11)
        self.assertEqual(len(self.mail("paid")), 1)

    def test_digest_and_overdue(self):
        boss = self.login(BOSS)
        ann = self.member(boss, "ann@example.org")
        claim_id = self.claim(ann)[1]["id"]
        self.clock("2027-01-10T17:59:00Z")
        time.sleep(1.5)
        self.assertEqual(self.mail("digest"), [])
        self.clock("2027-01-10T18:00:00Z")
        time.sleep(1.5)
        self.assertEqual([m["to"] for m in self.mail("digest")], [BOSS])
        self.assertIn(claim_id, self.mail("digest")[0]["body"])
        boss = self.login(BOSS)
        self.act(boss, claim_id, "approve")
        self.clock("2027-01-20T17:00:00Z")
        time.sleep(1.5)
        self.assertEqual(self.mail("overdue"), [])
        self.clock("2027-01-20T18:00:00Z")
        time.sleep(1.5)
        self.clock("2027-01-22T18:00:00Z")
        time.sleep(1.5)
        self.assertEqual([m["to"] for m in self.mail("overdue")], [BOSS])
        self.assertEqual(len(self.mail("digest")), 1)

    def test_mail_waits_until_it_can_go(self):
        boss = self.login(BOSS)
        claim_id = self.claim(boss)[1]["id"]
        other = self.member(boss, "two@example.org", treasurer=True)
        outbox = os.path.join(self.data, "outbox")
        os.chmod(outbox, stat.S_IRUSR | stat.S_IXUSR)
        self.addCleanup(os.chmod, outbox, stat.S_IRWXU)
        self.assertEqual(self.act(other, claim_id, "approve"), 200)
        self.assertEqual(self.mail("approved"), [])
        self.stop()
        os.chmod(outbox, stat.S_IRWXU)
        self.start()
        time.sleep(1.5)
        self.assertEqual(len(self.mail("approved")), 1)


class MailCommand(Service):
    mail_command = "cat >> '{folder}/sent'; echo >> '{folder}/sent'"

    def test_mail_goes_to_the_command_only(self):
        self.call("POST", "/login/request", {"email": BOSS})
        with open(os.path.join(self.folder, "sent")) as handle:
            sent = json.loads(handle.readline())
        self.assertEqual(sorted(sent), ["body", "kind", "subject", "to"])
        self.assertEqual(os.listdir(self.data).count("outbox"), 0)


if __name__ == "__main__":
    unittest.main()
