import json
import os
import time
import unittest

from test_bookings import BookingBase, START
from test_foundation import BOSS, wait_for

# Trip on Thursday 10 June 2027, so the reminder is due on the 8th at 09:00 BST.
BEFORE, DUE = "2027-06-08T07:59:59Z", "2027-06-08T08:00:00Z"


class Base(BookingBase):
    def stop(self):
        self.server.kill()
        self.server.wait()

    def start(self):
        self.server = super().start()

    def restart(self):
        self.stop()
        self.start()

    def reminded(self, *names):
        wait_for(lambda: self.mailed("reminder") == sorted(names), 2)

    def settle(self):
        time.sleep(0.8)


class ReminderTest(Base):
    def test_timing_restart_rejoin_and_new_time(self):
        self.members("ann", "bob", "cat")
        self.trip(1)
        self.act("ann")
        self.act("bob")
        self.clock(BEFORE)
        self.settle()
        self.assertEqual(self.mailed("reminder"), [])
        self.stop()
        self.clock(DUE)
        self.start()
        self.reminded("ann")
        self.act("ann", "dropout")  # bob is promoted and reminded at once
        self.reminded("ann", "bob")
        self.act("bob", "dropout")
        self.act("ann")
        self.restart()
        self.settle()
        self.assertEqual(self.mailed("reminder"), ["ann", "bob"])
        self.boss("PATCH", f"/trips/{self.id}", {"starts_at": "2027-06-10T10:00:00Z"})
        self.reminded("ann", "ann", "bob")
        self.assertIn("drop out", [m for m in self.outbox() if m["kind"] == "reminder"][0]["body"])

    def test_nothing_after_start_or_when_cancelled(self):
        self.members("ann")
        self.trip(1)
        self.act("ann")
        self.trip(1)
        self.act("ann")
        self.boss("POST", f"/trips/{self.id}/cancel")
        self.stop()
        self.clock(START)
        self.start()
        self.settle()
        self.assertEqual(self.mailed("reminder"), [])


class TransferTest(Base):
    def test_round_trip_sends_nothing_and_works(self):
        modules = os.path.join(os.path.dirname(self.data), "mods")
        os.makedirs(modules)
        with open(os.path.join(modules, "down.py"), "w") as f:
            f.write("def send(m):\n    raise OSError('down')\n")
        self.members("ann", "bob", "cat", "dan")
        self.trip(2)
        self.act("ann")
        self.act("bob", body={"guest_name": "Gus"})
        self.act("cat")
        self.clock(DUE)
        self.reminded("ann", "cat")
        self.act("cat", "dropout")
        self.boss("POST", f"/members/{self.ids['dan']}/erase")
        self.env.update(MAIL_SENDER="down", PYTHONPATH=modules)
        self.restart()
        self.act("cat")
        self.act("ann", "dropout")
        wait_for(lambda: len(self.boss("GET", "/mail/failures")[1]["failures"]) >= 2)
        self.settle()
        first = self.boss("GET", "/export")[1]
        self.assertEqual(first["format_version"], 1)
        self.assertTrue(first["mail_failures"])

        path = os.path.join(os.path.dirname(self.data), "export.json")
        with open(path, "w") as f:
            json.dump(first, f)
        self.stop()
        self.data = self.data + "2"
        self.env.update(DATA_DIR=self.data, IMPORT_FILE=path)
        del self.env["MAIL_SENDER"]
        self.clock(DUE)
        self.start()
        self.settle()
        self.assertEqual(self.outbox(), [])
        self.assertEqual(self.boss("GET", "/export")[1], first)
        self.restart()  # the file is now ignored
        self.assertEqual(self.boss("GET", "/export")[1], first)
        self.members("eve")
        self.act("eve")
        self.assertEqual(self.see("eve")["me"]["status"], "going")  # bob and guest need two
        self.reminded("eve")


if __name__ == "__main__":
    unittest.main()
