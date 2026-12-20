import os
import sqlite3
import unittest

from tests.support import ClubTest, TRIP

PLACE = "Car park by the church"


class MeetingPoint(ClubTest):
    def create(self, **extra):
        body = {"title": "Peak walk", "starts_at": TRIP, "places": 5, **extra}
        return self.ok("POST", "/trips", body, self.org, status=201)["id"]

    def patch(self, trip, value):
        return self.ok("PATCH", f"/trips/{trip}", {"meeting_point": value}, self.org)

    def test_set_on_create_and_shown_to_members(self):
        t = self.create(meeting_point=PLACE)
        a = self.member("Ann")
        self.assertEqual(self.view(t, a)["meeting_point"], PLACE)
        listed = self.ok("GET", "/trips", session=a.session)["trips"]
        self.assertEqual(listed[0]["meeting_point"], PLACE)

    def test_empty_when_not_given(self):
        t = self.create()
        self.assertEqual(self.view(t)["meeting_point"], "")

    def test_patch_sets_keeps_and_clears_without_email(self):
        t = self.create()
        self.signup(t, self.member("Ann"))
        self.clear_mail()
        self.assertEqual(self.patch(t, PLACE)["meeting_point"], PLACE)
        self.ok("PATCH", f"/trips/{t}", {"title": "Dale walk"}, self.org)
        self.assertEqual(self.view(t)["meeting_point"], PLACE)
        self.assertEqual(self.patch(t, "")["meeting_point"], "")
        self.assertEqual(self.mail(), [])

    def test_kept_to_one_line(self):
        t = self.create(meeting_point="  Car park\r\nby the church \n")
        self.assertEqual(self.view(t)["meeting_point"], PLACE)

    def test_200_characters_fit_and_201_do_not(self):
        t = self.create(meeting_point="x" * 200)
        self.assertEqual(self.view(t)["meeting_point"], "x" * 200)
        self.refused(400, "PATCH", f"/trips/{t}", {"meeting_point": "y" * 201}, self.org)
        self.assertEqual(self.view(t)["meeting_point"], "x" * 200)

    def test_refused_values_change_nothing(self):
        t = self.create(meeting_point=PLACE)
        for bad in (None, 7, True, ["a"], {"a": 1}, "x" * 201):
            self.refused(400, "PATCH", f"/trips/{t}",
                         {"title": "Other", "meeting_point": bad}, self.org)
            self.refused(400, "POST", "/trips", {"title": "T", "starts_at": TRIP, "places": 1,
                                                 "meeting_point": bad}, self.org)
        self.assertEqual(self.view(t)["title"], "Peak walk")
        self.assertEqual(self.view(t)["meeting_point"], PLACE)
        self.assertEqual(len(self.ok("GET", "/trips", session=self.org)["trips"]), 1)

    def test_a_database_from_before_the_change_is_upgraded(self):
        t = self.create()
        self.app.stop()
        conn = sqlite3.connect(os.path.join(self.data, "club.db"))
        conn.execute("ALTER TABLE trips DROP COLUMN meeting_point")
        conn.commit()
        conn.close()
        self.boot()
        self.assertEqual(self.view(t)["meeting_point"], "")
        self.assertEqual(self.patch(t, PLACE)["meeting_point"], PLACE)


if __name__ == "__main__":
    unittest.main()
