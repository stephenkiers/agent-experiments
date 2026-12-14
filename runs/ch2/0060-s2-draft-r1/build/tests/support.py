"""A club in a temporary folder, driven through the API without a network."""

import glob
import json
import os
import re
import shutil
import tempfile
import unittest

from club import api, clock
from club.main import build_app

BOSS = "boss@example.org"


class ClubTest(unittest.TestCase):
    config = None  # written to config.json if set
    now = "2027-04-01T12:00:00Z"

    def setUp(self):
        self.data = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.data, ignore_errors=True)
        os.environ["DATA_DIR"] = self.data
        if self.config is not None:
            with open(os.path.join(self.data, "config.json"), "w") as handle:
                json.dump(self.config, handle)
        self.set_now(self.now)
        self.app = build_app(self.data, BOSS)
        self.app.mailer.start()
        self.seen = set()
        self.boss = self.log_in(BOSS)

    def set_now(self, text):
        with open(os.path.join(self.data, "now.txt"), "w") as handle:
            handle.write(text)

    def tick(self, at=None):
        if at:
            self.set_now(at)
        last = api.run_timed_work(self.app)
        if last:
            self.app.mailer.wake()
            self.app.mailer.wait_for(last, 2)

    def call(self, method, path, body=None, who=None, expect=None):
        status, reply = api.handle(
            self.app, method, path, "Bearer %s" % who if who else None,
            json.dumps(body).encode() if body is not None else b"")
        if expect is None:
            self.assertLess(status, 300, reply)
        else:
            self.assertEqual(status, expect, reply)
        return reply

    def mail(self, kind=None):
        """Messages not yet looked at."""
        found = []
        for path in sorted(glob.glob(os.path.join(self.data, "outbox", "*.json"))):
            if path not in self.seen:
                self.seen.add(path)
                with open(path) as handle:
                    found.append(json.load(handle))
        return [m for m in found if kind is None or m["kind"] == kind]

    def to(self, kind):
        return sorted(m["to"].split("@")[0] for m in self.mail(kind))

    def log_in(self, email):
        self.call("POST", "/login/request", {"email": email})
        link = [m for m in self.mail("login")][-1]["body"]
        token = re.search(r"token=([\w-]+)", link).group(1)
        return self.call("POST", "/login", {"token": token})["session"]

    def member(self, first, organiser=False):
        email = "%s@example.org" % first
        member_id = self.call("POST", "/members", {
            "email": email, "name": "%s Smith" % first.title(), "phone": "07000",
            "organiser": organiser}, self.boss)["id"]
        session = self.log_in(email)
        return Person(self, member_id, session)

    def trip(self, places=2, starts_at="2027-05-01T08:00:00Z", title="Ridge walk"):
        return self.call("POST", "/trips", {
            "title": title, "starts_at": starts_at, "places": places}, self.boss)["id"]

    def show(self, trip, who=None):
        return self.call("GET", "/trips/%d" % trip, who=who or self.boss)


class Person:
    def __init__(self, test, member_id, session):
        self.test, self.id, self.session = test, member_id, session

    def post(self, trip, action, body=None, expect=None):
        return self.test.call(
            "POST", "/trips/%d/%s" % (trip, action), body or {}, self.session, expect)

    def join(self, trip, guest=None, **kwargs):
        return self.post(trip, "signup", {} if guest is None else {"guest_name": guest}, **kwargs)
