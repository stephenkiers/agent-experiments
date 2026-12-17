"""Tests for GET /export and starting a new server from the file with IMPORT_FILE.

Run from the repository root:  python3 -m unittest discover -s tests -t .
"""

import json
import os
import shutil
import tempfile

from club.app import App
from club.mail import ModuleSender
from club.settings import load_settings
from club.store import StoreError
from tests import failing_sender
from tests.test_bookings import IN_LATE_WINDOW, BookingHelpers
from tests.test_members import BOSS
from tests.test_reminders import REMINDER_DUE
from tests.test_trips import LATER, SOON


class TransferHelpers(BookingHelpers):
    def export(self, headers=None):
        return self.get("/export", headers)

    def new_data_dir(self):
        folder = tempfile.mkdtemp(prefix="club-import-")
        self.addCleanup(shutil.rmtree, folder, ignore_errors=True)
        with open(os.path.join(folder, "now.txt"), "w") as handle:
            with open(os.path.join(self.data_dir, "now.txt")) as source:
                handle.write(source.read())
        return folder

    def import_into(self, exported, data_dir, **env):
        path = os.path.join(data_dir, "..", os.path.basename(data_dir) + "-export.json")
        with open(path, "w") as handle:
            json.dump(exported, handle)
        self.addCleanup(os.remove, path)
        self.data_dir = data_dir
        self.app = App(load_settings(self.env(IMPORT_FILE=path, **env)))
        self.boss = self.log_in(self.app, BOSS)
        return self.app

    def build_club(self):
        """A club with a bit of everything worth carrying across."""
        ids = {}
        ids["a"], self.a = self.member("ann@example.com", "Ann Lee")
        ids["b"], self.b = self.member("bob@example.com", "Bob Ray")
        ids["c"], self.c = self.member("cat@example.com", "Cat Fox")
        ids["d"], _ = self.member("dan@example.com", "Dan Oak")
        ids["e"], _ = self.member("eve@example.com", "Eve Elm", organiser=True)
        ids["gone"], _ = self.member("gone@example.com", "Gone Away")
        ids["wiped"], _ = self.member("wiped@example.com", "Wiped Out")
        self.call(self.app, "DELETE", f"/members/{ids['gone']}", headers=self.boss)
        self.call(self.app, "POST", f"/members/{ids['wiped']}/erase", headers=self.boss)

        soon = self.create("Soon walk", SOON, places=2)
        later = self.create("Later walk", LATER, places=3)
        dropped = self.create("Dropped walk", LATER, places=3)
        self.call(self.app, "PATCH", f"/trips/{later}", {"contacts": [1, ids["e"]]},
                  headers=self.boss)
        self.signup(soon, self.a, guest_name="Gus")
        self.signup(soon, self.b)
        self.signup(soon, self.c)
        self.signup(later, self.c)
        self.signup(later, self.boss, member_id=ids["d"])
        self.signup(dropped, self.a)
        self.call(self.app, "POST", f"/trips/{dropped}/cancel", headers=self.boss)

        # Some mail fails for good, including a login link (which is never exported).
        working = self.app.mailer.sender
        self.app.mailer.sender = ModuleSender(failing_sender)
        self.signup(later, self.b)
        self.call(self.app, "POST", "/login/request", {"email": "ann@example.com"})
        self.set_now("2027-05-02T09:00:00Z")
        self.app.runner.tick()
        self.app.mailer.sender = working
        return ids, soon, later, dropped


class ExportTests(TransferHelpers):
    def test_export_has_everything_agreed_and_nothing_else(self):
        ids, soon, later, dropped = self.build_club()
        exported = self.export()
        self.assertEqual(set(exported),
                         {"format_version", "members", "trips", "log", "mail_failures"})
        self.assertEqual(exported["format_version"], 1)
        by_email = {m["email"]: m for m in exported["members"]}
        self.assertEqual(by_email["ann@example.com"]["name"], "Ann Lee")
        self.assertFalse(by_email["gone@example.com"]["active"])
        wiped = [m for m in exported["members"] if m["id"] == ids["wiped"]][0]
        self.assertEqual((wiped["email"], wiped["name"], wiped["erased"]), (None, "", True))

        trip = [t for t in exported["trips"] if t["id"] == soon][0]
        self.assertEqual([(b["member_id"], b["guest_name"]) for b in trip["going"]],
                         [(ids["a"], "Gus")])
        self.assertEqual([b["member_id"] for b in trip["waiting"]], [ids["b"], ids["c"]])
        self.assertEqual([t["contacts"] for t in exported["trips"] if t["id"] == later],
                         [[1, ids["e"]]])
        self.assertTrue([t for t in exported["trips"] if t["id"] == dropped][0]["cancelled"])

        self.assertEqual([e["action"] for e in exported["log"]][:2],
                         ["member_added", "member_added"])
        self.assertIn({"by": BOSS, "member": "dan@example.com", "action": "signup"},
                      [{k: e[k] for k in ("by", "member", "action")} for e in exported["log"]])

        kinds = [f["kind"] for f in exported["mail_failures"]]
        self.assertEqual(kinds, ["signup"])
        self.assertTrue(exported["mail_failures"][0]["gave_up"])
        text = json.dumps(exported)
        for secret in ("token", "session", "login_links", "timezone", "Subject:"):
            self.assertNotIn(secret, text)

    def test_export_is_for_organisers_only(self):
        _, member = self.member("ann@example.com")
        status, reply = self.call(self.app, "GET", "/export", headers=member)
        self.assertEqual((status, reply["error"]), (403, "not_allowed"))


class ImportTests(TransferHelpers):
    def test_round_trip_gives_the_same_file_sends_nothing_and_keeps_working(self):
        ids, soon, later, dropped = self.build_club()
        self.set_now(REMINDER_DUE)
        self.app.runner.tick()  # Ann is reminded about the soon trip before the move
        first = self.export()
        failures = [f for f in self.get("/mail/failures")["failures"] if f["kind"] != "login"]
        self.assertEqual(len(failures), 1)
        log = self.get("/log")["log"]
        soon_view = self.get(f"/trips/{soon}")

        new_dir = self.new_data_dir()
        self.import_into(first, new_dir)
        self.assertEqual([m["kind"] for m in self.outbox()], ["login"])  # only our own login
        self.assertEqual(self.export(), first)
        self.assertEqual(self.get("/mail/failures")["failures"], failures)
        self.assertEqual(self.get("/log")["log"], log)
        self.assertEqual(self.get(f"/trips/{soon}"), soon_view)

        # The service works: members log in again, places pass on in order, ids carry on.
        self.app.runner.tick()
        self.assertEqual(self.trip_mails(), [])  # no reminder or failed mail is sent again
        bob = self.log_in(self.app, "bob@example.com")
        ann = self.log_in(self.app, "ann@example.com")
        self.assertEqual(self.me(soon, bob), {"status": "waiting", "position": 1})
        self.do("guest", soon, ann, method="DELETE")
        self.assertEqual(self.going_ids(soon), [ids["a"], ids["b"]])
        self.assertEqual(self.mails(kind="reminder", to="bob@example.com")[0]["to"],
                         "bob@example.com")
        self.assertEqual(self.mails(kind="reminder", to="ann@example.com"), [])
        new_id = self.add(self.app, self.boss, "new@example.com")
        self.assertEqual(new_id, ids["wiped"] + 1)
        self.assertEqual(self.create("New walk", LATER), dropped + 1)

    def test_scheduled_reminders_and_offers_carry_on_after_import(self):
        trip_id = self.create(places=1)
        (a_id, a), (b_id, b) = self.people(2)
        self.signup(trip_id, a)
        self.signup(trip_id, b)
        self.import_into(self.export(), self.new_data_dir())
        self.set_now(REMINDER_DUE)
        self.app.runner.tick()
        self.assertEqual([m["to"] for m in self.mails(kind="reminder")], ["m0@example.com"])

        # An offer already emailed before the move is not emailed again.
        self.set_now(IN_LATE_WINDOW)
        self.do("dropout", trip_id, self.log_in(self.app, "m0@example.com"))
        self.assertEqual(len(self.mails(kind="offer")), 1)
        exported = self.export()
        self.import_into(exported, self.new_data_dir())
        self.app.runner.tick()
        self.assertEqual(self.trip_mails(), [])
        b = self.log_in(self.app, "m1@example.com")
        self.assertEqual(self.me(trip_id, b), {"status": "offered"})
        self.assertEqual(self.do("accept", trip_id, b), {"status": "going"})

    def test_import_only_fills_an_empty_server(self):
        self.create()
        exported = self.export()
        self.create("Second")
        # Restarting the same server with IMPORT_FILE still set changes nothing.
        path = os.path.join(self.data_dir, "export.json")
        with open(path, "w") as handle:
            json.dump(exported, handle)
        self.app = App(load_settings(self.env(IMPORT_FILE=path)))
        self.assertEqual(len(self.export()["trips"]), 2)

    def test_bad_files_stop_the_server_and_save_nothing(self):
        self.member("ann@example.com")
        good = self.export()
        broken = [
            {**good, "format_version": 2},
            {**good, "members": [dict(good["members"][1], id=1), good["members"][1]]},
            {**good, "members": [dict(m, organiser=False) for m in good["members"]]},
            {**good, "trips": [{"id": 1}]},
            {**good, "log": [dict(good["log"][0], action="hacked")]},
        ]
        for data in broken:
            folder = self.new_data_dir()
            path = os.path.join(folder, "bad.json")
            with open(path, "w") as handle:
                json.dump(data, handle)
            self.data_dir = folder
            with self.assertRaises(StoreError):
                App(load_settings(self.env(IMPORT_FILE=path)))
            with open(os.path.join(folder, "state.json")) as handle:
                self.assertEqual(json.load(handle)["members"], {})
        folder = self.new_data_dir()
        self.data_dir = folder
        with self.assertRaises(StoreError):
            App(load_settings(self.env(IMPORT_FILE=os.path.join(folder, "missing.json"))))
