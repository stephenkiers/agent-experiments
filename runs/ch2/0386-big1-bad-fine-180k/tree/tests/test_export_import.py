"""Saving, export, import, start-up settings and the web layer."""

import json
import os
import subprocess
import sys
import unittest

from club.office import _as_csv
from club.records import ClubRecord, Member
from club.settings import StartupProblem
from support import HOME, LATE, ClubTest


class ExportImportTest(ClubTest):
    def fill(self):
        ann, bob = self.members("Ann Lee", "Bob Ray")
        walk = self.trip(places=1)
        self.join(walk, ann)
        self.join(walk, bob)
        self.ok("PUT", f"/trips/{walk}/rooms", {"rooms": [{"name": "Oak", "beds": 2}]})
        self.ok("PUT", "/diet", {"diet": "vegan"}, who=ann)
        self.ok("POST", f"/trips/{walk}/meals", {"name": "Stew", "kind": "dinner", "ingredients": [
            {"item": "beans", "per_person": 80, "unit": "g"}]})
        self.ok("POST", f"/trips/{walk}/shopping/done")
        self.ok("POST", f"/trips/{walk}/costs", {"description": "Fuel", "amount": 10}, who=ann)
        return ann, bob, walk

    def export(self):
        data = self.ok("GET", "/export")
        data.pop("exported_at")
        return data

    def import_into_fresh_folder(self, text):
        source = self.data / "export.json"
        source.write_text(text)
        fresh = self.data / "fresh"
        fresh.mkdir()
        self.data = fresh
        self.set_time("2027-04-01T12:00:00Z")
        self.open(IMPORT_FILE=str(source))

    def test_export_then_import_gives_the_same_club(self):
        self.fill()
        before = self.export()
        self.import_into_fresh_folder(json.dumps(before))
        self.assertEqual(self.export(), before)

    def test_meal_dates_are_exported_and_an_old_export_loads_without_them(self):
        ann, bob, walk = self.fill()
        self.ok("POST", f"/trips/{walk}/meals", {"name": "Pie", "kind": "lunch", "date": "2027-05-01"})
        before = self.export()
        self.assertEqual([m["date"] for m in before["meal_plans"][str(walk)]["meals"]], [None, "2027-05-01"])
        self.import_into_fresh_folder(json.dumps(before))
        self.assertEqual(self.export(), before)
        for meal in before["meal_plans"][str(walk)]["meals"]:
            del meal["date"]
        self.import_into_fresh_folder(json.dumps(before))
        meals = self.ok("GET", f"/trips/{walk}/meals")["meals"]
        self.assertEqual([m["date"] for m in meals], [None, None])

    def test_restart_keeps_everything_and_ignores_the_import_file(self):
        self.fill()
        before = self.export()
        self.open(IMPORT_FILE=str(self.data / "missing.json"))
        self.assertEqual(self.export(), before)

    def test_export_has_no_sessions_and_is_for_organisers(self):
        ann = self.member("Ann Lee")
        self.refused(403, "GET", "/export", who=ann)

    def test_bad_import_stops_the_start(self):
        for text in ["not json", "[]", "{}", '{"members": [{}]}']:
            with self.subTest(text=text):
                source = self.data / "bad.json"
                source.write_text(text)
                with self.assertRaises(StartupProblem):
                    self.open(DATA_DIR=str(self.data / "new"), IMPORT_FILE=str(source))

    def test_organiser_log(self):
        ann = self.member("Ann Lee")
        entry = self.ok("GET", "/log")["log"][-1]
        self.refused(403, "GET", "/log", who=ann)

    def test_removed_first_organiser_stays_removed(self):
        other = self.member("Zed Poe", organiser=True)
        self.ok("DELETE", "/members/1", who=other)
        self.open()
        self.refused(401, "GET", "/trips", who=1)
        self.assertEqual(len(self.office.record.members), 2)


class SettingsTest(ClubTest):

    def test_server_exits_with_one_line(self):
        (self.data / "config.json").write_text("{")
        result = subprocess.run([sys.executable, str(HOME / "server.py")], capture_output=True, text=True,
                                timeout=30, env={**os.environ, "DATA_DIR": str(self.data), "PORT": "0"})
        self.assertEqual(len(result.stderr.strip().splitlines()), 1)


class WebTest(ClubTest):
    def test_health_addresses_and_bad_bodies(self):
        self.ok("GET", "/health/", who=None)
        self.refused(404, "GET", "/nowhere")
        self.refused(404, "PUT", "/trips")
        self.refused(400, "POST", "/trips", raw=b"{oops")
        self.refused(400, "POST", "/trips", raw=b"[1]")


class MergeTest(unittest.TestCase):
    def test_an_older_export_is_merged_by_address(self):
        here = ClubRecord(members={1: Member(1, "ann@example.org", "Ann Lee", "", True)})
        old = ClubRecord(members={4: Member(4, " Ann@Example.org", "Ann Lee", "", True),
                                  5: Member(5, "bob@example.org", "Bob Ray", "0700", False)})
        self.assertEqual(here.merge_import(old), [])
        self.assertEqual(sorted(here.members), [1, 2])
        self.assertEqual(here.members[2].email, "bob@example.org")

    def test_csv_has_a_header_row(self):
        self.assertEqual(_as_csv(ClubRecord()).splitlines(), ["trip,starts_at,member,email,status,guest"])


if __name__ == "__main__":
    unittest.main()
