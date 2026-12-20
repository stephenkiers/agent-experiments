"""A mail service that is down, a broken template and the import command."""
import os
import tempfile
import unittest
from datetime import timedelta

import support  # noqa: F401  (puts the repository root first on the path)
from club import mail, members, templates, times
from club.app import App
from import_members import import_file


class BrokenService:
    def send(self, message):
        raise ConnectionError("mail is down")


class InProcess(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.data = folder.name
        self.clock("2027-05-01T12:00:00Z")
        self.app = App(self.data)

    def clock(self, when):
        with open(os.path.join(self.data, "now.txt"), "w") as handle:
            handle.write(when)

    def failures(self):
        with self.app.work() as ctx:
            return mail.failures(ctx)

    def test_failed_mail_is_retried_for_a_day_then_listed(self):
        self.app.postman.sender = BrokenService()
        with self.app.work() as ctx:
            mail.queue(ctx, "welcome", "ann@example.org", {"member_name": "Ann"})
        self.app.postman.deliver_due()
        first = self.failures()[0]
        self.assertEqual((first["attempts"], first["retrying"]), (1, True))
        start = times.parse("2027-05-01T12:00:00Z")
        for hours in range(1, 27):
            self.clock(times.store(start + timedelta(hours=hours)))
            self.app.postman.deliver_due()
        last = self.failures()[0]
        self.assertFalse(last["retrying"])
        self.assertEqual(last["attempts"], 25)

    def test_broken_template_sends_the_original(self):
        edited = tempfile.TemporaryDirectory()
        self.addCleanup(edited.cleanup)
        with open(os.path.join(edited.name, "welcome.txt"), "w") as handle:
            handle.write("Subject: Hi\n\nHello {nonsense}")
        subject, body = templates.Templates(self.data, edited.name).render(
            "welcome", {"member_name": "Ann"})
        self.assertEqual(subject, "Welcome to the walking club")
        self.assertIn("Hello Ann,", body)

    def test_every_shipped_template_renders(self):
        for kind, names in templates.PLACEHOLDERS.items():
            for folder in (templates.EDITABLE, templates.ORIGINALS):
                with open(os.path.join(folder, f"{kind}.txt")) as handle:
                    templates.fill(handle.read(), kind, {name: "x" for name in names})

    def test_import_skips_addresses_already_there(self):
        path = os.path.join(self.data, "members.csv")
        with open(path, "w") as handle:
            handle.write("name,email,phone\nAnn,ann@example.org,1\nAgain,ANN@example.org,2\n"
                         "Bad,nonsense,3\n")
        added, notes = import_file(self.app, path)
        self.assertEqual((added, len(notes)), (1, 2))
        with self.app.work() as ctx:
            self.assertEqual(len(members.listing(ctx)["members"]), 1)
        self.assertFalse(os.listdir(os.path.join(self.data, "outbox")))


if __name__ == "__main__":
    unittest.main()
