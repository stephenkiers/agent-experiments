"""Trip costs, end to end against a running server, and the planner on its own."""

import json
import os
import random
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
sys.path.insert(0, str(ROOT))

from club.money import read_amount  # noqa: E402
from club.planning import plan  # noqa: E402
from club.refusals import Refusal  # noqa: E402


def most_groups(balances):
    """Brute force: the most zero-sum groups the balances can be cut into."""
    if not balances:
        return 0
    first, rest = balances[0], balances[1:]
    best = -len(balances)
    for mask in range(1 << len(rest)):
        if first + sum(v for i, v in enumerate(rest) if mask >> i & 1) == 0:
            best = max(best, 1 + most_groups([v for i, v in enumerate(rest) if not mask >> i & 1]))
    return best


class Rules(unittest.TestCase):
    def test_amounts(self):
        for typed, pence in [("£12", 1200), (" 12,5 € ", 1250), ("$0.01", 1), (12.5, 1250), (3, 300)]:
            self.assertEqual(read_amount(typed, "£"), pence, typed)
        for typed in ["1.234", "1,000.00", "12.", ".5", "ten", "0", "-1", "£1£", True, 1.005, float("nan"), None]:
            with self.assertRaises(Refusal, msg=repr(typed)):
                read_amount(typed, "£")

    def test_fewest_payments(self):
        random.seed(1)
        for _ in range(300):
            values = [random.randint(-6, 6) for _ in range(random.randint(1, 7))]
            values.append(-sum(values))
            payments = plan([{"member_id": i, "balance_pence": v} for i, v in enumerate(values)])
            left = list(values)
            for payment in payments:
                self.assertGreater(payment["amount_pence"], 0)
                left[payment["from"]] += payment["amount_pence"]
                left[payment["to"]] -= payment["amount_pence"]
            self.assertFalse(any(left), values)
            nonzero = [v for v in values if v]
            self.assertLessEqual(len(payments), len(nonzero) - most_groups(nonzero), values)


class Server(unittest.TestCase):
    def setUp(self):
        self.data = Path(tempfile.mkdtemp())
        self.clock("2027-04-01T08:00:00Z")
        with socket.socket() as probe:
            probe.bind(("127.0.0.1", 0))
            self.port = probe.getsockname()[1]
        env = {**os.environ, "PORT": str(self.port), "DATA_DIR": str(self.data), "ORGANISER_EMAIL": "o@x.org"}
        self.process = subprocess.Popen([sys.executable, "server.py"], cwd=ROOT, env=env)
        self.addCleanup(self.process.wait)
        self.addCleanup(self.process.kill)
        for _ in range(100):
            try:
                self.call("GET", "/health")
                break
            except OSError:
                time.sleep(0.05)

    def clock(self, now):
        (self.data / "now.txt").write_text(now)

    def call(self, method, path, body=None, who=None, expect=None):
        request = urllib.request.Request(f"http://127.0.0.1:{self.port}{path}", method=method,
                                         data=None if body is None else json.dumps(body).encode())
        if who:
            request.add_header("Authorization", f"Bearer {who}")
        try:
            with urllib.request.urlopen(request, timeout=10) as reply:
                status, data = reply.status, json.load(reply)
        except urllib.error.HTTPError as problem:
            status, data = problem.code, json.load(problem)
        if expect:
            self.assertEqual(status, expect, (path, data))
        return data

    def mail(self, kind):
        return [json.loads(p.read_text()) for p in sorted((self.data / "outbox").glob(f"*-{kind}.json"))]

    def login(self, email):
        self.call("POST", "/login/request", {"email": email})
        token = re.search(r"token=(\S+)", self.mail("login")[-1]["body"]).group(1)
        return self.call("POST", "/login", {"token": token})

    def test_costs_and_settling(self):
        boss = self.login("o@x.org")["session"]
        ids, keys = {}, {}
        for name in ("ann", "bob", "cat"):
            ids[name] = self.call("POST", "/members", {"email": f"{name}@x.org", "name": name}, boss, 201)["id"]
            keys[name] = self.login(f"{name}@x.org")["session"]
        trip = self.call("POST", "/trips", {"title": "Hut", "starts_at": "2027-05-01T08:00:00Z", "places": 5},
                         boss, 201)["id"]
        base = f"/trips/{trip}"
        self.call("POST", base + "/signup", {"guest_name": "Gil"}, keys["ann"], 200)
        self.call("POST", base + "/signup", {}, keys["bob"], 200)
        self.call("GET", base + "/costs", who=keys["cat"], expect=403)
        self.call("POST", base + "/signup", {}, keys["cat"], 200)
        self.clock("2027-04-30T20:00:00Z")
        self.call("POST", base + "/dropout", {}, keys["cat"], 200)  # late: still pays

        self.call("POST", base + "/costs", {"description": "bus", "amount": "£10", "paid_by": ids["ann"]},
                  keys["bob"], 403)
        cost = self.call("POST", base + "/costs", {"description": "bus", "amount": "10"}, keys["bob"], 201)["id"]
        self.call("PATCH", f"{base}/costs/{cost}", {"amount": 1}, keys["ann"], 403)
        self.call("POST", base + "/settle", {}, boss, 409)

        self.clock("2027-05-02T08:00:00Z")
        self.call("POST", base + "/settle", {}, boss, 200)
        self.call("POST", base + "/settle", {}, boss, 200)
        self.call("DELETE", f"{base}/costs/{cost}", who=boss, expect=409)
        result = self.call("GET", base + "/settlement", who=boss, expect=200)
        # heads in sign-up order: ann, ann's guest, bob, cat; 1000 divides evenly
        self.assertEqual({s["member_id"]: s["balance_pence"] for s in result["shares"]},
                         {ids["ann"]: -500, ids["bob"]: 750, ids["cat"]: -250})
        self.assertEqual(len(self.mail("owes")), 2)
        self.assertIn("£5.00", self.mail("owes")[0]["body"])
        own = self.call("GET", base + "/settlement", who=keys["cat"], expect=200)
        self.assertEqual([p["from"] for p in own["payments"]], [ids["cat"]])
        self.assertEqual(len(own["shares"]), 1)

        self.call("POST", base + "/reopen", {}, boss, 200)
        self.call("DELETE", f"{base}/costs/{cost}", who=boss, expect=200)
        history = self.call("GET", base + "/costs/history", who=boss, expect=200)["history"]
        self.assertEqual([entry["action"] for entry in history], ["added", "deleted"])
        self.call("GET", base + "/costs/history", who=keys["bob"], expect=403)
        actions = [entry["action"] for entry in self.call("GET", "/log", who=boss)["log"]]
        self.assertEqual(actions[-2:], ["settled a trip", "reopened a trip"])
        exported = self.call("GET", "/export", who=boss)
        self.assertEqual(exported["trips"][0]["cost_history"], history)


if __name__ == "__main__":
    unittest.main()
