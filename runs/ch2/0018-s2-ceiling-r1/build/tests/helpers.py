"""A club to test against: the real request handling and data file, a fake clock.

No network port is needed; `call` goes straight to `api.handle`. Timed work is
triggered by `at`, which moves the clock and runs one tick.
"""

import json
import os
import shutil
import tempfile
import unittest

from club import api
from club.app import App
from club.errors import Refusal

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BOSS = "boss@example.org"


class ClubTest(unittest.TestCase):
    config = {}
    env = {}

    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.dir)
        self.write("config.json", json.dumps(self.config))
        self.clock("2027-04-01T12:00:00Z")
        self.boot()
        self.boss = self.login(BOSS)

    def boot(self, **env):
        settings = {"DATA_DIR": self.dir, "ORGANISER_EMAIL": BOSS, **self.env, **env}
        self.app = App(settings, ROOT)
        self.app.start()
        self.addCleanup(self.app.stop)

    def write(self, name, text):
        with open(os.path.join(self.dir, name), "w") as handle:
            handle.write(text)

    def clock(self, moment):
        self.write("now.txt", moment)

    def at(self, moment):
        self.clock(moment)
        self.app.tick()
        self.app.mailer.wait_for(10 ** 9, 5)

    def call(self, method, path, body=None, who=None, expect=None, headers=None):
        headers = dict(headers or {})
        if who:
            headers["authorization"] = "Bearer " + who
        raw = b"" if body is None else json.dumps(body).encode()
        try:
            status, reply = api.handle(self.app, method, path, headers, raw)
        except Refusal as refusal:
            status, reply = refusal.status, {"message": refusal.message}
        if expect is None:
            self.assertLess(status, 300, reply)
        else:
            self.assertEqual(status, expect, reply)
        return reply

    def mail(self, kind=None, to=None):
        folder = os.path.join(self.dir, "outbox")
        found = []
        for name in sorted(os.listdir(folder)):
            with open(os.path.join(folder, name)) as handle:
                message = json.load(handle)
            if (kind in (None, message["kind"])) and (to in (None, message["to"])):
                found.append(message)
        return found

    def login(self, email):
        self.call("POST", "/login/request", {"email": email})
        token = self.mail("login", email)[-1]["body"].split("token=")[1].split()[0]
        return self.call("POST", "/login", {"token": token})["session"]

    def member(self, name):
        """Add a member and log them in. Returns (id, session, email)."""
        email = name.split()[0].lower() + "@example.org"
        member_id = self.call("POST", "/members",
                              {"email": email, "name": name, "phone": "0700"}, self.boss)["id"]
        return member_id, self.login(email), email

    def trip(self, places, starts="2027-05-01T08:00:00Z"):
        return self.call("POST", "/trips", {"title": "Ridge walk", "starts_at": starts,
                                            "places": places}, self.boss)["id"]

    def signup(self, trip, member, **body):
        return self.call("POST", f"/trips/{trip}/signup", body, member[1])

    def dropout(self, trip, member):
        return self.call("POST", f"/trips/{trip}/dropout", {}, member[1])

    def view(self, trip, session=None):
        return self.call("GET", f"/trips/{trip}", who=session or self.boss)
