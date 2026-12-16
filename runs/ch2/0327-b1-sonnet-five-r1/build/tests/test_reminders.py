"""Reminders, unsent mail that is no longer wanted, export and import."""

import json
import os
import shutil
import tempfile
import time
import unittest

from test_booking import BookingCase
from test_foundation import ORGANISER

# The trip starts Tue 1 Jun 2027 08:00Z, so the reminder is due at 09:00 BST
# on 30 May.
BEFORE, DUE = "2027-05-30T07:59:59Z", "2027-05-30T08:00:00Z"
MOVED = "2027-06-10T08:00:00Z"


class Reminding(BookingCase):
    def tick(self, when=None):
        if when:
            self.write("now.txt", when)
        self.club.scheduler.run_due()
        self.club.mailer.deliver_due()
        return self.to("reminder")

    def restart(self):
        self.club = self.app(self.sender) if getattr(self, "sender", None) else self.app()

    def test_once_per_start_time(self):
        self.make(places=2)
        self.act(self.ann)
        self.act(self.cat)
        self.act(self.dan)                                       # waiting
        self.assertEqual(self.tick(BEFORE), [])
        self.assertEqual(self.tick(DUE), ["ann@x.org", "cat@x.org"])
        self.assertIn("drop out", self.mail("reminder")[0]["body"])
        self.restart()
        self.assertEqual(len(self.tick()), 2)
        self.act(self.ann, "dropout")                            # Dan moves up
        self.assertEqual(self.tick(), ["ann@x.org", "cat@x.org", "dan@x.org"])
        self.act(self.cat, "dropout")
        self.act(self.cat)
        self.assertEqual(len(self.tick()), 3)                    # no repeat
        self.patch({"starts_at": MOVED})
        self.assertEqual(len(self.tick()), 3)                    # not due yet
        self.assertEqual(len(self.tick("2027-06-08T08:00:00Z")), 5)

    def test_nothing_after_the_start_or_when_cancelled(self):
        self.make()
        self.make(title="Off")
        self.act(self.ann)
        self.call("POST", "/trips/2/signup", self.ann, {})
        self.call("POST", "/trips/2/cancel", self.boss, {})
        self.assertEqual(self.tick("2027-06-01T08:00:00Z"), [])

    def test_unsent_mail_is_withdrawn_or_expires(self):
        down = []

        def sender(message):
            if down:
                raise OSError("down")
            self.club.mailer._outbox.write(message, str(time.monotonic_ns()))

        self.sender = sender
        self.restart()
        self.make(places=1)
        self.act(self.ann)
        down.append(True)
        self.assertEqual(self.tick(DUE), [])
        self.act(self.ann, "dropout")
        self.act(self.ann)
        down.clear()
        self.assertEqual(self.tick("2027-05-30T09:00:00Z"), ["ann@x.org"])
        self.act(self.cat)
        down.append(True)
        self.tick("2027-05-31T09:00:00Z")
        self.act(self.ann, "dropout")                            # offered to Cat
        down.clear()
        self.tick("2027-06-01T08:00:00Z")
        self.assertEqual(self.to("offer"), [])

    def test_background_threads(self):
        self.make()
        self.act(self.ann)
        self.club.start_background()
        self.addCleanup(self.club.stop_background)
        self.write("now.txt", DUE)
        deadline = time.monotonic() + 2
        while not self.to("reminder") and time.monotonic() < deadline:
            time.sleep(0.05)
        self.assertEqual(self.to("reminder"), ["ann@x.org"])


class Moving(Reminding):
    def export(self, who=None):
        status, reply = self.call("GET", "/export", who or self.boss)
        self.assertEqual(status, 200)
        return reply

    def test_export_import_export(self):
        def refuse(message):
            raise OSError("rejected")

        self.make(places=1)
        self.act(self.ann)
        self.act(self.cat, guest_name="Gus")
        self.act(self.dan)
        self.tick(DUE)
        self.act(self.ann, "dropout")
        self.act(self.ann)
        self.call("POST", "/members/4/erase", self.boss, {})
        self.sender = refuse
        self.restart()
        self.patch({"title": "Hills", "places": 4})              # Cat moves up
        self.tick()
        self.assertEqual(self.call("GET", "/export", self.ann)[0], 403)
        first = self.export()
        self.assertTrue(first["mail_failures"])
        self.assertNotIn("login", [f["kind"] for f in first["mail_failures"]])

        path = os.path.join(self.data, "export.json")
        with open(path, "w", encoding="utf-8") as handle:
            json.dump(first, handle)
        self.data = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.data)
        self.write("now.txt", DUE)
        self.club = self.app(IMPORT_FILE=path)
        boss = self.login(ORGANISER)
        sent = len(self.outbox())                                # just the login
        self.assertEqual(sent, 1)
        second = self.export(boss)
        # Cat's reminder had not gone, so the new server is the one to send it.
        self.assertEqual(second, first)
        self.assertEqual(self.tick(), ["cat@x.org"])
        self.assertEqual(self.tick("2027-05-31T12:00:00Z"), ["cat@x.org"])
        self.assertEqual(len(self.outbox()), 2)
        self.club = self.app(IMPORT_FILE=path)                   # ignored now
        self.assertEqual(self.call("POST", "/trips", boss, {
            "title": "New", "starts_at": MOVED, "places": 1})[1], {"id": 2})

    def test_damaged_file_loads_nothing(self):
        from club.config import ConfigError

        path = os.path.join(self.data, "bad.json")
        data = self.export()
        data["log"].append({"action": "nonsense"})
        with open(path, "w", encoding="utf-8") as handle:
            json.dump(data, handle)
        self.data = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.data)
        with self.assertRaisesRegex(ConfigError, "IMPORT_FILE"):
            self.app(IMPORT_FILE=path)
        self.assertEqual(self.app().config.reminder_days, 2)     # still usable


# Moving borrows the helpers only.
for name in [n for n in vars(Reminding) if n.startswith("test_")]:
    setattr(Moving, name, None)

if __name__ == "__main__":
    unittest.main()
