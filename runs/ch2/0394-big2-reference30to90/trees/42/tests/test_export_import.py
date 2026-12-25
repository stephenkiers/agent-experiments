"""Saving, export, import, start-up settings and the web layer."""

import json
import os
import subprocess
import sys
import unittest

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

    def test_meal_dates_are_exported_and_older_exports_still_load(self):
        _, _, walk = self.fill()
        self.ok("PATCH", f"/trips/{walk}/meals/1", {"date": "2027-05-01"})
        data = self.export()
        meal = data["meal_plans"][str(walk)]["meals"][0]
        self.assertEqual(meal["date"], "2027-05-01")
        del meal["date"]  # as an export made before meals had dates
        self.import_into_fresh_folder(json.dumps(data))
        self.assertIsNone(self.ok("GET", f"/trips/{walk}/meals")["meals"][0]["date"])

    def test_categories_are_exported_and_older_exports_still_load(self):
        _, _, walk = self.fill()
        self.ok("PATCH", f"/trips/{walk}/costs/1", {"category": "travel"})
        data = self.export()
        cost = data["ledgers"][str(walk)]["costs"][0]
        self.assertEqual(cost["category"], "travel")
        del cost["category"]  # as an export made before costs had categories
        self.import_into_fresh_folder(json.dumps(data))
        self.assertIsNone(self.ok("GET", f"/trips/{walk}/costs")["costs"][0]["category"])

    def test_restart_keeps_everything_and_ignores_the_import_file(self):
        self.fill()
        before = self.export()
        self.open(IMPORT_FILE=str(self.data / "missing.json"))
        self.assertEqual(self.export(), before)

    def test_import_does_not_remind_again(self):
        self.fill()
        self.at(LATE)
        data = self.export()
        self.import_into_fresh_folder(json.dumps(data))
        self.at(LATE)
        self.assertEqual(self.mails("reminder"), [])

    def test_export_has_no_sessions_and_is_for_organisers(self):
        ann = self.member("Ann Lee")
        self.assertNotIn("sessions", self.export())
        self.refused(403, "GET", "/export", who=ann)

    def test_bad_import_stops_the_start(self):
        for text in ["not json", "[]", "{}", '{"members": [{}]}']:
            with self.subTest(text=text):
                source = self.data / "bad.json"
                source.write_text(text)
                with self.assertRaises(StartupProblem):
                    self.open(DATA_DIR=str(self.data / "new"), IMPORT_FILE=str(source))

    def test_damaged_saved_records_stop_the_start(self):
        (self.data / "state.json").write_text("{")
        with self.assertRaises(StartupProblem):
            self.open()

    def test_organiser_log(self):
        ann = self.member("Ann Lee")
        entry = self.ok("GET", "/log")["log"][-1]
        self.assertEqual((entry["by"], entry["action"], entry["member"]),
                         ("boss@example.org", "added a member", "ann@example.org"))
        self.refused(403, "GET", "/log", who=ann)

    def test_removed_first_organiser_stays_removed(self):
        other = self.member("Zed Poe", organiser=True)
        self.ok("DELETE", "/members/1", who=other)
        self.open()
        self.refused(401, "GET", "/trips", who=1)
        self.assertEqual(len(self.office.record.members), 2)


class SettingsTest(ClubTest):
    def test_bad_settings_stop_the_start(self):
        for config in ["{", "[]", '{"timezone": "Mars/Base"}', '{"reminder_hour": 24}',
                       '{"claim_hours": -1}', '{"guest_limit": 1.5}', '{"cabin_fill": "random"}',
                       '{"late_dropout_pays": "yes"}', '{"currency_symbol": ""}', '{"meal_lock_hours": "1"}',
                       '{"meal_kinds": []}', '{"shopping_steps": {"g": 0}}',
                       '{"diet_fallbacks": {"a": "b"}}']:
            with self.subTest(config=config):
                (self.data / "config.json").write_text(config)
                with self.assertRaises(StartupProblem):
                    self.open()

    def test_server_exits_with_one_line(self):
        (self.data / "config.json").write_text("{")
        result = subprocess.run([sys.executable, str(HOME / "server.py")], capture_output=True, text=True,
                                timeout=30, env={**os.environ, "DATA_DIR": str(self.data), "PORT": "0"})
        self.assertEqual(result.returncode, 2)
        self.assertEqual(len(result.stderr.strip().splitlines()), 1)


class WebTest(ClubTest):
    def test_health_addresses_and_bad_bodies(self):
        self.assertEqual(self.ok("GET", "/health/", who=None), {"status": "ready"})
        self.refused(404, "GET", "/nowhere")
        self.refused(404, "PUT", "/trips")
        self.refused(400, "POST", "/trips", raw=b"{oops")
        self.refused(400, "POST", "/trips", raw=b"[1]")


if __name__ == "__main__":
    unittest.main()
