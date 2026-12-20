"""Change 1: where each walk meets."""
import os
import sqlite3

from tests.support import ClubTest

PLACE = "Car park by the church"


class MeetingPoint(ClubTest):
    def new(self, **extra):
        body = {"title": "Hill walk", "starts_at": "2027-05-01T08:00:00Z", "places": 2, **extra}
        return self.call("POST", "/trips", body, self.boss, 201)["id"]

    def change(self, trip, expect=200, **body):
        return self.call("PATCH", f"/trips/{trip}", body, self.boss, expect)

    def point(self, trip, who=None):
        return self.view(trip, who)["meeting_point"]

    def test_set_on_creation_and_shown_to_everyone(self):
        trip = self.new(meeting_point=PLACE)
        mary = self.member("Mary Oakes")
        self.assertEqual(self.point(trip), PLACE)
        self.assertEqual(self.point(trip, mary), PLACE)
        listed = self.call("GET", "/trips", who=mary)["trips"]
        self.assertEqual(listed[0]["meeting_point"], PLACE)

    def test_empty_when_not_given(self):
        self.assertEqual(self.point(self.new()), "")

    def test_changed_kept_and_cleared(self):
        trip = self.new()
        self.change(trip, meeting_point=PLACE)
        self.change(trip, title="Longer walk")
        self.assertEqual(self.point(trip), PLACE)
        self.change(trip, meeting_point="")
        self.assertEqual(self.point(trip), "")

    def test_kept_to_one_line(self):
        trip = self.new(meeting_point="  Car park\r\nby the church ")
        self.assertEqual(self.point(trip), PLACE)

    def test_two_hundred_characters_at_most(self):
        trip = self.new(meeting_point="x" * 200)
        self.assertEqual(self.point(trip), "x" * 200)
        reply = self.change(trip, 400, meeting_point="y" * 201)
        self.assertTrue(reply["message"])
        self.assertEqual(self.point(trip), "x" * 200)

    def test_not_text_is_refused_and_nothing_changes(self):
        trip = self.new(meeting_point=PLACE)
        for value in (None, 5, True, ["a"], {"a": 1}):
            reply = self.change(trip, 400, meeting_point=value, title="Changed")
            self.assertTrue(reply["message"])
            self.call("POST", "/trips", {"title": "a", "starts_at": "2027-05-01T08:00:00Z",
                                         "places": 1, "meeting_point": value}, self.boss, 400)
        self.assertEqual(self.view(trip)["title"], "Hill walk")
        self.assertEqual(self.point(trip), PLACE)
        self.assertEqual(len(self.call("GET", "/trips", who=self.boss)["trips"]), 1)

    def test_changing_it_sends_no_email(self):
        trip = self.new()
        self.signup(trip, self.member("Mary Oakes"))
        before = len(self.mail())
        self.change(trip, meeting_point=PLACE)
        self.assertEqual(len(self.mail()), before)

    def test_database_from_before_the_change_still_works(self):
        trip = self.new()
        self.app.close()
        old = sqlite3.connect(os.path.join(self.dir, "club.db"))
        columns = [row[1] for row in old.execute("PRAGMA table_info(trips)")]
        if "meeting_point" in columns:  # put the table back as it used to be
            old.execute("ALTER TABLE trips DROP COLUMN meeting_point")
        old.commit()
        old.close()
        self.start()
        self.assertEqual(self.point(trip), "")
        self.change(trip, meeting_point=PLACE)
        self.restart()
        self.assertEqual(self.point(trip), PLACE)
        self.assertEqual(self.point(self.new()), "")
