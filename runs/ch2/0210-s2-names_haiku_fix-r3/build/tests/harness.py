"""Test helpers: a club in a temporary DATA_DIR, driven through the same dispatch the HTTP server uses.

No sockets are opened, so these tests run anywhere. tests/test_http.py covers the real server.
"""

import json
import os
import re
import tempfile
import unittest
from urllib.parse import parse_qs

from walkclub.app import build_club
from walkclub.web import Api

ORGANISER = "org@example.com"


class ClubTestCase(unittest.TestCase):
    """Gives each test a fresh club, a clock it can move, and helpers to call it."""

    mail_sender = None          # MAIL_SENDER for the test, if any
    config = None               # config.json contents for the test, if any
    login_organiser = True      # log the organiser in during setUp (needs mail to work)

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.data_dir = os.path.join(temp.name, "data")
        os.makedirs(self.data_dir)
        if self.config is not None:
            with open(os.path.join(self.data_dir, "config.json"), "w", encoding="utf-8") as handle:
                json.dump(self.config, handle)
        self.set_now("2027-04-01T12:00:00Z")
        environ = {"ORGANISER_EMAIL": ORGANISER}
        if self.mail_sender:
            environ["MAIL_SENDER"] = self.mail_sender
        self.club = build_club(self.data_dir, environ)
        self.api = Api(self.club)
        self.org = self.login(ORGANISER) if self.login_organiser else None

    # --- clock and mail ---------------------------------------------------------

    def set_now(self, text):
        with open(os.path.join(self.data_dir, "now.txt"), "w", encoding="utf-8") as handle:
            handle.write(text + "\n")

    def tick(self):
        self.club.tick()

    def outbox(self):
        folder = os.path.join(self.data_dir, "outbox")
        if not os.path.isdir(folder):
            return []
        mails = []
        for name in sorted(os.listdir(folder)):
            with open(os.path.join(folder, name), encoding="utf-8") as handle:
                mails.append(json.load(handle))
        return mails

    def clear_outbox(self):
        folder = os.path.join(self.data_dir, "outbox")
        if os.path.isdir(folder):
            for name in os.listdir(folder):
                os.remove(os.path.join(folder, name))

    def mails_to(self, address, kind=None):
        return [m for m in self.outbox() if m["to"] == address and (kind is None or m["kind"] == kind)]

    # --- calls ------------------------------------------------------------------

    def call(self, method, path, body=None, session=None):
        path, _, query = path.partition("?")
        raw = json.dumps(body).encode("utf-8") if body is not None else b""
        headers = {"Authorization": f"Bearer {session}"} if session else {}
        return self.api.dispatch(method, path, parse_qs(query), headers, raw)

    def login(self, address):
        """Request a link, read it from the outbox, and log in with it. Returns the session token."""
        self.clear_outbox()
        status, _ = self.call("POST", "/login/request", {"email": address})
        self.assertEqual(status, 200)
        links = [m for m in self.mails_to(address, "login")]
        self.assertTrue(links, f"no login link was emailed to {address}")
        token = re.search(r"token=([A-Za-z0-9_\-]+)", links[-1]["body"]).group(1)
        status, body = self.call("POST", "/login", {"token": token})
        self.assertEqual(status, 200, body)
        return body["session"]

    def add_member(self, name, address, organiser=False):
        status, body = self.call("POST", "/members",
                                 {"email": address, "name": name, "phone": "", "organiser": organiser},
                                 session=self.org)
        self.assertEqual(status, 201, body)
        return body["id"]

    def add_trip(self, title="Hill walk", starts_at="2027-06-01T09:00:00Z", places=2):
        status, body = self.call("POST", "/trips",
                                 {"title": title, "starts_at": starts_at, "places": places},
                                 session=self.org)
        self.assertEqual(status, 201, body)
        return body["id"]
