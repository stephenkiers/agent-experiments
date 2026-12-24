"""Ticket 5: costs paid in another currency."""

import json
import unittest
from decimal import Decimal
from tempfile import TemporaryDirectory

from club.records import BadAmount, convert_to_pence, parse_rate
from club.startup import open_club
from support import HOME, ClubTest


class RoundingTest(unittest.TestCase):
    def test_half_pence_rounds_down(self):
        self.assertEqual(convert_to_pence(1500_00, Decimal("0.0091")), 1365)
        self.assertEqual(convert_to_pence(5, Decimal("0.5")), 2)    # 2.5 -> 2
        self.assertEqual(convert_to_pence(3, Decimal("0.5")), 1)    # 1.5 -> 1
        self.assertEqual(convert_to_pence(7, Decimal("0.5")), 3)    # 3.5 -> 3
        self.assertEqual(convert_to_pence(1000, Decimal("0.00051")), 1)  # 0.51 -> 1
        self.assertEqual(convert_to_pence(1000, Decimal("0.00049")), 0)

    def test_rates(self):
        self.assertEqual(parse_rate("0.0091")[1], "0.0091")
        for bad in (0, -1, "0", "abc", "", True, None, "nan", "inf", [1]):
            with self.subTest(bad=bad), self.assertRaises(BadAmount):
                parse_rate(bad)


class ForeignCostTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann = self.member("Ann Lee")
        self.walk = self.trip()
        self.join(self.walk, self.ann)

    def costs(self, who=1):
        return self.ok("GET", f"/trips/{self.walk}/costs", who=who)["costs"]

    def add(self, **body):
        return self.call("POST", f"/trips/{self.walk}/costs", {"description": "Hut", **body})

    def test_the_ticket_example(self):
        got, reply = self.add(foreign_amount="1500", currency="kgs", rate="0.0091")
        self.assertEqual(got, 201, reply)
        cost = self.costs()[0]
        self.assertEqual((cost["amount_pence"], cost["foreign_amount"], cost["currency"], cost["rate"]),
                         (1365, "1500.00", "KGS", "0.0091"))

    def test_numbers_are_allowed_and_ordinary_costs_have_nulls(self):
        self.assertEqual(self.add(foreign_amount=25.5, currency="HNL", rate=0.04)[0], 201)
        self.assertEqual(self.add(amount="3.00")[0], 201)
        first, second = self.costs()
        self.assertEqual((first["amount_pence"], first["foreign_amount"], first["rate"]), (102, "25.50", "0.04"))
        self.assertEqual((second["foreign_amount"], second["currency"], second["rate"]), (None, None, None))

    def test_bad_combinations_are_refused(self):
        bad = [
            {"amount": "5", "foreign_amount": "1", "currency": "KGS", "rate": "1"},
            {"foreign_amount": "1500"},
            {"foreign_amount": "1500", "currency": "KGS"},
            {"currency": "KGS", "rate": "1"},
            {"foreign_amount": "1500", "currency": "KG", "rate": "1"},
            {"foreign_amount": "1500", "currency": "KGSS", "rate": "1"},
            {"foreign_amount": "1500", "currency": "K1S", "rate": "1"},
            {"foreign_amount": "1500", "currency": 5, "rate": "1"},
            {"foreign_amount": "1500", "currency": "KGS", "rate": 0},
            {"foreign_amount": "1500", "currency": "KGS", "rate": "-1"},
            {"foreign_amount": "1500", "currency": "KGS", "rate": "abc"},
            {"foreign_amount": "12.505", "currency": "KGS", "rate": "1"},
            {"foreign_amount": "0", "currency": "KGS", "rate": "1"},
            {"foreign_amount": "1", "currency": "KGS", "rate": "0.0001"},   # worth less than a penny
        ]
        for body in bad:
            with self.subTest(body=body):
                got, reply = self.add(**body)
                self.assertEqual(got, 400, reply)
                self.assertTrue(reply["message"])
        self.assertEqual(self.costs(), [])

    def test_patch(self):
        self.add(amount="3.00")
        path = f"/trips/{self.walk}/costs/1"
        self.ok("PATCH", path, {"foreign_amount": "1500", "currency": "KGS", "rate": "0.0091"})
        self.assertEqual(self.costs()[0]["amount_pence"], 1365)
        self.ok("PATCH", path, {"description": "Hut fee"})   # keeps the foreign details
        cost = self.costs()[0]
        self.assertEqual((cost["description"], cost["amount_pence"], cost["currency"]), ("Hut fee", 1365, "KGS"))
        for body in ({"rate": "1"}, {"currency": "HNL"}, {"foreign_amount": "5", "currency": "HNL"},
                     {"amount": "2", "rate": "1"}, {"amount": "2", "foreign_amount": "1", "currency": "KGS", "rate": "1"},
                     {"foreign_amount": "5", "currency": "HN", "rate": "1"}):
            with self.subTest(body=body):
                self.refused(400, "PATCH", path, body)
        self.assertEqual(self.costs()[0]["amount_pence"], 1365)
        self.ok("PATCH", path, {"amount": "4.00"})
        cost = self.costs()[0]
        self.assertEqual((cost["amount_pence"], cost["foreign_amount"], cost["currency"], cost["rate"]),
                         (400, None, None, None))

    def test_export_carries_it_and_an_old_export_loads(self):
        self.add(foreign_amount="1500", currency="KGS", rate="0.0091")
        export = self.ok("GET", "/export")
        cost = export["ledgers"][str(self.walk)]["costs"][0] if isinstance(export["ledgers"], dict) \
            else export["ledgers"][0]["costs"][0]
        self.assertEqual((cost["amount_pence"], cost["foreign_amount"], cost["currency"], cost["rate"]),
                         (1365, "1500.00", "KGS", "0.0091"))
        old = json.loads(json.dumps(export))
        for ledger in (old["ledgers"].values() if isinstance(old["ledgers"], dict) else old["ledgers"]):
            for item in ledger["costs"]:
                for key in ("foreign_amount", "currency", "rate"):
                    del item[key]
        path = self.data / "old.json"
        path.write_text(json.dumps(old))
        with TemporaryDirectory() as folder:
            office, _ = open_club({"DATA_DIR": folder, "ORGANISER_EMAIL": "boss@example.org",
                                   "IMPORT_FILE": str(path), "AUTH": "header"}, HOME)
            ledgers = office.record.ledgers
            loaded = next(iter(ledgers.values())).costs[0]
            self.assertEqual((loaded.amount_pence, loaded.foreign_amount, loaded.currency), (1365, None, None))


if __name__ == "__main__":
    unittest.main()
