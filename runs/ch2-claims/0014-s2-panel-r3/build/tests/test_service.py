"""End-to-end tests: starts server.py and talks to it over HTTP.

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
    extra_env = {}

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.data = Path(self.tmp.name)
        self.set_time("2027-01-10T12:00:00Z")
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            self.port = s.getsockname()[1]
        env = {**os.environ, "PORT": str(self.port), "DATA_DIR": str(self.data),
               "TREASURER_EMAIL": BOSS, **self.extra_env}
        env.update({k: v.format(data=self.data) for k, v in self.extra_env.items()})
        self.server = subprocess.Popen([sys.executable, str(ROOT / "server.py")], env=env,
                                       stderr=subprocess.DEVNULL)
        for _ in range(100):
            try:
                self.call("GET", "/health")
                break
            except OSError:
                time.sleep(0.05)

    def tearDown(self):
        self.server.kill()
        self.server.wait()
        self.tmp.cleanup()

    def set_time(self, value):
        (self.data / "now.txt").write_text(value)

    def call(self, method, path, body=None, session=None):
        request = urllib.request.Request(
            f"http://127.0.0.1:{self.port}{path}", method=method,
            data=None if body is None else json.dumps(body).encode())
        if session:
            request.add_header("Authorization", "Bearer " + session)
        try:
            with urllib.request.urlopen(request, timeout=5) as reply:
                status, raw = reply.status, reply.read().decode()
        except urllib.error.HTTPError as error:
            status, raw = error.code, error.read().decode()
        return status, raw if path.startswith("/export") and status == 200 else json.loads(raw)

    def mail(self, kind=None, to=None):
        found = [json.loads(p.read_text())
                 for p in sorted((self.data / "outbox").glob("*.json"))]
        return [m for m in found if kind in (None, m["kind"]) and to in (None, m["to"])]

    def login(self, email):
        self.assertEqual(self.call("POST", "/login/request", {"email": email})[0], 200)
        token = re.search(r"token=(\S+)", self.mail("login", email)[-1]["body"]).group(1)
        return self.call("POST", "/login", {"token": token})[1]["session"]

    def add(self, boss, email, **roles):
        status, body = self.call("POST", "/members", {"email": email, "name": email[:3], **roles},
                                 boss)
        self.assertEqual(status, 201, body)
        return self.login(email)

    def claim(self, session, amount="5.00", **extra):
        return self.call("POST", "/claims", {"amount": amount, "description": "twine",
                                             "spent_on": "2027-01-09", **extra}, session)


class Claims(ServiceTest):
    def test_large_claim_needs_two_other_treasurers(self):
        boss = self.login(BOSS)
        second = self.add(boss, "two@example.org", treasurer=True)
        third = self.add(boss, "three@example.org", treasurer=True)
        _, made = self.claim(boss, "100.01", receipt="tin")
        path = f"/claims/{made['id']}"
        self.assertEqual(self.call("POST", path + "/approve", {}, boss)[0], 403)
        self.assertEqual(self.call("POST", path + "/approve", {}, second)[1]["status"], "submitted")
        self.assertEqual(self.mail("approved"), [])
        self.assertEqual(self.call("POST", path + "/approve", {}, second)[0], 409)
        self.assertEqual(self.call("POST", path + "/approve", {}, third)[1]["status"], "approved")
        self.assertEqual(len(self.mail("approved", BOSS)), 1)
        self.assertEqual(self.call("POST", path + "/paid", {"reference": "R1"}, boss)[0], 403)
        self.assertEqual(self.call("POST", path + "/paid", {}, second)[0], 400)
        paid = self.call("POST", path + "/paid", {"reference": "R1"}, second)[1]
        self.assertEqual((paid["status"], paid["paid_on"]), ("paid", "2027-01-10"))
        self.assertEqual(self.call("POST", path + "/reject", {"reason": "no"}, third)[0], 409)

    def test_rules_duplicates_and_resubmission(self):
        boss = self.login(BOSS)
        member = self.add(boss, "ann@example.org")
        self.assertEqual(self.claim(member, "10.00")[0], 400)
        self.assertEqual(self.claim(member, "500.01", receipt="tin")[0], 400)
        self.assertEqual(self.claim(member, category="sweets")[0], 400)
        self.assertEqual(self.claim(member, spent_on="2027-01-11")[0], 400)
        self.assertEqual(self.claim(member, spent_on="2026-11-10")[0], 400)
        number = self.claim(member)[1]["id"]
        status, body = self.claim(member)
        self.assertEqual((status, body["duplicate_of"]), (409, number))
        self.call("POST", f"/claims/{number}/reject", {"reason": "wrong"}, boss)
        self.set_time("2027-06-01T12:00:00Z")
        member = self.login("ann@example.org")
        status, body = self.call("POST", f"/claims/{number}/resubmit", {"amount": "6.00"}, member)
        self.assertEqual((status, body["amount"], body["status"]), (200, "6.00", "submitted"))
        self.assertEqual([h["what"] for h in body["history"]],
                         ["submitted", "rejected", "resubmitted"])

    def test_who_sees_and_changes_what(self):
        boss = self.login(BOSS)
        ann = self.add(boss, "ann@example.org")
        bob = self.add(boss, "bob@example.org")
        examiner = self.add(boss, "exa@example.org", examiner=True)
        number = self.claim(ann, miles="10", amount="4.50")[1]["id"]
        self.assertEqual(self.call("GET", f"/claims/{number}", session=bob)[0], 404)
        self.assertEqual(len(self.call("GET", "/claims", session=examiner)[1]["claims"]), 1)
        self.assertEqual(self.claim(examiner)[0], 403)
        self.assertEqual(self.call("GET", "/export/claims.csv", session=ann)[0], 403)
        csv = self.call("GET", "/export/claims.csv", session=examiner)[1]
        self.assertEqual(csv.splitlines(), [
            "number,member,category,spent_on,amount,status,paid_on,reference",
            f"{number},ann,other,2027-01-09,4.50,submitted,,"])

    def test_mileage_uses_the_rate(self):
        boss = self.login(BOSS)
        status, made = self.call("POST", "/claims", {
            "miles": "10", "description": "compost run", "spent_on": "2027-01-09"}, boss)
        self.assertEqual(status, 201, made)
        claim = self.call("GET", f"/claims/{made['id']}", session=boss)[1]
        self.assertEqual((claim["amount"], claim["category"]), ("4.50", "travel"))


class AccessAndTimes(ServiceTest):
    def test_links_sessions_and_removal(self):
        status, body = self.call("POST", "/login/request", {"email": "who@example.org"})
        self.assertEqual((status, self.mail()), (404, []))
        boss = self.login(BOSS)
        member = self.add(boss, "ann@example.org")
        member_id = self.call("GET", "/members", session=boss)[1]["members"][1]["id"]
        self.assertEqual(self.call("DELETE", "/members/1", session=boss)[0], 409)
        self.assertEqual(self.call("DELETE", f"/members/{member_id}", session=boss)[0], 200)
        self.assertEqual(self.call("GET", "/claims", session=member)[0], 401)
        self.set_time("2027-01-10T20:00:00Z")
        self.assertEqual(self.call("GET", "/claims", session=boss)[0], 401)

    def test_digest_and_overdue_happen_unprompted(self):
        boss = self.login(BOSS)
        member = self.add(boss, "ann@example.org")
        number = self.claim(member)[1]["id"]
        self.set_time("2027-01-10T18:00:00Z")
        time.sleep(1)
        self.assertEqual(len(self.mail("digest", BOSS)), 1)
        self.call("POST", f"/claims/{number}/approve", {}, boss)
        self.set_time("2027-01-20T18:00:00Z")
        time.sleep(1)
        self.assertEqual(len(self.mail("overdue", BOSS)), 1)
        self.assertEqual(len(self.mail("digest")), 1)  # nothing waiting by then


class MailCommand(ServiceTest):
    extra_env = {"MAIL_COMMAND": "cat >> '{data}/sent'"}

    def test_mail_goes_to_the_command_only(self):
        self.call("POST", "/login/request", {"email": BOSS})
        time.sleep(1)
        self.assertEqual(json.loads((self.data / "sent").read_text())["kind"], "login")
        self.assertFalse((self.data / "outbox").exists())


if __name__ == "__main__":
    unittest.main()
