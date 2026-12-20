"""Trip money, end to end through a running server, and the two swappable parts."""

import json
import os
import subprocess
import sys
import tempfile
import time
import unittest
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from club.money import read_amount          # noqa: E402
from club.planning import plan              # noqa: E402
from club.refusals import Refusal           # noqa: E402

PORT = 8765
BOSS = "boss@example.org"


class Parts(unittest.TestCase):
    def test_amounts(self):
        for typed, pence in (("12.50", 1250), ("£1,200", 120000), (12.5, 1250), (3, 300), (".5", 50)):
            self.assertEqual(read_amount(typed, "£"), pence)
        for typed in ("", "0", "-1", "12,50", "1.005", 1.005, True, None, float("nan"), "ten"):
            with self.assertRaises(Refusal, msg=repr(typed)):
                read_amount(typed, "£")

    def test_fewest_payments(self):
        # Two separate pairs-and-threes that cancel out: 3 payments, where largest-first takes 4.
        balances = {1: 600, 2: 400, 3: -500, 4: -100, 5: -400}
        payments = plan(balances)
        self.assertEqual(len(payments), 3)
        for payer, payee, amount in payments:
            balances[payer] += amount
            balances[payee] -= amount
        self.assertFalse(any(balances.values()))

    def test_many_people(self):
        balances = {n: -100 for n in range(2, 32)}
        balances[1] = 3000
        self.assertEqual(len(plan(balances)), 30)


class Journey(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.data = Path(folder.name)
        self.clock("2027-04-01T08:00:00Z")
        env = {**os.environ, "PORT": str(PORT), "DATA_DIR": str(self.data), "ORGANISER_EMAIL": BOSS,
               "AUTH": "header"}
        server = subprocess.Popen([sys.executable, "server.py"], cwd=ROOT, env=env)
        self.addCleanup(server.wait)
        self.addCleanup(server.terminate)
        for _ in range(100):
            try:
                self.call("GET", "/health")
                return
            except OSError:
                time.sleep(0.05)
        self.fail("server did not start")

    def clock(self, moment):
        (self.data / "now.txt").write_text(moment)

    def call(self, method, path, who=BOSS, body=None, expect=None):
        request = urllib.request.Request(
            f"http://127.0.0.1:{PORT}{path}", method=method, headers={"X-Member-Email": who},
            data=None if body is None else json.dumps(body).encode())
        try:
            with urllib.request.urlopen(request, timeout=5) as reply:
                status, result = reply.status, json.load(reply)
        except urllib.error.HTTPError as problem:
            status, result = problem.code, json.load(problem)
        self.assertEqual(status, expect or (201 if status == 201 else 200), (path, result))
        return result

    def money_mail(self):
        mails = [json.loads(path.read_text()) for path in (self.data / "outbox").glob("*-owes.json")]
        return {mail["to"]: mail["body"] for mail in mails}

    def test_a_trip_from_sign_up_to_settlement(self):
        ids = {}
        for name in ("ann", "bob", "cat", "dan"):
            ids[name] = self.call("POST", "/members", body={"email": f"{name}@x.org", "name": name.title()})["id"]
        trip = self.call("POST", "/trips", body={"title": "Fell", "starts_at": "2027-05-01T08:00:00Z",
                                                 "places": 3})["id"]
        base = f"/trips/{trip}"
        for name in ("ann", "bob", "cat", "dan"):
            self.call("POST", base + "/signup", f"{name}@x.org", {})
        self.call("GET", base + "/costs", "dan@x.org", expect=403)          # waiting
        cost = self.call("POST", base + "/costs", "ann@x.org", {"description": "Bus", "amount": "1.00"})["id"]
        self.call("POST", base + "/costs", "bob@x.org",
                  {"description": "Tea", "amount": 1, "paid_by": ids["ann"]}, expect=403)
        self.call("DELETE", f"{base}/costs/{cost}", "bob@x.org", expect=403)
        self.call("POST", base + "/settle", expect=409)                      # not started

        self.clock("2027-04-30T20:00:00Z")                                    # inside the late window
        self.call("POST", base + "/dropout", "cat@x.org", {})
        self.clock("2027-05-01T09:00:00Z")
        figures = self.call("GET", base + "/settlement")
        self.assertEqual({s["member_id"]: s["owes_pence"] for s in figures["shares"]},
                         {ids["ann"]: 34, ids["bob"]: 33, ids["cat"]: 33})
        own = self.call("GET", base + "/settlement", "cat@x.org")
        self.assertEqual([s["member_id"] for s in own["shares"]], [ids["cat"]])
        self.assertEqual(self.money_mail(), {})

        self.call("POST", base + "/settle", body={})
        self.assertEqual(set(self.money_mail()), {"bob@x.org", "cat@x.org"})
        self.assertIn("£0.33 to Ann", self.money_mail()["bob@x.org"])
        self.call("PATCH", f"{base}/costs/{cost}", body={"amount": "2"}, expect=409)
        self.call("POST", base + "/reopen", body={})
        self.call("PATCH", f"{base}/costs/{cost}", body={"amount": "2"})
        self.call("POST", base + "/settle", body={})
        self.assertEqual(len(list((self.data / "outbox").glob("*-owes.json"))), 2)
        history = self.call("GET", base + "/costs/history")["history"]
        self.assertEqual([entry["action"] for entry in history], ["added", "changed"])
        self.call("GET", base + "/costs/history", "ann@x.org", expect=403)


if __name__ == "__main__":
    unittest.main()
