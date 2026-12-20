"""Reading amounts and settling up."""

import random
import unittest

from club.checks import amount
from club.records import Booking, Cost
from club.refusals import Refusal
from club.settlement import settle


class AmountTest(unittest.TestCase):
    def test_what_people_type(self):
        for typed, pence in [(12, 1200), (12.5, 1250), (0.29, 29), ("12", 1200), (" £12.50 ", 1250),
                             ("£ 1,200", 120000), (".5", 50), ("80p", 80), ("100000", 10_000_000)]:
            self.assertEqual(amount({"a": typed}, "a", "amount"), pence, typed)

    def test_refused(self):
        for typed in [0, -1, "", "£", "12,50", "1.234", 1.234, "-3", "ten", True, [1], float("nan"),
                      float("inf"), 1e300, "100000.01", "£5p"]:
            with self.assertRaises(Refusal, msg=repr(typed)):
                amount({"a": typed}, "a", "amount")


class SettleTest(unittest.TestCase):
    def test_guest_pays_double_and_payer_is_repaid(self):
        result = settle([Cost(1, "Minibus", 9000, 1)], [Booking(1), Booking(2, "Sam")])
        self.assertEqual([share["owes_pence"] for share in result["shares"]], [3000, 6000])
        self.assertEqual(result["payments"], [{"from": 2, "to": 1, "amount_pence": 6000}])

    def test_nobody_going(self):
        self.assertEqual(settle([Cost(1, "Hut", 500, 1)], [])["payments"], [])

    def test_always_balances(self):
        rng = random.Random(1)
        for _ in range(500):
            bookings = [Booking(m, rng.choice([None, "guest"])) for m in range(1, rng.randint(2, 12))]
            costs = [Cost(i, "x", rng.randint(1, 5000), rng.randint(1, 15)) for i in range(rng.randint(0, 6))]
            result = settle(costs, bookings)
            left = {share["member_id"]: share["balance_pence"] for share in result["shares"]}
            self.assertEqual(sum(left.values()), 0)
            self.assertLessEqual(len(result["payments"]), max(len(left) - 1, 0))
            for payment in result["payments"]:
                self.assertGreater(payment["amount_pence"], 0)
                left[payment["from"]] += payment["amount_pence"]
                left[payment["to"]] -= payment["amount_pence"]
            self.assertFalse(any(left.values()))


if __name__ == "__main__":
    unittest.main()
