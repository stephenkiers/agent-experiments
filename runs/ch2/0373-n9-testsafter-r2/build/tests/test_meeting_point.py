import unittest

from support import ServerTest


class MeetingPoint(ServerTest):
    def point(self, trip):
        shown = self.show(trip, self.boss)["meeting_point"]
        listed = self.ok("GET", "/trips", session=self.boss)["trips"]
        self.assertEqual(next(t for t in listed if t["id"] == trip)["meeting_point"], shown)
        return shown

    def create(self, **extra):
        body = {"title": "Hill walk", "starts_at": "2027-05-10T08:00:00Z", "places": 2, **extra}
        return self.ok("POST", "/trips", body, self.boss)["id"]

    def patch(self, trip, **body):
        self.ok("PATCH", f"/trips/{trip}", body, self.boss)

    def test_set_change_keep_and_clear(self):
        self.assertEqual(self.point(self.create()), "")
        trip = self.create(meeting_point="Car park by the church")
        self.assertEqual(self.point(trip), "Car park by the church")
        self.patch(trip, meeting_point="Station")
        self.patch(trip, title="Long walk")
        self.assertEqual(self.point(trip), "Station")
        self.patch(trip, meeting_point="")
        self.assertEqual(self.point(trip), "")

    def test_kept_to_one_line(self):
        trip = self.create(meeting_point="  Car park\r\nby the\u2028church \n")
        self.assertEqual(self.point(trip), "Car park by the church")

    def test_length_limit(self):
        trip = self.create(meeting_point="x" * 200)
        self.assertEqual(self.point(trip), "x" * 200)
        self.patch(trip, meeting_point=" " + "y" * 200 + "\n")
        self.assertEqual(self.point(trip), "y" * 200)

    def test_bad_values_are_refused_and_change_nothing(self):
        trip = self.create(meeting_point="Station")
        new = {"title": "Other", "starts_at": "2027-05-11T08:00:00Z", "places": 1}
        for value in (None, 5, True, ["Station"], {}, "x" * 201):
            with self.subTest(value=value):
                self.refused("bad_request", "PATCH", f"/trips/{trip}",
                             {"title": "Changed", "meeting_point": value}, self.boss)
                self.refused("bad_request", "POST", "/trips",
                             {**new, "meeting_point": value}, self.boss)
        self.assertEqual(self.point(trip), "Station")
        self.assertEqual(self.show(trip, self.boss)["title"], "Hill walk")
        self.assertEqual(len(self.ok("GET", "/trips", session=self.boss)["trips"]), 1)

    def test_appears_in_email(self):
        trip = self.create(meeting_point="Car park by the church")
        _, mary = self.member("Mary Obi")
        self.signup(trip, mary)
        self.assertIn("Meeting point: Car park by the church",
                      self.mail("going", "mary@example.org")[0]["body"])


if __name__ == "__main__":
    unittest.main()
