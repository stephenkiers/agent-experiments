import os
import sqlite3
import tempfile
import unittest

from support import TRIP_STARTS, ServerTest

from club.db import SCHEMA, Database


class MeetingPoint(ServerTest):
    def points(self, trip):
        """The meeting point as the single trip and the list both show it."""
        listed = self.ok("GET", "/trips", self.chief)["trips"]
        return (self.ok("GET", f"/trips/{trip}", self.chief)["meeting_point"],
                next(item["meeting_point"] for item in listed if item["id"] == trip))

    def create(self, **extra):
        return self.call("POST", "/trips", self.chief,
                         {"title": "Ridge walk", "starts_at": TRIP_STARTS, "places": 2, **extra})

    def test_set_change_keep_and_clear(self):
        trip = self.create(meeting_point="  Car park by\nthe church ")[1]["id"]
        self.assertEqual(self.points(trip), ("Car park by the church",) * 2)
        self.ok("PATCH", f"/trips/{trip}", self.chief, {"places": 3})
        self.assertEqual(self.points(trip), ("Car park by the church",) * 2)
        reply = self.ok("PATCH", f"/trips/{trip}", self.chief, {"meeting_point": "Station"})
        self.assertEqual(reply["meeting_point"], "Station")
        self.ok("PATCH", f"/trips/{trip}", self.chief, {"meeting_point": ""})
        self.assertEqual(self.points(trip), ("", ""))

    def test_empty_when_not_given_and_members_see_it(self):
        trip = self.trip()
        self.assertEqual(self.points(trip), ("", ""))
        self.ok("PATCH", f"/trips/{trip}", self.chief, {"meeting_point": "Station"})
        member = self.member("Mary Jones")
        self.assertEqual(self.view(trip, member)["meeting_point"], "Station")

    def test_bad_values_are_refused_and_change_nothing(self):
        trip = self.create(meeting_point="x" * 200)[1]["id"]
        for value in (None, 5, True, ["a"], {}, "x" * 201, "\ud800"):
            for status, reply in (
                    self.create(meeting_point=value),
                    self.call("PATCH", f"/trips/{trip}", self.chief,
                              {"meeting_point": value})):
                self.assertEqual(status, 400, repr(value))
                self.assertIn("meeting point", reply["message"])
        self.assertEqual(len(self.ok("GET", "/trips", self.chief)["trips"]), 1)
        self.assertEqual(self.points(trip), ("x" * 200,) * 2)


class OlderDatabase(unittest.TestCase):
    def test_trips_saved_before_meeting_points_still_load(self):
        old_schema = SCHEMA.replace(
            ",  -- goes up when starts_at changes\n    meeting_point TEXT NOT NULL DEFAULT ''", "")
        self.assertNotIn("meeting_point", old_schema)
        with tempfile.TemporaryDirectory() as folder:
            connection = sqlite3.connect(os.path.join(folder, "club.db"))
            connection.executescript(old_schema)
            connection.execute("""INSERT INTO trips (title, description, starts_at, places)
                                  VALUES ('Old walk', '', '2027-05-10T08:00:00Z', 4)""")
            connection.commit()
            connection.close()
            Database(folder)
            with Database(folder).transaction() as db:  # a second start is harmless
                row = db.execute("SELECT title, meeting_point FROM trips").fetchone()
            self.assertEqual(tuple(row), ("Old walk", ""))


if __name__ == "__main__":
    unittest.main()
