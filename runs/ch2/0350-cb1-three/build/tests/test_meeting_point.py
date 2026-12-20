import json

from .helpers import ClubTest

SPOT = "Car park by the church"


class MeetingPointTest(ClubTest):
    def test_set_read_and_clear(self):
        trip = self.trip(meeting_point=SPOT)
        self.assertEqual(self.show(trip)["meeting_point"], SPOT)
        self.assertEqual(self.call("GET", "/trips")[1]["trips"][0]["meeting_point"], SPOT)
        self.call("PATCH", f"/trips/{trip}", {"title": "New name"})
        self.assertEqual(self.show(trip)["meeting_point"], SPOT)
        self.assertEqual(self.call("PATCH", f"/trips/{trip}", {"meeting_point": ""})[0], 200)
        self.assertEqual(self.show(trip)["meeting_point"], "")

    def test_none_given(self):
        self.assertEqual(self.show(self.trip())["meeting_point"], "")

    def test_bad_values_are_refused_and_change_nothing(self):
        trip = self.trip(meeting_point=SPOT)
        for bad in (5, None, ["a"], "x" * 201, "two\nlines", "two\u2028lines"):
            status, reply = self.call("PATCH", f"/trips/{trip}", {"meeting_point": bad, "title": "Changed"})
            self.assertEqual(status, 400, repr(bad))
            self.assertTrue(reply["message"])
            body = {"title": "T", "starts_at": "2027-05-01T08:00:00Z", "places": 1, "meeting_point": bad}
            self.assertEqual(self.call("POST", "/trips", body)[0], 400, repr(bad))
        self.assertEqual(self.show(trip)["title"], "Ridge walk")
        self.assertEqual(self.show(trip)["meeting_point"], SPOT)
        self.assertEqual(len(self.call("GET", "/trips")[1]["trips"]), 1)
        self.assertEqual(self.call("PATCH", f"/trips/{trip}", {"meeting_point": "x" * 200})[0], 200)

    def test_export_and_import_old_and_new(self):
        trip = self.trip(meeting_point=SPOT)
        export = self.call("GET", "/export")[1]
        self.assertEqual(export["trips"][0]["meeting_point"], SPOT)
        for name, expected in (("new", SPOT), ("old", "")):
            if name == "old":
                del export["trips"][0]["meeting_point"]
            path = self.folder / f"{name}.json"
            path.write_text(json.dumps(export))
            self.open(self.folder / name, IMPORT_FILE=str(path))
            self.assertEqual(self.show(trip)["meeting_point"], expected)
