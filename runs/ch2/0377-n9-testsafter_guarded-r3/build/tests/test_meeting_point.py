import sqlite3
import unittest

from helpers import START, ClubTest


class MeetingPoint(ClubTest):
    def show(self, trip):
        """The meeting point as the single trip and the list give it."""
        one = self.call("GET", f"/trips/{trip}", self.boss)["meeting_point"]
        listed = self.call("GET", "/trips", self.boss)["trips"]
        self.assertEqual([t["meeting_point"] for t in listed if t["id"] == trip], [one])
        return one

    def create(self, **extra):
        return self.call("POST", "/trips", self.boss,
                         {"title": "Ridge walk", "starts_at": START, "places": 2, **extra})["id"]

    def patch(self, trip, **body):
        self.call("PATCH", f"/trips/{trip}", self.boss, body)

    def test_set_keep_change_and_clear(self):
        trip = self.create(meeting_point="  Car park by the church ")
        self.assertEqual(self.show(trip), "Car park by the church")
        self.patch(trip, title="Valley walk")
        self.assertEqual(self.show(trip), "Car park by the church")
        self.patch(trip, meeting_point="Station")
        self.assertEqual(self.show(trip), "Station")
        self.patch(trip, meeting_point="")
        self.assertEqual(self.show(trip), "")

    def test_empty_when_not_given_and_members_see_it(self):
        trip = self.create()
        self.assertEqual(self.show(trip), "")
        self.patch(trip, meeting_point="x" * 200)
        ann = self.member("Ann Ash")
        view = self.call("GET", f"/trips/{trip}", ann["session"])
        self.assertEqual(view["meeting_point"], "x" * 200)

    def test_bad_values_are_refused_and_nothing_changes(self):
        trip = self.create(meeting_point="Station")
        for bad in (None, 5, ["Station"], "x" * 201, "Car park\nby the church"):
            with self.subTest(bad=bad):
                self.refused("invalid_request", "PATCH", f"/trips/{trip}", self.boss,
                             {"title": "Changed", "meeting_point": bad})
                self.refused("invalid_request", "POST", "/trips", self.boss,
                             {"title": "Other", "starts_at": START, "places": 1,
                              "meeting_point": bad})
        self.assertEqual(self.show(trip), "Station")
        listed = self.call("GET", "/trips", self.boss)["trips"]
        self.assertEqual([t["title"] for t in listed], ["Ridge walk"])

    def test_database_from_before_the_change_is_upgraded(self):
        trip = self.create()
        self.app.close()
        db = sqlite3.connect(self.data / "club.db")
        db.execute("ALTER TABLE trips DROP COLUMN meeting_point")
        db.commit()
        db.close()
        self.open_app()
        self.assertEqual(self.show(trip), "")
        self.patch(trip, meeting_point="Station")
        self.assertEqual(self.show(trip), "Station")


if __name__ == "__main__":
    unittest.main()
