"""Mail that fails, and withdrawing mail while it is being sent."""

from __future__ import annotations

import os
import shutil
import sys
import tempfile
import unittest
from typing import Callable

from support import ROOT, ServiceCase

sys.path.insert(0, ROOT)

from club import mail  # noqa: E402
from club.clock import Clock  # noqa: E402
from club.db import Database  # noqa: E402
from club.models import MailKind  # noqa: E402


class FailureTest(ServiceCase):
    def test_failed_mail_is_listed_and_sent_later(self) -> None:
        ann = self.member("ann")
        trip = self.trip()
        self.signup(trip, ann.session)
        outbox = self.path("outbox")
        os.rename(outbox, outbox + ".kept")
        self.write("outbox", "")  # a file where the folder should be, so sending fails
        self.assertEqual(self.call("POST", f"/trips/{trip}/cancel", {}, self.boss)[0], 200)
        failures = self.call("GET", "/mail/failures", session=self.boss)[1]["failures"]
        self.assertEqual([f["to"] for f in failures], [ann.email])
        os.remove(outbox)
        os.rename(outbox + ".kept", outbox)
        self.clock("2027-05-01T09:00:00Z")
        self.settle()
        self.assertEqual(len(self.mail("trip_cancelled", ann.email)), 1)


class FailingSender:
    immediate = True

    def __init__(self, during: Callable[[], None]) -> None:
        self.during = during

    def send(self, message: mail.Message) -> None:
        self.during()
        raise OSError("service down")


class WithdrawalTest(unittest.TestCase):
    def test_mail_withdrawn_while_being_sent_is_not_retried(self) -> None:
        data = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, data, ignore_errors=True)
        db = Database(data)
        with db.transaction() as store:
            mail.queue(store, MailKind.REMINDER, "a@example.org", {}, now=0, expires_at=2**40, trip_id=1)

        def withdraw() -> None:
            with db.transaction() as store:
                mail.withdraw(store, trip_id=1)
                self.assertEqual(len(store.mail_matching(1, None, None)), 1)  # not deleted under the sender

        mail.Mailer(db, Clock(data), FailingSender(withdraw)).deliver_due()
        with db.transaction() as store:
            self.assertEqual(store.mail_matching(1, None, None), [])
