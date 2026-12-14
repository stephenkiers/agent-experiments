"""Run with: python3 -m unittest discover tests"""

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
TREASURER = "treasurer@garden.example"
CLAIM = {"amount": "12.5", "description": "Seed potatoes", "spent_on": "2027-01-09"}


class ServerTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.data = os.path.join(folder.name, "data")
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            self.port = sock.getsockname()[1]
        self.start()
        self.set_time("2027-01-10T12:00:00Z")
        self.boss = self.login(TREASURER)

    def start(self):
        env = dict(os.environ, PORT=str(self.port), DATA_DIR=self.data, TREASURER_EMAIL=TREASURER)
        self.process = subprocess.Popen(
            [sys.executable, "server.py"], cwd=ROOT, env=env,
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        self.addCleanup(self.stop, self.process)
        for _ in range(100):
            try:
                if self.call("GET", "/health")[0] == 200:
                    return
            except OSError:
                time.sleep(0.05)
        self.fail("server did not start")

    @staticmethod
    def stop(process):
        process.terminate()
        process.wait()

    def set_time(self, text):
        with open(os.path.join(self.data, "now.txt"), "w") as file:
            file.write(text)

    def call(self, method, path, body=None, session=None, raw=None):
        data = raw if raw is not None else None if body is None else json.dumps(body).encode()
        request = urllib.request.Request(f"http://127.0.0.1:{self.port}{path}", data, method=method)
        if session:
            request.add_header("Authorization", f"Bearer {session}")
        try:
            with urllib.request.urlopen(request, timeout=5) as response:
                return response.status, json.load(response)
        except urllib.error.HTTPError as error:
            with error:
                return error.code, json.load(error)

    def emails(self, kind):
        folder = os.path.join(self.data, "outbox")
        found = []
        for name in sorted(os.listdir(folder)):
            with open(os.path.join(folder, name)) as file:
                found.append(json.load(file))
        return [email for email in found if email["kind"] == kind]

    def link_token(self, address):
        self.assertEqual(200, self.call("POST", "/login/request", {"email": address})[0])
        return re.search(r"token=([\w-]+)", self.emails("login")[-1]["body"])[1]

    def login(self, address):
        status, reply = self.call("POST", "/login", {"token": self.link_token(address)})
        self.assertEqual(200, status)
        return reply["session"]

    def add_member(self, address, treasurer=False):
        status, reply = self.call(
            "POST", "/members", {"email": address, "name": "Sam", "treasurer": treasurer}, self.boss)
        self.assertEqual(201, status)
        return reply["id"]

    def submit(self, session):
        status, reply = self.call("POST", "/claims", CLAIM, session)
        self.assertEqual(201, status)
        return reply["id"]

    def test_claim_is_approved_then_paid_with_one_email_each(self):
        self.add_member("sam@example.org")
        sam = self.login("sam@example.org")
        path = f"/claims/{self.submit(sam)}"
        self.assertEqual(409, self.call("POST", path + "/paid", {}, self.boss)[0])
        self.assertEqual(200, self.call("POST", path + "/approve", {}, self.boss)[0])
        self.assertEqual(409, self.call("POST", path + "/approve", {}, self.boss)[0])
        self.assertEqual(409, self.call("POST", path + "/reject", {"reason": "No"}, self.boss)[0])
        self.assertEqual(200, self.call("POST", path + "/paid", {}, self.boss)[0])
        claim = self.call("GET", path, session=sam)[1]
        self.assertEqual(("paid", "12.50"), (claim["status"], claim["amount"]))
        for kind in ("approved", "paid"):
            self.assertEqual(["sam@example.org"], [e["to"] for e in self.emails(kind)])

    def test_rejection_needs_a_reason_which_the_member_is_told(self):
        self.add_member("sam@example.org")
        path = f"/claims/{self.submit(self.login('sam@example.org'))}/reject"
        self.assertEqual(400, self.call("POST", path, {"reason": "  "}, self.boss)[0])
        self.assertEqual(200, self.call("POST", path, {"reason": "No receipt"}, self.boss)[0])
        self.assertIn("No receipt", self.emails("rejected")[0]["body"])

    def test_members_see_only_their_own_claims_and_cannot_decide(self):
        self.add_member("sam@example.org")
        self.add_member("kim@example.org")
        sam, kim = self.login("sam@example.org"), self.login("kim@example.org")
        path = f"/claims/{self.submit(sam)}"
        self.assertEqual([], self.call("GET", "/claims", session=kim)[1]["claims"])
        self.assertEqual(404, self.call("GET", path, session=kim)[0])
        self.assertEqual(403, self.call("POST", path + "/approve", {}, sam)[0])
        self.assertEqual(1, len(self.call("GET", "/claims", session=self.boss)[1]["claims"]))

    def test_treasurer_cannot_decide_their_own_claim(self):
        path = f"/claims/{self.submit(self.boss)}/approve"
        self.assertEqual(403, self.call("POST", path, {}, self.boss)[0])
        self.add_member("second@example.org", treasurer=True)
        self.assertEqual(200, self.call("POST", path, {}, self.login("second@example.org"))[0])

    def test_bad_claims_are_refused(self):
        bad = [("amount", value) for value in
               (12.5, "0", "-1", "1.234", "£5", "NaN", "10000.01", "", None)]
        bad += [("spent_on", "2027-01-11"), ("spent_on", "2027-02-30"), ("spent_on", "20270109"),
                ("description", " "), ("description", "\ud800")]
        for field, value in bad:
            with self.subTest(field=field, value=value):
                reply = self.call("POST", "/claims", dict(CLAIM, **{field: value}), self.boss)
                self.assertEqual(400, reply[0])

    def test_bad_requests_get_json_errors(self):
        self.assertEqual(400, self.call("POST", "/claims", raw=b"{", session=self.boss)[0])
        self.assertEqual(400, self.call("POST", "/claims", raw=b"[]", session=self.boss)[0])
        self.assertEqual(401, self.call("POST", "/claims", raw=b"{")[0])
        self.assertEqual(404, self.call("GET", "/nothing")[0])
        self.assertEqual(405, self.call("PUT", "/claims")[0])

    def test_links_work_once_and_links_and_sessions_expire(self):
        token = self.link_token(TREASURER)
        self.assertEqual(200, self.call("POST", "/login", {"token": token})[0])
        self.assertEqual(401, self.call("POST", "/login", {"token": token})[0])
        token = self.link_token(TREASURER)
        self.set_time("2027-01-10T12:30:00Z")
        self.assertEqual(401, self.call("POST", "/login", {"token": token})[0])
        self.set_time("2027-02-09T12:00:00Z")
        self.assertEqual(401, self.call("GET", "/claims", session=self.boss)[0])

    def test_strangers_get_no_email_and_links_are_limited(self):
        before = len(self.emails("login"))
        self.assertEqual(200, self.call("POST", "/login/request", {"email": "x@y.example"})[0])
        self.assertEqual(before, len(self.emails("login")))
        for _ in range(8):
            self.call("POST", "/login/request", {"email": TREASURER.upper()})
        self.assertEqual(before + 5, len(self.emails("login")))

    def test_removed_member_is_locked_out_but_their_claim_remains(self):
        member_id = self.add_member("sam@example.org")
        sam = self.login("sam@example.org")
        claim_id = self.submit(sam)
        self.assertEqual(200, self.call("DELETE", f"/members/{member_id}", session=self.boss)[0])
        self.assertEqual(401, self.call("GET", "/claims", session=sam)[0])
        self.assertEqual(200, self.call("POST", f"/claims/{claim_id}/approve", {}, self.boss)[0])
        self.assertEqual(member_id, self.add_member("sam@example.org"))
        self.assertEqual(401, self.call("GET", "/claims", session=sam)[0])

    def test_last_treasurer_stays_and_data_survives_a_restart(self):
        self.assertEqual(409, self.call("DELETE", "/members/1", session=self.boss)[0])
        claim_id = self.submit(self.boss)
        self.stop(self.process)
        self.start()
        self.assertEqual(200, self.call("GET", f"/claims/{claim_id}", session=self.boss)[0])


if __name__ == "__main__":
    unittest.main()
