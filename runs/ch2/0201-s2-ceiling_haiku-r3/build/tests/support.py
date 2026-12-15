"""Shared helpers for the tests: a club in a temporary folder, a movable clock, and captured mail."""

import json
import os
import re
import shutil
import tempfile
import unittest
from pathlib import Path

from walkclub.app import Settings, build_club

REPO = Path(__file__).resolve().parent.parent
ORGANISER_EMAIL = "org@example.com"
ORGANISER_ID = 1


class ClubTestCase(unittest.TestCase):
    def setUp(self):
        # Temporary folders are made inside the repository when TMPDIR points there,
        # which keeps the tests runnable in sandboxes that cannot use the system temp folder.
        self.data_dir = tempfile.mkdtemp(prefix="walkclub-test-")
        self.addCleanup(shutil.rmtree, self.data_dir, ignore_errors=True)
        self.set_now("2027-04-01T08:00:00Z")
        self.mail = []

    def set_now(self, text):
        with open(os.path.join(self.data_dir, "now.txt"), "w", encoding="utf-8") as handle:
            handle.write(text + "\n")

    def new_data_dir(self):
        """A second, empty data folder that shares this test's clock."""
        folder = tempfile.mkdtemp(prefix="walkclub-test-")
        self.addCleanup(shutil.rmtree, folder, ignore_errors=True)
        with open(os.path.join(self.data_dir, "now.txt"), encoding="utf-8") as handle:
            with open(os.path.join(folder, "now.txt"), "w", encoding="utf-8") as copy:
                copy.write(handle.read())
        return folder

    def write_config(self, values):
        with open(os.path.join(self.data_dir, "config.json"), "w", encoding="utf-8") as handle:
            json.dump(values, handle)

    def make_club(self, config=None, auth_mode="link", data_dir=None):
        """Build a club on the data folder. Mail is captured in `self.mail` instead of the outbox."""
        if config is not None:
            self.write_config(config)
        settings = Settings(
            port=0,
            data_dir=data_dir or self.data_dir,
            organiser_email=ORGANISER_EMAIL,
            auth_mode=auth_mode,
            mail_sender=None,
            import_file=None,
        )
        club, _warnings = build_club(settings, str(REPO))
        club._send = self.mail.append
        return club

    def add_member(self, club, name, email=None, organiser=False):
        address = email or f"{name.lower().replace(' ', '.')}@example.com"
        return club.add_member(ORGANISER_ID, {"email": address, "name": name, "phone": "07700 900000",
                                             "organiser": organiser})["id"]

    def add_trip(self, club, title="Hill walk", starts="2027-05-01T08:00:00Z", places=2):
        return club.create_trip(ORGANISER_ID, {"title": title, "starts_at": starts, "places": places})["id"]

    def mails(self, address=None, kind=None):
        return [m for m in self.mail
                if (address is None or m["to"] == address) and (kind is None or m["kind"] == kind)]

    def login_token(self, message):
        return re.search(r"token=([A-Za-z0-9_-]+)", message["body"]).group(1)

    def sign_in(self, club, address):
        """Ask for a link, take the token from the mail, and return the member's session."""
        club.request_login(address)
        message = self.mails(address, "login")[-1]
        return club.login(self.login_token(message))["session"]
