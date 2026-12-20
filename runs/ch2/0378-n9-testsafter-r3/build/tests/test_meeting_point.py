import os
import sqlite3
import unittest

from support import ClubTest

PLACE = "Car park by the church"


class MeetingPointTest(ClubTest):
    def create(self, **extra):
        return self.call("POST", "/trips", self.boss, {
            "title": "Walk", "starts_at": "2027-05-01T08:00:00Z", "places": 5, **extra})

    def patch(self, trip, data):
        return self.call("PATCH", f"/trips/{trip}", self.boss, data)

    def point(self, trip):
        return self.show(trip, self.boss)["meeting_point"]

    def test_set_shown_to_members_changed_and_cleared(self):
        trip = self.create(meeting_point=PLACE)[1]["id"]
        ann = self.member("Ann")
        self.assertEqual(self.show(trip, ann[1])["meeting_point"], PLACE)
        listed = self.ok("GET", "/trips", ann[1])["trips"]
        self.assertEqual(listed[0]["meeting_point"], PLACE)
        self.assertEqual(self.patch(trip, {"meeting_point": "The station"})[0], 200)
        self.assertEqual(self.point(trip), "The station")
        self.patch(trip, {"title": "Longer walk"})
        self.assertEqual(self.point(trip), "The station")
        self.patch(trip, {"meeting_point": ""})
        self.assertEqual(self.point(trip), "")

    def test_none_given_is_empty(self):
        self.assertEqual(self.point(self.trip()), "")

    def test_kept_to_one_line_of_at_most_200_characters(self):
        trip = self.create(meeting_point="  Car park\r\nby the church ")[1]["id"]
        self.assertEqual(self.point(trip), PLACE)
        self.assertEqual(self.patch(trip, {"meeting_point": "x" * 200})[0], 200)
        self.assertEqual(self.point(trip), "x" * 200)

    def test_bad_values_are_refused_and_change_nothing(self):
        trip = self.create(meeting_point=PLACE)[1]["id"]
        for value in (None, 7, True, ["a"], {}, "x" * 201):
            with self.subTest(value=value):
                self.assertEqual(self.create(meeting_point=value)[0], 400)
                self.assertEqual(
                    self.patch(trip, {"title": "New", "meeting_point": value})[0], 400)
                shown = self.show(trip, self.boss)
                self.assertEqual((shown["title"], shown["meeting_point"]), ("Walk", PLACE))
        self.assertEqual(len(self.ok("GET", "/trips", self.boss)["trips"]), 1)

    def test_members_cannot_set_it(self):
        trip = self.trip()
        ann = self.member("Ann")
        status, _ = self.call("PATCH", f"/trips/{trip}", ann[1], {"meeting_point": PLACE})
        self.assertEqual(status, 403)

    def test_database_from_before_the_change_is_upgraded(self):
        trip = self.trip()
        self.club.db.close()
        old = sqlite3.connect(os.path.join(self.dir, "club.db"))
        old.execute("ALTER TABLE trips DROP COLUMN meeting_point")
        old.commit()
        old.close()
        self.start()
        self.assertEqual(self.point(trip), "")
        self.assertEqual(self.patch(trip, {"meeting_point": PLACE})[0], 200)
        self.club.db.close()
        self.start()  # upgrading happens only once
        self.assertEqual(self.point(trip), PLACE)


if __name__ == "__main__":
    unittest.main()
