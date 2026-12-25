"""Who is going, who is waiting, and what each person sees of a trip."""

import unittest
from datetime import datetime, timezone

from club.places import TripPlaces
from club.records import ClubRecord, Member, Trip
from club.settings import CLUB_DEFAULTS, ClubSettings

NOW = datetime(2027, 4, 1, 12, tzinfo=timezone.utc)


class PlacesTest(unittest.TestCase):
    def setUp(self):
        self.boss = Member(1, "boss@example.org", "Boss", "", True)
        self.ann = Member(2, "ann@example.org", "Ann Lee", "0700", False)
        self.bob = Member(3, "bob@example.org", "Bob Ray", "", False)
        self.trip = Trip(1, "Peak walk", datetime(2027, 5, 1, 8, tzinfo=timezone.utc), 2, 1, [1])
        record = ClubRecord({1: self.boss, 2: self.ann, 3: self.bob}, {1: self.trip})
        self.places = TripPlaces(record, self.trip, ClubSettings(**CLUB_DEFAULTS), NOW)

    def test_a_guest_takes_a_second_place(self):
        self.places.sign_up(self.ann, "Gus")
        self.assertEqual(self.places.places_taken(), 2)
        self.assertEqual(self.places.sign_up(self.bob), {"status": "waiting", "position": 1})

    def test_the_first_waiting_moves_up(self):
        self.places.sign_up(self.ann, "Gus")
        self.places.sign_up(self.bob)
        self.places.drop_out(self.ann)
        self.assertEqual([member.name for member in self.places.going()], ["Bob Ray"])
        self.assertEqual([entry.member_id for entry in self.places.notices], [3])

    def test_what_each_person_sees(self):
        self.places.sign_up(self.ann, "Gus")
        self.assertEqual(self.places.view(self.ann)["going"], [{"name": "Ann L."}])
        self.assertEqual(self.places.view(self.boss)["going"][0]["phone"], "0700")
        self.assertNotIn("going", self.places.view(self.bob))

    def test_reminder_time(self):
        self.assertEqual(self.places.reminder_time().astimezone(timezone.utc),
                         datetime(2027, 4, 29, 8, tzinfo=timezone.utc))


if __name__ == "__main__":
    unittest.main()
