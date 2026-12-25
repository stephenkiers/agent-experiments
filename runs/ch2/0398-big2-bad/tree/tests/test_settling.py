"""Settling the costs of a trip: the sums, the payments and who is told."""

import unittest
from datetime import datetime, timezone

from club.ledger import Cost, Ledger
from club.records import Booking, ClubRecord, Member, Trip
from club.refusals import Refusal
from club.settings import CLUB_DEFAULTS, ClubSettings
from club.settling import fewest_payments, figures_for, part_of, settle_trip, show_amount, split_equally

START = datetime(2027, 5, 1, 8, tzinfo=timezone.utc)
AFTER = datetime(2027, 5, 2, 8, tzinfo=timezone.utc)


def club():
    people = [Member(1, "boss@example.org", "Boss", "", True), Member(2, "ann@example.org", "Ann Lee", "", False),
              Member(3, "bob@example.org", "Bob Ray", "", False)]
    trip = Trip(1, "Peak walk", START, 10, 1, [1], going=[Booking(2), Booking(3, "Gus")])
    ledger = Ledger([Cost(1, "Fuel", 3000, 2, 2, "2027-04-01T12:00:00Z")])
    return ClubRecord({person.id: person for person in people}, {1: trip}, ledgers={1: ledger}), trip


class SettlingTest(unittest.TestCase):
    settings = ClubSettings(**CLUB_DEFAULTS)

    def test_odd_pennies_go_to_the_first(self):
        self.assertEqual(split_equally(100, [1, 2, 3]), [34, 33, 33])
        self.assertEqual(part_of(1001, 50), 501)
        self.assertEqual(show_amount(-1234, "€"), "-€12.34")

    def test_payments_settle_everyone(self):
        balances = {1: 500, 2: -500, 3: 300, 4: -200, 5: -100}
        payments = fewest_payments([{"member_id": m, "balance_pence": b} for m, b in balances.items()])
        self.assertEqual(len(payments), 3)

    def test_a_guest_is_paid_for_by_the_member(self):
        record, trip = club()
        figures = figures_for(record, trip, record.members[3], self.settings)
        self.assertEqual(figures["shares"][0]["owes_pence"], 2000)
        self.assertEqual(figures["payments"][0]["to_name"], "Ann L.")

    def test_settling_tells_each_person_who_owes(self):
        record, trip = club()
        with self.assertRaises(Refusal):
            settle_trip(record, trip, self.settings, START.replace(day=1, hour=7))
        told = settle_trip(record, trip, self.settings, AFTER)
        self.assertEqual([(entry.member_id, entry.details["amount"]) for entry in told], [(3, "£20.00")])
        self.assertEqual(settle_trip(record, trip, self.settings, AFTER), [])


if __name__ == "__main__":
    unittest.main()
