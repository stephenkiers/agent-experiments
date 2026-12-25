import json
from support import ClubTest


class MeetingPoint(ClubTest):
    def test_set_clear_and_show(self):
        t = self.trip()
        self.assertEqual(self.ok("GET", f"/trips/{t}")["meeting_point"], "")
        self.ok("PATCH", f"/trips/{t}", {"meeting_point": "Car park by the church"})
        self.assertEqual(self.ok("GET", "/trips")["trips"][0]["meeting_point"], "Car park by the church")
        self.ok("PATCH", f"/trips/{t}", {"title": "Other"})
        self.assertEqual(self.ok("GET", f"/trips/{t}")["meeting_point"], "Car park by the church")
        self.ok("PATCH", f"/trips/{t}", {"meeting_point": ""})
        self.assertEqual(self.ok("GET", f"/trips/{t}")["meeting_point"], "")

    def test_on_create_and_refusals(self):
        r = self.ok("POST", "/trips", {"title": "A", "starts_at": "2027-05-01T08:00:00Z", "places": 3,
                                       "meeting_point": "Pier"})
        self.assertEqual(self.ok("GET", f"/trips/{r['id']}")["meeting_point"], "Pier")
        t = self.trip()
        for bad in (5, "x" * 201, ["a"]):
            self.refused(400, "PATCH", f"/trips/{t}", {"meeting_point": bad})
        self.ok("PATCH", f"/trips/{t}", {"meeting_point": "x" * 200})

    def test_export_and_old_export(self):
        t = self.trip()
        self.ok("PATCH", f"/trips/{t}", {"meeting_point": "Pier"})
        export = self.ok("GET", "/export")
        self.assertEqual(export["trips"][0]["meeting_point"], "Pier")
        del export["trips"][0]["meeting_point"]
        (self.data / "old.json").write_text(json.dumps(export))
        (self.data / "state.json").unlink()
        self.open(IMPORT_FILE=str(self.data / "old.json"))
        self.assertEqual(self.ok("GET", f"/trips/{t}")["meeting_point"], "")
