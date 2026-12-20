import importlib
import os
import shutil
import sys
import tempfile
import unittest

from support import ServerTest


class Reminders(ServerTest):
    def reminders(self):
        return self.mail("reminder", "ann@example.org")

    def test_sent_once_at_nine_club_time_and_again_only_for_a_new_time(self):
        trip = self.trip()
        _, ann = self.member("Ann A")
        self.signup(trip, ann)
        self.clock("2027-05-08T07:59:00Z")  # 08:59 in London (summer time)
        self.assertEqual(self.reminders(), [])
        self.clock("2027-05-08T08:00:00Z")
        self.assertEqual(len(self.reminders()), 1)
        self.assertIn("09:00", self.reminders()[0]["body"])
        self.assertEqual(self.reminders()[0]["reply_to"], ["boss@example.org"])
        self.stop()
        self.start()
        self.dropout(trip, ann)
        self.signup(trip, ann)
        self.assertEqual(len(self.reminders()), 1)
        self.ok("PATCH", f"/trips/{trip}", {"starts_at": "2027-05-09T10:00:00Z"}, self.boss)
        self.assertEqual(len(self.reminders()), 2)  # already due for the new date

    def test_late_signup_is_reminded_straight_away(self):
        trip = self.trip()
        _, ann = self.member("Ann A")
        self.clock("2027-05-09T12:00:00Z")
        self.signup(trip, ann)
        self.assertEqual(len(self.reminders()), 1)

    def test_cancelling(self):
        trip = self.trip()
        _, ann = self.member("Ann A")
        self.signup(trip, ann)
        self.ok("POST", f"/trips/{trip}/cancel", {"reason": "Flooding"}, self.boss)
        self.assertIn("Flooding", self.mail("cancelled", "ann@example.org")[0]["body"])
        listed = self.ok("GET", "/trips", session=ann)["trips"]
        self.assertTrue(listed[0]["cancelled"])
        self.clock("2027-05-09T12:00:00Z")
        self.assertEqual(self.reminders(), [])


class FailingMail(ServerTest):
    """A mail service that rejects one address, plugged in with MAIL_SENDER."""

    sender = "picky_sender"

    def setUp(self):
        folder = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, folder)
        with open(os.path.join(folder, "picky_sender.py"), "w") as f:
            f.write("def send(message):\n"
                    "    if message['to'].startswith('ann'):\n"
                    "        raise OSError('service down')\n"
                    "    import json, os, secrets\n"
                    "    with open(os.path.join(OUTBOX, secrets.token_hex(8) + '.json'), 'w') as f:\n"
                    "        json.dump(message, f)\n")
        sys.path.insert(0, folder)
        self.addCleanup(sys.path.remove, folder)
        self.addCleanup(sys.modules.pop, "picky_sender", None)
        super().setUp()

    def start(self):
        importlib.import_module("picky_sender").OUTBOX = os.path.join(self.data, "outbox")
        super().start()

    def failures(self):
        return self.ok("GET", "/mail/failures", session=self.boss)["failures"]

    def test_action_goes_through_and_failure_is_retried_then_listed(self):
        trip = self.trip()
        ann, _ = self.member("Ann A", login=False)
        self.assertEqual(self.signup(trip, self.boss, member_id=ann), {"status": "going"})
        self.tick()
        self.assertEqual(len(self.failures()), 2)  # welcome and going
        self.assertTrue(all(f["retrying"] for f in self.failures()))
        self.clock("2027-05-02T09:00:00Z")
        self.assertFalse(any(f["retrying"] for f in self.failures()))
        self.assertEqual(len(self.failures()), 2)


if __name__ == "__main__":
    unittest.main()
