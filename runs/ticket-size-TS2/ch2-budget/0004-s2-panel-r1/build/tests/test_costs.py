"""Trip costs, through the club's real route table but without sockets.

Run from the repository root:  python3 -m unittest discover tests
"""

import itertools
import json
import random
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from club.office import Caller  # noqa: E402
from club.planning import plan  # noqa: E402
from club.refusals import Refusal  # noqa: E402
from club.startup import open_club  # noqa: E402
from club.web import _routes  # noqa: E402


class TripCosts(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.data = Path(folder.name)
        self.clock("2027-04-01T08:00:00Z")
        self.start()
        self.organiser = self.login("org@x.test")
        self.ids, self.sessions = {}, {}
        for name in ["ann", "bob", "cat", "dan", "eve"]:
            body = {"email": f"{name}@x.test", "name": name.title(), "phone": "1"}
            self.ids[name] = self.call("POST", "/members", body, self.organiser)[1]["id"]
            self.sessions[name] = self.login(body["email"])
        trip = {"title": "Hill", "starts_at": "2027-05-01T08:00:00Z", "places": 5}
        self.trip = f"/trips/{self.call('POST', '/trips', trip, self.organiser)[1]['id']}"
        self.sign_up("ann")
        self.sign_up("bob", {"guest_name": "Gus"})
        self.sign_up("cat")
        self.sign_up("dan")
        self.drop_out("cat")  # early: pays nothing
        self.clock("2027-04-30T20:00:00Z")
        self.drop_out("bob")  # late: still pays for two

    # ----- helpers ---------------------------------------------------------------------------

    def clock(self, text):
        (self.data / "now.txt").write_text(text)

    def start(self):
        office, _ = open_club({"DATA_DIR": str(self.data), "ORGANISER_EMAIL": "org@x.test"}, ROOT)
        self.routes = _routes(office)

    def call(self, method, path, body=None, session=None):
        body = json.loads(json.dumps(body or {}))
        for route_method, pattern, handler in self.routes:
            found = pattern.fullmatch(path)
            if found and method == route_method:
                try:
                    reply = handler(Caller(session, None), body, {}, *map(int, found.groups()))
                except Refusal as refusal:
                    return refusal.status, {"message": refusal.message}
                status, reply = reply if isinstance(reply, tuple) else (200, reply)
                return status, json.loads(json.dumps(reply))
        return 404, {}

    def mails(self, kind):
        return [json.loads(path.read_text()) for path in sorted((self.data / "outbox").glob(f"*-{kind}.json"))]

    def login(self, email):
        self.call("POST", "/login/request", {"email": email})
        token = self.mails("login")[-1]["body"].split("token=")[1].split()[0]
        return self.call("POST", "/login", {"token": token})[1]["session"]

    def sign_up(self, name, body=None):
        self.call("POST", self.trip + "/signup", body, self.sessions[name])

    def drop_out(self, name):
        self.call("POST", self.trip + "/dropout", {}, self.sessions[name])

    def add_cost(self, name, amount, **extra):
        session = self.sessions.get(name, self.organiser)
        return self.call("POST", self.trip + "/costs", {"description": "bus", "amount": amount, **extra}, session)

    def settlement(self, session=None):
        return self.call("GET", self.trip + "/settlement", session=session or self.organiser)

    def settle(self):
        self.clock("2027-05-02T08:00:00Z")
        return self.call("POST", self.trip + "/settle", {}, self.organiser)

    def owes(self):
        return {s["member_id"]: s["owes_pence"] for s in self.settlement()[1]["shares"]}

    # ----- tests -----------------------------------------------------------------------------

    def test_late_drop_out_and_guest_share_with_pennies_in_sign_up_order(self):
        self.assertEqual(201, self.add_cost("ann", "£1.01")[0])
        ids = self.ids
        self.assertEqual({ids["ann"]: 26, ids["bob"]: 50, ids["dan"]: 25}, self.owes())

    def test_late_drop_outs_can_be_let_off(self):
        (self.data / "config.json").write_text('{"late_dropout_pays": false}')
        self.start()
        self.add_cost("ann", 1)
        self.assertEqual({self.ids["ann"]: 50, self.ids["dan"]: 50}, self.owes())

    def test_amounts_that_are_not_money_are_refused(self):
        for bad in ["", "-1", "0", "1.005", "12,50", "1e3", True, None, float("nan")]:
            self.assertEqual(400, self.add_cost("ann", bad)[0], bad)

    def test_members_only_touch_their_own_money(self):
        self.assertEqual(403, self.add_cost("ann", 1, paid_by=self.ids["bob"])[0])
        self.assertEqual(403, self.add_cost("eve", 1)[0])
        cost = f"{self.trip}/costs/{self.add_cost('ann', 1)[1]['id']}"
        self.assertEqual(403, self.call("PATCH", cost, {"amount": 2}, self.sessions["bob"])[0])
        self.assertEqual(403, self.call("DELETE", cost, session=self.sessions["dan"])[0])

    def test_who_sees_what(self):
        self.add_cost("ann", 3)
        self.assertEqual(1, len(self.settlement(self.sessions["dan"])[1]["shares"]))
        self.assertEqual(1, len(self.settlement(self.sessions["dan"])[1]["payments"]))
        self.assertEqual(403, self.settlement(self.sessions["cat"])[0])
        self.assertEqual(403, self.call("GET", self.trip + "/costs/history", session=self.sessions["ann"])[0])

    def test_someone_owed_money_who_did_not_go_can_see_it(self):
        self.add_cost("org", 3, paid_by=self.ids["cat"])
        status, seen = self.settlement(self.sessions["cat"])
        self.assertEqual((200, 300), (status, seen["shares"][0]["balance_pence"]))

    def test_settling_locks_the_costs_and_mails_each_debtor_once(self):
        cost = f"{self.trip}/costs/{self.add_cost('ann', 1)[1]['id']}"
        self.assertEqual(409, self.call("POST", self.trip + "/settle", {}, self.organiser)[0])
        self.assertEqual(200, self.settle()[0])
        self.settle()
        self.assertEqual(["bob@x.test", "dan@x.test"], sorted(m["to"] for m in self.mails("settlement")))
        self.assertIn("Pay £0.25 to Ann.", "".join(m["body"] for m in self.mails("settlement")))
        self.assertEqual(409, self.call("DELETE", cost, session=self.organiser)[0])

        self.start()  # a restart keeps the accounts settled
        self.assertTrue(self.settlement()[1]["settled"])
        self.call("POST", self.trip + "/reopen", {}, self.organiser)
        self.settle()
        self.assertEqual(2, len(self.mails("settlement")))  # nothing changed, nothing sent

        self.call("POST", self.trip + "/reopen", {}, self.organiser)
        self.assertEqual(200, self.call("DELETE", cost, session=self.sessions["ann"])[0])
        self.settle()
        self.assertEqual(2, len(self.mails("paid_up")))
        history = self.call("GET", self.trip + "/costs/history", session=self.organiser)[1]["history"]
        self.assertEqual(["added", "deleted"], [entry["action"] for entry in history])


def most_zero_groups(values):
    """By brute force: the most groups adding up to zero that the values can be cut into."""
    if not values:
        return 0
    first, others = values[0], values[1:]
    best = float("-inf")
    for size in range(len(others) + 1):
        for chosen in itertools.combinations(range(len(others)), size):
            if first + sum(others[i] for i in chosen) == 0:
                rest = [v for i, v in enumerate(others) if i not in chosen]
                best = max(best, 1 + most_zero_groups(rest))
    return best


class Planner(unittest.TestCase):
    def test_squares_everyone_in_as_few_payments_as_possible(self):
        chance = random.Random(1)
        for _ in range(1000):
            values = [chance.randint(-4, 4) for _ in range(chance.randint(1, 7))]
            values.append(-sum(values))
            left = list(values)
            payments = plan([{"member_id": i, "balance_pence": v} for i, v in enumerate(values)])
            for payment in payments:
                left[payment["from"]] += payment["amount_pence"]
                left[payment["to"]] -= payment["amount_pence"]
            nonzero = [v for v in values if v]
            self.assertFalse(any(left), values)
            self.assertEqual(len(nonzero) - most_zero_groups(nonzero), len(payments), values)


if __name__ == "__main__":
    unittest.main()
