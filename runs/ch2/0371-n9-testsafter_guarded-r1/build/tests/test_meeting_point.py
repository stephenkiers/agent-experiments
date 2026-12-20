import json
import sqlite3
import unittest

from helpers import BOSS, ClubTest

from club import members, transfer
from club.app import App
from club.db import SCHEMA, Database


class MeetingPoint(ClubTest):
    def shown(self, trip, session=None):
        return self.call("GET", f"/trips/{trip}", session or self.boss)["meeting_point"]

    def test_set_change_clear_and_shown_everywhere(self):
        a = self.member("Ann A")
        trip = self.trip()
        self.assertEqual(self.shown(trip), "")
        before = len(self.outbox())
        self.call("PATCH", f"/trips/{trip}", self.boss,
                  {"meeting_point": " Car park by\nthe church "})
        self.assertEqual(self.shown(trip, a[2]), "Car park by the church")
        self.assertEqual(len(self.outbox()), before)
        self.call("PATCH", f"/trips/{trip}", self.boss, {"title": "Hill"})
        listed = self.call("GET", "/trips", a[2])["trips"][0]
        self.assertEqual(listed["meeting_point"], "Car park by the church")
        self.call("PATCH", f"/trips/{trip}", self.boss, {"meeting_point": ""})
        self.assertEqual(self.shown(trip), "")

    def test_set_when_creating_and_bad_values_refused(self):
        body = {"title": "Ridge", "starts_at": "2027-05-01T08:00:00Z", "places": 1}
        trip = self.call("POST", "/trips", self.boss, dict(body, meeting_point="x" * 200))["id"]
        self.assertEqual(self.shown(trip), "x" * 200)
        for bad in ("x" * 201, 5, None, ["Church"]):
            for method, path, sent in (("POST", "/trips", dict(body, meeting_point=bad)),
                                       ("PATCH", f"/trips/{trip}", {"meeting_point": bad})):
                reply = self.call(method, path, self.boss, sent, expect=400)
                self.assertIn("meeting point", reply["message"])
        self.assertEqual(self.shown(trip), "x" * 200)
        self.assertEqual(len(self.call("GET", "/trips", self.boss)["trips"]), 1)

    def test_database_from_before_is_upgraded(self):
        folder = self.data / "old"
        folder.mkdir()
        old = sqlite3.connect(folder / "club.db")
        old.executescript(SCHEMA.replace(",\n    meeting_point TEXT NOT NULL DEFAULT ''", ""))
        old.execute("INSERT INTO trips (title, starts_at, places) VALUES ('Old', 'x', 1)")
        old.commit()
        old.close()
        for _ in range(2):      # the second start must not try to add it again
            db = Database(folder)
            row = db.conn.execute("SELECT title, meeting_point FROM trips").fetchone()
            self.assertEqual(tuple(row), ("Old", ""))
            db.close()


class ExportAndImport(ClubTest):
    def exported(self):
        a, b = self.member("Ann A"), self.member("Bob B")
        trip = self.trip()
        self.call("PATCH", f"/trips/{trip}", self.boss, {"meeting_point": "Church"})
        self.signup(trip, a)
        self.signup(trip, b)
        return self.call("GET", "/export", self.boss)

    def restore(self, data):
        path = self.data / "export.json"
        path.write_text(json.dumps(data))
        app = App(self.data / "restored")
        self.addCleanup(app.db.close)
        with app.work() as work:
            transfer.load(work, path)
        with app.work() as work:
            members.seed_first_organiser(work, "someone.else@example.org")
            return transfer.export(work)

    def test_round_trip(self):
        data = self.exported()
        self.assertEqual(data["trips"][0]["meeting_point"], "Church")
        self.assertNotIn("tokens", data)
        self.assertEqual(self.restore(data), data)

    def test_export_without_meeting_points_still_loads(self):
        data = self.exported()
        del data["trips"][0]["meeting_point"]
        self.assertEqual(self.restore(data)["trips"][0]["meeting_point"], "")

    def test_bad_file_imports_nothing(self):
        data = self.exported()
        data["bookings"][0]["nonsense"] = 1
        with self.assertRaises(transfer.ImportFailed):
            self.restore(data)
        app = App(self.data / "restored")
        self.addCleanup(app.db.close)
        with app.work() as work:
            self.assertEqual(transfer.export(work)["members"], [])

    def test_ignored_when_there_are_records_already(self):
        with self.app.work() as work:
            transfer.load(work, self.data / "no-such-file.json")
        self.assertEqual(self.call("GET", "/export", self.boss)["members"][0]["email"], BOSS)

    def test_only_organisers_can_export(self):
        a = self.member("Ann A")
        self.call("GET", "/export", a[2], expect=403)
        self.call("GET", "/export", expect=401)


if __name__ == "__main__":
    unittest.main()
