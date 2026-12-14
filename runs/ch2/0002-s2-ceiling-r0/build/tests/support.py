"""Runs the real application in this process, without opening a port."""

import glob
import json
import os
import shutil
import tempfile
import unittest

from club.main import build

ADMIN = "admin@club.example"


class ClubTest(unittest.TestCase):
    config = None
    env = {}

    def setUp(self):
        self.data = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.data)
        if self.config is not None:
            self.write("config.json", json.dumps(self.config))
        self.clock("2027-05-01T08:00:00Z")
        self.start()
        self.admin = self.login(ADMIN)

    def start(self, **extra):
        self.app = build({"DATA_DIR": self.data, "ORGANISER_EMAIL": ADMIN,
                          **self.env, **extra})
        self.addCleanup(self.app.service.db.close)

    def write(self, name, text):
        with open(os.path.join(self.data, name), "w", encoding="utf-8") as handle:
            handle.write(text)

    def clock(self, moment):
        self.write("now.txt", moment)

    def call(self, method, path, body=None, who=None, expect=None):
        headers = {"authorization": f"Bearer {who}"} if who else {}
        status, reply = self.app.handle(
            method, path, headers, json.dumps(body).encode() if body is not None else b"")
        if expect is None:
            self.assertLess(status, 300, reply)
        else:
            self.assertEqual(status, expect, reply)
        return reply

    def mail(self, to=None, kind=None):
        found = []
        for path in sorted(glob.glob(os.path.join(self.data, "outbox", "*.json"))):
            with open(path, encoding="utf-8") as handle:
                message = json.load(handle)
            if to in (None, message["to"]) and kind in (None, message["kind"]):
                found.append(message)
        return found

    def clear_mail(self):
        for path in glob.glob(os.path.join(self.data, "outbox", "*.json")):
            os.remove(path)

    def login(self, email):
        self.call("POST", "/login/request", {"email": email})
        token = self.mail(to=email, kind="login")[-1]["body"].split("token=")[1].split()[0]
        return self.call("POST", "/login", {"token": token})["session"]

    def member(self, name, organiser=False):
        """Add a member and log them in. Returns (id, session, email)."""
        email = f"{name.split()[0].lower()}@club.example"
        member_id = self.call("POST", "/members", {
            "email": email, "name": name, "phone": "0123", "organiser": organiser,
        }, self.admin)["id"]
        return member_id, self.login(email), email

    def trip(self, places=1, starts_at="2027-05-20T08:00:00Z", title="Ridge walk"):
        return self.call("POST", "/trips", {
            "title": title, "starts_at": starts_at, "places": places}, self.admin)["id"]

    def post(self, trip, action, who, body=None, expect=None):
        return self.call("POST", f"/trips/{trip}/{action}", body or {}, who, expect)

    def view(self, trip, who):
        return self.call("GET", f"/trips/{trip}", who=who)
